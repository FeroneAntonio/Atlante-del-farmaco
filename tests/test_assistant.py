"""Regressioni dei difetti QA: provider fallibili e dati esterni minimizzati."""
import json
import urllib.error
from datetime import date

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from health import assistant
from health.portal.router import Emergency,Registration
from health.portal.reviews import Proposal
from health.portal import security


def action(**updates):
    values=dict(intent='authorizations',principle='ivosidenib',structure=None,start=None,end=None,group='asl')
    return assistant.Action(**{**values,**updates})


@pytest.mark.parametrize('day', ['12/09/2024', '2024-09-12', '12 settembre 2024'])
def test_daily_regional_acts_use_oracle_view_without_model(monkeypatch, day):
    monkeypatch.setattr(assistant, 'check_origin', lambda _: None)
    monkeypatch.setattr(assistant, 'client_key', lambda _: 'daily-acts-test')
    monkeypatch.setattr(assistant, 'interpret', lambda *args: pytest.fail('Il modello non va invocato'))

    def oracle(sql, binds):
        assert 'FROM health.v_atti_regionali_giorno' in sql
        assert binds == {'giorno': '2024-09-12'}
        return [{'giorno': '2024-09-12', 'totale_atti': 6}]

    monkeypatch.setattr(assistant.database, 'query', oracle)
    result = assistant.ask(assistant.Question(text=f'Quanti atti regionali sono stati emanati il giorno {day}?'), None)
    assert result['provider'] == 'catalogo_locale'
    assert result['reference_date'] == date(2024, 9, 12)
    assert '6 atti regionali' in result['answer']


@pytest.mark.parametrize(('text', 'found', 'expected_date', 'expected'), [
    ("1. l'ospedale cardarelli è autorizzato per ivosidenib", True, date(2026, 9, 30), 'Sì.'),
    ("Il Cardarelli era autorizzato a prescrivere ivosidenib al 01/01/2025?", False, date(2025, 1, 1), 'non risulta'),
])
def test_named_authorization_uses_structure_code_without_model(monkeypatch, text, found, expected_date, expected):
    name = 'A.O.R.N. Antonio Cardarelli'

    def oracle(sql, binds=None):
        if sql == assistant.AUTHORIZATION_STRUCTURE_SQL:
            assert binds == {'nome': 'cardarelli'}
            return [{'codice': 'STR001', 'denominazione': name, 'priorita': 1}]
        if sql == assistant.PRINCIPLE_NAMES_SQL:
            return [{'nome': 'ivosidenib'}]
        assert sql == assistant.queries.AUTHORIZATIONS
        assert binds['struttura'] == 'STR001'
        assert binds['principio'] == 'ivosidenib'
        assert binds['al'] == expected_date
        return [{'struttura': name, 'principio': 'ivosidenib'}] if found else []

    monkeypatch.setattr(assistant.database, 'query', oracle)
    monkeypatch.setattr(assistant, 'check_origin', lambda _: None)
    monkeypatch.setattr(assistant, 'client_key', lambda _: 'named-authorization-test')
    monkeypatch.setattr(assistant, 'interpret', lambda *args: pytest.fail('Il modello non va invocato'))
    result = assistant.ask(assistant.Question(text=text), None)
    assert result['provider'] == 'catalogo_locale'
    assert result['reference_date'] == expected_date
    assert bool(result['rows']) is found
    assert result['answer'] == result['spoken_answer']
    assert expected in result['answer'] and name in result['answer']


def test_ambiguous_named_authorization_requests_structure(monkeypatch):
    def oracle(sql, binds):
        assert sql == assistant.AUTHORIZATION_STRUCTURE_SQL
        return [{'codice': 'STR001', 'denominazione': 'San Giovanni A', 'priorita': 1},
                {'codice': 'STR002', 'denominazione': 'San Giovanni B', 'priorita': 1}]

    monkeypatch.setattr(assistant.database, 'query', oracle)
    result = assistant.named_authorization(action(), 'san giovanni')
    assert result['rows'] == []
    assert 'più strutture' in result['answer']
    assert result['suggestions'][1].startswith('STR002 è autorizzato')


def test_blank_principle_requests_clarification(monkeypatch):
    monkeypatch.setattr(assistant.database,'query',lambda *a,**k:pytest.fail('Non deve interrogare Oracle per un principio vuoto'))
    result=assistant.execute_action(action(principle='   '))
    assert result['sql'] is None and result['rows']==[]


def test_authorizations_reports_truncation_and_escapes_wildcards(monkeypatch):
    calls=[]
    monkeypatch.setattr(assistant.database,'query',lambda sql,binds:(calls.append(binds) or [{'id':i} for i in range(51)]))
    result=assistant.execute_action(action(principle='name_%!'))
    assert len(result['rows'])==50 and result['has_more'] is True
    assert calls[0]['principio']=='%name!_!%!!%' and calls[0]['limit']==51
    assert 'troncato' in result['answer']


