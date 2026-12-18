"""Chiamate in ingresso con accesso ai soli dati pubblici dell’Atlante del farmaco."""
import hmac
import os
import re
import time
from urllib.parse import parse_qsl, urlencode, urlsplit
from xml.etree import ElementTree as XML

import oracledb
from fastapi import APIRouter, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import FormData

from health import phone_audio
from health.assistant import PUBLIC_VOICE_LIMIT, normalized_question, public_voice_answer
from health.portal.security import limiter

PREFIX = '/api/phone'
router = APIRouter(prefix=PREFIX, include_in_schema=False)
NOTICE = (
    "Benvenuto nell’Atlante del farmaco. Mi chieda di farmaci, centri, punti di ritiro o studi. "
    "La domanda viene trascritta. Non dica dati personali."
)
NEURAL_VOICE = 'Polly.Bianca-Neural'
FOLLOWUP = 'Vuole sapere altro su farmaci, strutture o studi?'
GOODBYE = 'Arrivederci.'
QUESTION_LIMIT = 3
HOSPITAL_AGENCY = re.compile(r'\bA\.O\.R\.N\.\s*', re.I)
HOSPITAL_SITE = re.compile(r'\s*-\s*P\.O\.\s*', re.I)


async def verified_form(request: Request):
    token = os.getenv('TWILIO_AUTH_TOKEN', '')
    account = os.getenv('TWILIO_ACCOUNT_SID', '')
    number = os.getenv('TWILIO_VOICE_FROM') or os.getenv('TWILIO_FROM', '')
    origin = urlsplit(os.getenv('HEALTH_PUBLIC_ORIGIN', ''))
    if not (os.getenv('HEALTH_INBOUND_PHONE') == '1' and token and account and number
            and origin.scheme == 'https' and origin.hostname
            and not (origin.username or origin.password or origin.path or origin.query or origin.fragment)):
        raise HTTPException(404)
    query = request.url.query
    valid_query = not query or (
        request.url.path == PREFIX+'/answer' and re.fullmatch(r'grant=[0-9]{1,12}\.(?:[1-3]\.)?[0-9a-f]{64}', query)
    )
    if not valid_query or request.headers.get('content-type', '').partition(';')[0] != 'application/x-www-form-urlencoded':
        raise HTTPException(400)
    raw = await request.body()
    if len(raw) > 8192:
        raise HTTPException(413)
    try:
        form = FormData(parse_qsl(raw.decode(), keep_blank_values=True, max_num_fields=40, errors='strict'))
    except (UnicodeError, ValueError):
        raise HTTPException(400) from None
    try:
        from twilio.request_validator import RequestValidator
    except ImportError:
        raise HTTPException(503, 'Telefonia non configurata') from None
    signature = request.headers.get('x-twilio-signature', '')
    url = f'https://{origin.netloc}{request.url.path}'
    if query:
        url += '?' + query
    if not RequestValidator(token).validate(url, form, signature):
        raise HTTPException(403)
    call_sid = form.get('CallSid', '')
    if form.get('AccountSid') != account or form.get('To') != number or not re.fullmatch(r'CA[0-9a-fA-F]{32}', call_sid):
        raise HTTPException(403)
    limiter.check('phone:global', 45, 60)
    limiter.check('phone:call:' + call_sid, 5, 120)
    return form, token


def voice_grant(token, call_sid, expires, turn):
    mac = hmac.new(token.encode(), f'health-phone:{call_sid}:{expires}:{turn}'.encode(), 'sha256').hexdigest()
    return f'{expires}.{turn}.{mac}'


def accepted_voice_turn(token, call_sid, grant):
    parts = grant.split('.')
    if len(parts) not in (2, 3) or not re.fullmatch(r'[0-9]{1,12}', parts[0]):
        return None
    expires = parts[0]
    now = int(time.time())
    if not now <= int(expires) <= now + 90:
        return None
    if len(parts) == 2:
        mac = hmac.new(token.encode(), f'health-phone:{call_sid}:{expires}'.encode(), 'sha256').hexdigest()
        return 1 if hmac.compare_digest(mac, parts[1]) else None
    if parts[1] not in ('1', '2', '3'):
        return None
    turn = int(parts[1])
    return turn if hmac.compare_digest(voice_grant(token, call_sid, expires, turn), grant) else None


