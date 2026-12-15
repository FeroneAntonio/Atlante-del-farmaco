"""Chiamate in ingresso, limitate alle autorizzazioni pubbliche."""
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

from health.assistant import PUBLIC_VOICE_LIMIT, public_voice_answer
from health.portal.security import limiter

PREFIX = '/api/phone'
router = APIRouter(prefix=PREFIX, include_in_schema=False)
NOTICE = (
    "Assistente automatico Health. Parliamo solo di autorizzazioni pubbliche. "
    "Il servizio telefonico trascrive la domanda. Non dica dati personali o clinici. "
    "Prema uno per continuare."
)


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
        request.url.path == PREFIX+'/answer' and re.fullmatch(r'grant=[0-9]{1,12}\.[0-9a-f]{64}', query)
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


def voice_grant(token, call_sid, expires):
    mac = hmac.new(token.encode(), f'health-phone:{call_sid}:{expires}'.encode(), 'sha256').hexdigest()
    return f'{expires}.{mac}'


def accepted_voice_grant(token, call_sid, grant):
    expires, dot, _ = grant.partition('.')
    if not dot or not expires.isascii() or not expires.isdecimal() or len(expires) > 12:
        return False
    now = int(time.time())
    return now <= int(expires) <= now + 90 and hmac.compare_digest(voice_grant(token, call_sid, expires), grant)


def say(node, text):
    XML.SubElement(node, 'Say', language='it-IT').text = text


def finished(root, text):
    say(root, text)
    XML.SubElement(root, 'Hangup')
    return twiml(root)


def twiml(root):
    return Response(XML.tostring(root, encoding='utf-8', xml_declaration=True), media_type='application/xml',
                    headers={'Cache-Control': 'no-store'})


@router.post('/incoming')
async def incoming(request: Request):
    await verified_form(request)
    root = XML.Element('Response')
    prompt = XML.SubElement(root, 'Gather', input='dtmf', numDigits='1', timeout='5', method='POST',
                            action=PREFIX+'/listen')
    say(prompt, NOTICE)
    return finished(root, 'Arrivederci.')


@router.post('/listen')
async def listen(request: Request):
    form, token = await verified_form(request)
    root = XML.Element('Response')
    if form.get('Digits') != '1':
        return finished(root, 'Arrivederci.')
    grant = voice_grant(token, form['CallSid'], int(time.time()) + 90)
    action = PREFIX+'/answer?' + urlencode({'grant': grant})
    prompt = XML.SubElement(root, 'Gather', input='speech', language='it-IT', speechTimeout='auto',
                            timeout='5', method='POST', action=action)
    say(prompt, 'Quale principio attivo vuole cercare?')
    return finished(root, 'Non ho ricevuto una domanda. Arrivederci.')


@router.post('/answer')
async def answer(request: Request):
    form, token = await verified_form(request)
    if not accepted_voice_grant(token, form['CallSid'], request.query_params.get('grant', '')):
        raise HTTPException(403)
    limiter.check('phone:answer:' + form['CallSid'], 1, 120)
    question = form.get('SpeechResult', '').strip()
    if 3 <= len(question) <= 300:
        try:
            spoken = await run_in_threadpool(public_voice_answer, question)
        except (HTTPException, oracledb.Error):
            spoken = 'In questo momento non riesco a consultare i dati pubblici. Può usare la pagina Percorsi su Health.'
    else:
        spoken = PUBLIC_VOICE_LIMIT
    return finished(XML.Element('Response'), spoken)
