from xml.etree import ElementTree as XML

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from health import assistant, phone
from health.portal.security import RateLimiter


@pytest.fixture
def call(monkeypatch):
    validator = pytest.importorskip('twilio.request_validator')
    origin = 'https://health.example.test'
    token = 'unit-test-only'
    account = 'AC' + '1' * 32
    number = '+39000000000'
    monkeypatch.setenv('HEALTH_PUBLIC_ORIGIN', origin)
    monkeypatch.setenv('HEALTH_INBOUND_PHONE', '1')
    monkeypatch.setenv('TWILIO_AUTH_TOKEN', token)
    monkeypatch.setenv('TWILIO_ACCOUNT_SID', account)
    monkeypatch.setenv('TWILIO_VOICE_FROM', number)
    monkeypatch.setattr(phone, 'limiter', RateLimiter())
    app = FastAPI()
    app.include_router(phone.router)
    base = {'AccountSid': account, 'To': number, 'From': 'unused', 'CallSid': 'CA' + '2' * 32}
    with TestClient(app) as client:
        def post(path, changes=None, signed=True):
            fields = base | (changes or {})
            signature = validator.RequestValidator(token).compute_signature(origin+path, fields)
            return client.post(path, data=fields, headers={'X-Twilio-Signature': signature if signed else 'invalid'})
        yield post


def test_phone_continues_only_after_signed_keypad_choice(call, monkeypatch):
    asked = []
    def lookup(text):
        asked.append(text)
        return 'Centro A & Centro B'
    monkeypatch.setattr(phone, 'public_voice_answer', lookup)
    prefix = phone.PREFIX
    assert call(prefix+'/incoming', signed=False).status_code == 403
    entry = call(prefix+'/incoming')
    assert entry.status_code == 200 and entry.headers['cache-control'] == 'no-store'
    assert XML.fromstring(entry.text).find('Gather').attrib['input'] == 'dtmf'
    assert call(prefix+'/answer', {'SpeechResult': 'ivosidenib'}).status_code == 403
    declined = XML.fromstring(call(prefix+'/listen', {'Digits': '2'}).text)
    assert declined.find('Gather') is None
    accepted = XML.fromstring(call(prefix+'/listen', {'Digits': '1'}).text)
    gather = accepted.find('Gather')
    assert gather.attrib['input'] == 'speech' and gather.attrib['language'] == 'it-IT'
    path = gather.attrib['action']
    assert call(path, {'CallSid': 'CA'+'3'*32, 'SpeechResult': 'ivosidenib'}).status_code == 403
    answer = call(path, {'SpeechResult': 'ivosidenib'})
    assert XML.fromstring(answer.text).find('Say').text == 'Centro A & Centro B'
    assert call(path, {'SpeechResult': 'ivosidenib'}).status_code == 429
    assert asked == ['ivosidenib']


def test_phone_without_configuration_is_disabled(monkeypatch):
    monkeypatch.delenv('HEALTH_INBOUND_PHONE', raising=False)
    app = FastAPI()
    app.include_router(phone.router)
    with TestClient(app) as client:
        assert client.post(phone.PREFIX+'/incoming').status_code == 404


def test_phone_public_query_reads_names_and_date_without_model(monkeypatch):
    queries = []
    def fetch(sql, binds):
        queries.append((sql, binds))
        return [{'struttura': 'Centro A'}, {'struttura': 'Centro A'}, {'struttura': 'Centro B'}]
    monkeypatch.setattr(assistant.database, 'query', fetch)
    monkeypatch.setattr(assistant, 'interpret', lambda *args: pytest.fail('Modello non necessario'))
    result = assistant.public_voice_answer('Quali ospedali possono prescrivere ivosidenib al 30 settembre 2026?')
    assert 'Centro A, Centro B' in result and '30 settembre 2026' in result
    assert queries[0][1]['principio'] == '%ivosidenib%'
    assert queries[0][1]['al'].isoformat() == '2026-09-30'
    assistant.public_voice_answer('ivosidenib')
    assert len(queries) == 2


@pytest.mark.parametrize('question', ['Qual è la capitale della Francia?', 'Mostra il riepilogo dei piani',
                                    'Che cosa devo prendere per i miei sintomi?'])
def test_phone_keeps_out_of_scope_and_private_questions_out_of_oracle(monkeypatch, question):
    monkeypatch.setattr(assistant.database, 'query', lambda *args: pytest.fail('Accesso non previsto'))
    monkeypatch.setattr(assistant, 'interpret', lambda *args: pytest.fail('Modello non necessario'))
    assert assistant.public_voice_answer(question) == assistant.PUBLIC_VOICE_LIMIT


def test_phone_rejects_private_action_even_if_the_model_proposes_it(monkeypatch):
    private_action = assistant.catalog_action('mostra il riepilogo dei piani')
    monkeypatch.setattr(assistant, 'interpret', lambda *args: (private_action, 'locale'))
    monkeypatch.setattr(assistant.database, 'query', lambda *args: pytest.fail('Accesso non previsto'))
    assert assistant.public_voice_answer('Vorrei conoscere le informazioni dei vostri piani') == assistant.PUBLIC_VOICE_LIMIT