def say(node, text):
    url = phone_audio.playback_url(text)
    if url:
        XML.SubElement(node, 'Play').text = url
        return
    attributes = {'language': 'it-IT'}
    if os.getenv('HEALTH_PHONE_VOICE') == NEURAL_VOICE:
        attributes['voice'] = NEURAL_VOICE
    XML.SubElement(node, 'Say', attributes).text = text


def finished(root, text):
    say(root, text)
    XML.SubElement(root, 'Hangup')
    return twiml(root)


def twiml(root):
    return Response(XML.tostring(root, encoding='utf-8', xml_declaration=True), media_type='application/xml',
                    headers={'Cache-Control': 'no-store'})


def listen_for_question(token, call_sid, turn, *messages):
    root = XML.Element('Response')
    grant = voice_grant(token, call_sid, int(time.time()) + 90, turn)
    action = PREFIX+'/answer?' + urlencode({'grant': grant})
    gather = XML.SubElement(root, 'Gather', input='speech', language='it-IT', speechTimeout='auto',
                           timeout='5', method='POST', action=action, hints='ivosidenib, cabozantinib')
    for text in messages:
        say(gather, text)
    return finished(root, GOODBYE)


@router.api_route('/audio/{digest}', methods=['GET', 'HEAD'])
async def audio(digest: str, expires: int, sig: str, request: Request):
    content = phone_audio.authorized_audio(digest, expires, sig)
    if content is None:
        raise HTTPException(404)
    return Response(content if request.method == 'GET' else b'', media_type='audio/ulaw',
                    headers={'Cache-Control': 'no-store', 'Content-Length': str(len(content))})


@router.post('/incoming')
async def incoming(request: Request):
    form, token = await verified_form(request)
    return listen_for_question(token, form['CallSid'], 1, NOTICE)


@router.post('/listen')
async def listen(request: Request):
    form, token = await verified_form(request)
    if form.get('Digits') != '1':
        return finished(XML.Element('Response'), GOODBYE)
    return listen_for_question(token, form['CallSid'], 1, 'Dica il nome del principio attivo.')


@router.post('/answer')
async def answer(request: Request):
    form, token = await verified_form(request)
    call_sid = form['CallSid']
    turn = accepted_voice_turn(token, call_sid, request.query_params.get('grant', ''))
    if turn is None:
        raise HTTPException(403)
    limiter.check(f'phone:answer:{call_sid}:{turn}', 1, 120)
    question = form.get('SpeechResult', '').strip()
    normalized = normalized_question(question).replace(',', '')
    if not normalized or normalized in {'no', 'no grazie', 'basta', 'arrivederci', 'a posto così'}:
        return finished(XML.Element('Response'), GOODBYE)
    if normalized in {'sì', 'si', 'sì grazie', 'si grazie', 'certo'}:
        if turn == QUESTION_LIMIT:
            return finished(XML.Element('Response'), GOODBYE)
        return listen_for_question(token, call_sid, turn+1, 'Dica pure il nome del principio attivo.')
    if 3 <= len(question) <= 300:
        try:
            spoken = await run_in_threadpool(public_voice_answer, question)
        except (HTTPException, oracledb.Error):
            spoken = 'In questo momento non riesco a consultare i dati pubblici. Può usare la pagina Percorsi sull’Atlante del farmaco.'
    else:
        spoken = PUBLIC_VOICE_LIMIT
    if spoken.startswith('Al ') and 'tra le strutture documentate' in spoken:
        spoken = HOSPITAL_AGENCY.sub('', spoken)
        spoken = HOSPITAL_SITE.sub(', presidio ', spoken)
    await run_in_threadpool(phone_audio.prepare_answer, spoken)
    if turn < QUESTION_LIMIT:
        return listen_for_question(token, call_sid, turn+1, spoken, FOLLOWUP)
    root = XML.Element('Response')
    say(root, spoken)
    return finished(root, GOODBYE)