def test_spoken_authorization_suggests_confirmed_principle_without_switching_drug(monkeypatch):
    searches = []
    def oracle(sql, binds=None):
        if sql == assistant.PRINCIPLE_NAMES_SQL:
            return [{'nome': 'bosutinib'}, {'nome': 'ivosidenib'}]
        searches.append(binds['principio'])
        return [{'struttura': 'Centro documentato'}] if binds['principio'] == '%ivosidenib%' else []

    monkeypatch.setattr(assistant.database, 'query', oracle)
    monkeypatch.setattr(assistant, 'check_origin', lambda _: None)
    monkeypatch.setattr(assistant, 'client_key', lambda _: 'spoken-typo-test')
    monkeypatch.setattr(assistant, 'interpret', lambda *args: pytest.fail('Il caso noto è locale'))
    monkeypatch.setattr(assistant, 'speech_ticket', lambda answer: answer)
    text = 'Ciao, mi puoi dire quali centri sono autorizzati per i bossini dei nib al 01/01/2025?'
    result = assistant.ask(assistant.Question(text=text), None)
    assert result['rows'] == []
    assert result['answer'].endswith('Forse intendevi ivosidenib?')
    assert result['speech_ticket'] == result['answer']
    assert searches == ['%bossini dei nib%']
    followup, = result['suggestions']
    assert followup.endswith('ivosidenib al 2025-01-01?')
    confirmed = assistant.ask(assistant.Question(text=followup), None)
    assert confirmed['reference_date'] == date(2025, 1, 1)
    assert confirmed['rows'] == [{'struttura': 'Centro documentato'}]
    assert searches == ['%bossini dei nib%', '%ivosidenib%']


@pytest.mark.parametrize(('term', 'names', 'message', 'has_suggestion'), [
    ('ivozidenib', ['ivosidenib', 'cabozantinib'], 'Forse intendevi ivosidenib?', True),
    ('ivosidenib', ['ivosidenib', 'cabozantinib'], 'non risultano centri autorizzati', False),
    ('antipiretico', ['ivosidenib', 'cabozantinib'], 'Non riconosco', False),
    ('ivosxdenib', ['ivosidenib', 'ivosadenib'], 'Non riconosco', False),
    ('bossini dei nib', ['bosutinib'], 'Non riconosco', False),
])
def test_empty_authorizations_distinguishes_catalog_matches_and_guesses(monkeypatch, term, names, message, has_suggestion):
    def oracle(sql, binds=None):
        return [{'nome': name} for name in names] if sql == assistant.PRINCIPLE_NAMES_SQL else []

    monkeypatch.setattr(assistant.database, 'query', oracle)
    result = assistant.execute_action(action(principle=term))
    assert message in result['answer']
    assert result['rows'] == []
    assert bool(result['suggestions']) is has_suggestion


def test_centers_applies_structure(monkeypatch):
    calls=[];monkeypatch.setattr(assistant.database,'query',lambda sql,binds:(calls.append((sql,binds)) or []))
    assistant.execute_action(action(intent='centers',structure='STR001'))
    assert calls[0][1]['code']=='STR001' and ':code' in calls[0][0]


def test_invalid_dates_rejected_before_database(monkeypatch):
    monkeypatch.setattr(assistant.database,'query',lambda *a:pytest.fail('Intervallo invalido'))
    with pytest.raises(HTTPException) as error:
        assistant.execute_action(action(start=date(2026,1,1),end=date(2025,1,1)))
    assert error.value.status_code==422


@pytest.mark.parametrize('local',[None,[],{'message':None}])
def test_local_invalid_schema_is_service_error(monkeypatch,local):
    monkeypatch.setattr(assistant,'http_json',lambda *a,**k:local)
    monkeypatch.delenv('HEALTH_OPENAI_API_KEY',raising=False)
    with pytest.raises(HTTPException) as error:assistant.interpret('domanda pubblica',False)
    assert error.value.status_code==503


def test_gpt_receives_only_public_vocabulary(monkeypatch):
    monkeypatch.setenv('HEALTH_OPENAI_API_KEY','qa-dummy-key')
    monkeypatch.setattr(assistant.database,'query',lambda *a:[{'nome':'ivosidenib'}])
    monkeypatch.setattr(assistant,'reserve_external_quota',lambda:None)
    payloads=[]
    def provider(url,payload,*args,**kwargs):
        if 'openai.com' not in url:raise urllib.error.URLError('offline')
        payloads.append(payload)
        return {'status':'completed','output':[{'content':[{'type':'output_text','text':action(intent='help').model_dump_json()}]}]}
    monkeypatch.setattr(assistant,'http_json',provider)
    assistant.interpret('Mario Rossi nato il 1980-01-01 ha diabete: spesa ivosidenib?',True)
    sent=json.dumps(payloads[0],ensure_ascii=False)
    assert 'Mario' not in sent and 'Rossi' not in sent and 'diabete' not in sent and '1980-01-01' not in sent
    assert 'ivosidenib' in sent


