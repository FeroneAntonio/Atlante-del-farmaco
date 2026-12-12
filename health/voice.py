"""Voce locale: nessun audio clinico inviato a fornitori esterni."""
import base64
import hashlib
import hmac
import json
import os
import re
import time
import urllib.error
import urllib.request
import http.client
from health.unix_http import request as unix_request, UnixHTTPStatus

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from health.portal.router import Account, require_role
from health.portal.store import audit, transaction
from health.portal.security import limiter

router=APIRouter(prefix='/api/voice',tags=['Voce sintetica autorizzata'])



def spoken_summary(text,limit=220):
    """Pronuncia esplicitamente gli zeri decimali e termina su frasi/parole complete."""
    digits=('zero','uno','due','tre','quattro','cinque','sei','sette','otto','nove')
    text=' '.join(text.split())
    def decimal(match):
        whole=match.group(1)
        if len(whole)==1:whole=digits[int(whole)]
        return whole+' virgola '+' '.join(digits[int(digit)] for digit in match.group(2))
    text=re.sub(r'(?<![\w,])(\d+),(\d+)(?![\w,])',decimal,text)
    if len(text)<=limit:return text
    sentences=re.split(r'(?<=[.!?])\s+',text)
    summary=''
    for sentence in sentences:
        candidate=(summary+' '+sentence).strip()
        if len(candidate)>limit:break
        summary=candidate
    if summary:return summary
    boundary=text[:limit-1].rsplit(' ',1)[0].rstrip(' ,;:')
    return boundary+'.' if boundary else 'Consulta la risposta scritta per tutti i dettagli.'


def speech_signing_secret():
    secret=os.getenv('HEALTH_SPEECH_SIGNING_KEY','')
    if os.getenv('APP_ENV')=='production':
        return secret if len(secret)>=32 else ''
    return secret or os.getenv('HEALTH_VOICE_TOKEN','')


def speech_ticket(text):
    secret=speech_signing_secret()
    if not secret or not os.getenv('HEALTH_VOICE_TOKEN'):
        return None
    payload=base64.urlsafe_b64encode(json.dumps({'text':spoken_summary(text),'expires':int(time.time())+600}).encode()).decode()
    signature=hmac.new(secret.encode(),payload.encode(),hashlib.sha256).hexdigest()
    return payload+'.'+signature


def worker(path,payload=None,timeout=110,method="POST"):
    token=os.getenv('HEALTH_VOICE_TOKEN','')
    if not token:
        raise HTTPException(503,'Servizio voce non configurato')
    socket_path=os.getenv('HEALTH_VOICE_SOCKET','')
    headers={'Content-Type':'application/json','Authorization':'Bearer '+token}
    encoded=json.dumps(payload).encode() if payload is not None else None
    try:
        if socket_path:
            return unix_request(socket_path,path,method=method,body=encoded,headers=headers,timeout=timeout)
        if os.getenv('APP_ENV')=='production':
            raise OSError('Socket privato della voce non configurato')
        request=urllib.request.Request(os.getenv('HEALTH_VOICE_URL','http://127.0.0.1:11437')+path,
            encoded,headers=headers,method=method)
        with urllib.request.urlopen(request,timeout=timeout) as response:
            result=response.read(8_000_001)
            if len(result)>8_000_000:raise ValueError('Risposta troppo lunga')
            return result
    except (UnixHTTPStatus,urllib.error.HTTPError) as error:
        status=error.status if isinstance(error,UnixHTTPStatus) else error.code
        if status==429:
            raise HTTPException(429,'Servizio voce occupato. Riprova tra poco.',headers={'Retry-After':'5'}) from None
        if status==422 and path=='/transcribe':
            raise HTTPException(422,'Audio non valido o oltre 45 secondi. Riprova o scrivi la domanda.') from None
        raise HTTPException(503,'Servizio voce non disponibile. Puoi continuare in modalità testo.') from None
    except (OSError,ValueError,http.client.HTTPException):
        raise HTTPException(503,'Servizio voce occupato o non disponibile. Puoi continuare in modalità testo.') from None



class Speak(BaseModel):
    ticket: str = Field(max_length=4000)


@router.post('/speak')
def speak(body: Speak,account: Account):
    secret=speech_signing_secret()
    if not secret:raise HTTPException(503,'Servizio voce non configurato')
    try:
        payload,signature=body.ticket.rsplit('.',1)
        expected=hmac.new(secret.encode(),payload.encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected,signature):
            raise ValueError()
        data=json.loads(base64.urlsafe_b64decode(payload))
        if data['expires']<time.time():
            raise ValueError()
    except (KeyError,ValueError,TypeError):
        raise HTTPException(422,'Risposta vocale scaduta. Ripeti la domanda.') from None
    try:
        limiter.check('tts:'+account['id'],6,3600)
    except HTTPException as error:
        if error.status_code==429:
            raise HTTPException(429,'Limite orario delle nuove letture raggiunto. Gli audio già caricati restano riascoltabili.',headers=error.headers) from None
        raise
    audio=worker('/speak',{'text':data['text']},timeout=160)
    return Response(audio,media_type='audio/wav',headers={'Cache-Control':'no-store','X-Health-Audio':'synthetic-authorized'})


class Recording(BaseModel):
    content_base64: str = Field(max_length=4_000_000)


@router.post('/transcribe')
def transcribe(body: Recording,account: Account):
    limiter.check('stt:'+account['id'],10,3600)
    raw=worker('/transcribe',body.model_dump(),timeout=90)
    try:
        result=json.loads(raw)
        if not isinstance(result,dict) or not isinstance(result.get('text'),str):
            raise ValueError()
        return result
    except (ValueError,TypeError):
        raise HTTPException(503,'Trascrizione non disponibile. Riprova o scrivi la domanda.') from None


def profile_json(raw):
    try:
        value=json.loads(raw)
        if not isinstance(value,dict) or type(value.get('enabled')) is not bool or value.get('synthetic') is not True:
            raise ValueError()
        return value
    except (ValueError,TypeError):
        raise HTTPException(503,'Stato del profilo vocale momentaneamente non disponibile.') from None


class ProfileState(BaseModel):
    enabled: bool


@router.get('/profile')
def profile_state(account: Account):
    require_role(account,'admin')
    return profile_json(worker('/status',method='GET'))


@router.patch('/profile')
def set_profile_state(body: ProfileState,account: Account):
    require_role(account,'admin')
    result=profile_json(worker('/profile',body.model_dump(),method='PATCH'))
    with transaction() as cursor:
        audit(cursor,account['id'],'voice.enable' if body.enabled else 'voice.revoke','voice-profile')
    return result
