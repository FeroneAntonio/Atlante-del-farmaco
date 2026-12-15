from xml.etree import ElementTree as XML
from urllib.parse import urlsplit

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from health import assistant, phone, phone_audio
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


def test_phone_accepts_speech_directly_and_stops_when_the_caller_says_no(call, monkeypatch):
    asked = []
    def lookup(text):
        asked.append(text)
        return 'Al 30 settembre 2026, tra le strutture documentate: A.O.R.N. Centro A & Centro B - P.O. Centro C.'
    monkeypatch.setattr(phone, 'public_voice_answer', lookup)
    prefix = phone.PREFIX
    assert call(prefix+'/incoming', signed=False).status_code == 403
    entry = call(prefix+'/incoming')
    assert entry.status_code == 200 and entry.headers['cache-control'] == 'no-store'
    gather = XML.fromstring(entry.text).find('Gather')
    assert gather.attrib['input'] == 'speech' and gather.attrib['language'] == 'it-IT'
    assert 'trascritta' in gather.findtext('Say')
    assert gather.attrib['hints'] == 'ivosidenib, cabozantinib'
    assert call(prefix+'/answer', {'SpeechResult': 'ivosidenib'}).status_code == 403
    path = gather.attrib['action']
    assert call(path, {'CallSid': 'CA'+'3'*32, 'SpeechResult': 'ivosidenib'}).status_code == 403
    answer = call(path, {'SpeechResult': 'ivosidenib'})
    followup = XML.fromstring(answer.text).find('Gather')
    assert followup.find('Say').text == (
        'Al 30 settembre 2026, tra le strutture documentate: Centro A & Centro B, presidio Centro C.'
    )
    assert followup.findall('Say')[1].text == phone.FOLLOWUP
    goodbye = XML.fromstring(call(followup.attrib['action'], {'SpeechResult': 'No, grazie.'}).text)
    assert goodbye.find('Gather') is None and goodbye.findtext('Say') == 'Arrivederci.'
    assert call(path, {'SpeechResult': 'ivosidenib'}).status_code == 429
    assert asked == ['ivosidenib']


def test_phone_uses_a_fixed_prompt_for_yes_and_limits_the_number_of_turns(call, monkeypatch):
    phrases = []
    def lookup(text):
        phrases.append(text)
        return 'Centro A'
    monkeypatch.setattr(phone, 'public_voice_answer', lookup)
    first = XML.fromstring(call(phone.PREFIX+'/incoming').text).find('Gather')
    second = XML.fromstring(call(first.attrib['action'], {'SpeechResult': 'ivosidenib'}).text).find('Gather')
    third = XML.fromstring(call(second.attrib['action'], {'SpeechResult': 'Sì.'}).text).find('Gather')
    assert third.findtext('Say') == 'Dica pure il nome del principio attivo.'
    final = XML.fromstring(call(third.attrib['action'], {'SpeechResult': 'cabozantinib'}).text)
    assert final.find('Gather') is None
    assert [node.text for node in final.findall('Say')] == ['Centro A', 'Arrivederci.']
    assert phrases == ['ivosidenib', 'cabozantinib']


def test_phone_without_configuration_is_disabled(monkeypatch):
    monkeypatch.delenv('HEALTH_INBOUND_PHONE', raising=False)
    app = FastAPI()
    app.include_router(phone.router)
    with TestClient(app) as client:
        assert client.post(phone.PREFIX+'/incoming').status_code == 404


def test_phone_voice_configuration_only_applies_to_twiML(monkeypatch):
    root = XML.Element('Response')
    monkeypatch.delenv('HEALTH_PHONE_VOICE', raising=False)
    phone.say(root, 'Saluto')
    monkeypatch.setenv('HEALTH_PHONE_VOICE', phone.NEURAL_VOICE)
    phone.say(root, 'Risposta')
    default, neural = root.findall('Say')
    assert default.attrib == {'language': 'it-IT'}
    assert neural.attrib == {'language': 'it-IT', 'voice': 'Polly.Bianca-Neural'}


def test_prepared_audio_uses_signed_twiml_play_and_rejects_unsigned_fetches(call, monkeypatch, tmp_path):
    voice = 'UnitTestVoice123'
    monkeypatch.setenv('HEALTH_ELEVEN_VOICE_ID', voice)
    monkeypatch.setattr(phone_audio, 'ROOT', tmp_path)
    digest = phone_audio.digest_for(phone.NOTICE)
    prepared = tmp_path / 'phone-audio' / voice / f'{digest}.ulaw'
    prepared.parent.mkdir(parents=True)
    prepared.write_bytes(bytes([255])*8000)
    entry = XML.fromstring(call(phone.PREFIX+'/incoming').text)
    link = urlsplit(entry.findtext('Gather/Play'))
    assert link.netloc == 'health.example.test' and link.path.endswith(digest)
    app = FastAPI()
    app.include_router(phone.router)
    with TestClient(app) as client:
        result = client.get(link.path + '?' + link.query)
        assert result.status_code == 200 and result.headers['content-type'] == 'audio/ulaw'
        assert result.content == prepared.read_bytes()
        assert client.get(link.path+'?expires=1&sig='+'0'*64).status_code == 404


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


@pytest.mark.parametrize('period', ['il 1º gennaio 2024', 'il primo gennaio duemila ventiquattro',
                                    'alla data del primo gennaio duemilaventiquattro'])
def test_phone_accepts_the_actual_transcribed_ordinal_date(monkeypatch, period):
    seen = []
    def fetch(sql, binds):
        seen.append(binds)
        return [{'struttura': 'Centro autorizzato'}]
    monkeypatch.setattr(assistant.database, 'query', fetch)
    monkeypatch.setattr(assistant, 'interpret', lambda *args: pytest.fail('Modello non necessario'))
    spoken = assistant.public_voice_answer(f'Quali centri erano autorizzati per Ivosidenib {period}?')
    assert '1 gennaio 2024' in spoken and 'Centro autorizzato' in spoken
    assert seen[0]['al'].isoformat() == '2024-01-01'


def test_phone_asks_to_repeat_invalid_dates_instead_of_using_default(monkeypatch):
    monkeypatch.setattr(assistant.database, 'query', lambda *args: pytest.fail('Data non valida'))
    answer = assistant.public_voice_answer('Quali centri erano autorizzati per ivosidenib il 31 febbraio 2024?')
    assert 'La data non è valida' in answer


def test_authorizations_can_query_before_the_default_start_of_analysis(monkeypatch):
    seen = []
    def fetch(sql, params=None):
        if params:
            seen.append(params['al'])
            return []
        return [{'nome': 'ivosidenib'}]
    monkeypatch.setattr(assistant.database, 'query', fetch)
    spoken = assistant.public_voice_answer('Quali centri erano autorizzati per ivosidenib il primo gennaio 2023?')
    assert 'non risultano centri' in spoken and '1 gennaio 2023' in spoken
    assert seen == [assistant.date(2023, 1, 1)]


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