@pytest.mark.parametrize('response',[None,{'status':'incomplete'},{'output':[{'content':[{'type':'refusal','refusal':'no'}]}]},{'output':[{'content':[{'type':'output_text','text':'invalid'}]}]}])
def test_gpt_failure_is_controlled(monkeypatch,response):
    monkeypatch.setenv('HEALTH_OPENAI_API_KEY','qa-dummy-key')
    monkeypatch.setattr(assistant,'minimized_public_context',lambda text:'{}')
    monkeypatch.setattr(assistant,'reserve_external_quota',lambda:None)
    def provider(url,*args,**kwargs):
        if 'openai.com' not in url:raise urllib.error.URLError('offline')
        return response
    monkeypatch.setattr(assistant,'http_json',provider)
    with pytest.raises(HTTPException) as error:assistant.interpret('spesa',True)
    assert error.value.status_code==503


def test_emergency_reason_and_name_cannot_be_blank():
    with pytest.raises(ValidationError):Emergency(codice_fiscale='RSSMRA80A01F839U',reason=' '*40)
    with pytest.raises(ValidationError):Registration(email='qa@example.invalid',display_name='  ',password='synthetic-password')


def test_password_hash_concurrency_is_bounded():
    for _ in range(3):assert security._password_capacity.acquire(blocking=False)
    try:
        with pytest.raises(HTTPException) as error:security.password_hash('synthetic-password')
        assert error.value.status_code==429
    finally:
        for _ in range(3):security._password_capacity.release()


@pytest.mark.oracle
@pytest.mark.skipif(__import__('os').getenv('HEALTH_TEST_ORACLE')!='1',reason='Oracle richiesto')
def test_principle_filter_matches_independent_oracle_count():
    result=assistant.execute_action(action(intent='overview'))
    expected=assistant.database.query("SELECT COUNT(DISTINCT paziente_codice) total FROM v_piani WHERE LOWER(principio)='ivosidenib' AND data_emissione<=DATE '2026-09-30' AND data_scadenza>=DATE '2026-09-30'")[0]['total']
    assert result['rows'][0]['pazienti_attivi']==expected
    assert 'ai_principle' in result['parameters']



def test_reporting_dates_are_local_and_explicit():
    assert assistant.local_reporting_dates('Spesa dal 01/01/2025 al 2025-12-31')=={'start':date(2025,1,1),'end':date(2025,12,31)}
    assert assistant.local_reporting_dates('Spesa nel 2025')=={'start':date(2025,1,1),'end':date(2025,12,31)}
    assert assistant.local_reporting_dates('Spesa ultimi 30 giorni')=={'start':date(2026,9,1),'end':date(2026,9,30)}
    assert assistant.local_reporting_dates('Persona nata il 1980-01-01')=={}
    with pytest.raises(HTTPException):assistant.local_reporting_dates('Spesa dal 2025-99-99')


def test_monthly_reservation_blocks_before_provider(monkeypatch):
    from contextlib import contextmanager
    monkeypatch.setenv('HEALTH_GPT_DAILY_CALLS','10')
    monkeypatch.setenv('HEALTH_GPT_MONTHLY_MICRO_USD','5000000')
    class Cursor:
        def execute(self,*args,**kwargs):pass
    @contextmanager
    def tx():yield Cursor()
    monkeypatch.setattr(assistant,'transaction',tx)
    monkeypatch.setattr(assistant,'query',lambda *a,**kw:[{'used':4_990_000}])
    with pytest.raises(HTTPException) as error:assistant.reserve_external_quota()
    assert error.value.status_code==429


def test_paid_fallback_disabled_without_explicit_monthly_budget(monkeypatch):
    monkeypatch.setenv('HEALTH_GPT_DAILY_CALLS','10')
    monkeypatch.delenv('HEALTH_GPT_MONTHLY_MICRO_USD',raising=False)
    with pytest.raises(HTTPException) as error:assistant.reserve_external_quota()
    assert error.value.status_code==503


@pytest.mark.oracle
@pytest.mark.skipif(__import__('os').getenv('HEALTH_TEST_ORACLE')!='1',reason='Oracle richiesto')
def test_monthly_budget_reservation_is_atomic_in_oracle(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from health.portal.store import transaction,portal_db
    class FutureDate:
        @staticmethod
        def today():return date(2099,12,31)
    monkeypatch.setattr(assistant,'quota_date',FutureDate.today)
    monkeypatch.setenv('HEALTH_GPT_DAILY_CALLS','10')
    monkeypatch.setenv('HEALTH_GPT_MONTHLY_MICRO_USD','40000')
    keys=['gpt-budget:2099-12','gpt:2099-12-31']
    try:
        with transaction() as cur:
            for key in keys:cur.execute('DELETE FROM hp_quota WHERE quota_key=:key',{'key':key})
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda _:assistant.reserve_external_quota(),range(2)))
        with pytest.raises(HTTPException) as error:assistant.reserve_external_quota()
        assert error.value.status_code==429
        values={r['quota_key']:r['used'] for r in portal_db.query("SELECT quota_key,used FROM hp_quota WHERE quota_key IN(:a,:b)",dict(a=keys[0],b=keys[1]))}
        assert values=={keys[0]:40000,keys[1]:2}
    finally:
        with transaction() as cur:
            for key in keys:cur.execute('DELETE FROM hp_quota WHERE quota_key=:key',{'key':key})
