from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from health.main import app, get_database
from health.pharmacies import apoteca_reports_available, current_observations, packages
from health.portal import access
from health.portal.router import Invite


def test_director_with_mfa_is_bound_to_the_assigned_structure(monkeypatch):
    monkeypatch.setenv('APP_ENV','production')
    monkeypatch.setenv('HEALTH_COURSE_LOCAL_ANALYTICS','1')
    account = {'role':'director','director_structure':'A','factor_level':2}
    monkeypatch.setattr(access,'current_account',lambda request: account)

    class Reader:
        def query(self, sql, binds):
            assert binds['struttura']=='A'
            return [{'piani_attivi':1}]

    monkeypatch.setitem(app.dependency_overrides,get_database,Reader)
    with TestClient(app) as client:
        assert client.get('/api/indicatori').json()=={'piani_attivi':1}
        assert client.get('/api/indicatori?struttura=B').status_code==403
        account['factor_level']=1
        assert client.get('/api/indicatori').status_code==403
        account['role']='reviewer'
        assert client.get('/api/indicatori').status_code==403


def test_no_session_no_private_analytics(monkeypatch):
    monkeypatch.setenv('APP_ENV','production')
    with TestClient(app) as client:
        for path in ('/api/analisi/accesso','/api/indicatori','/api/spesa','/api/erogazioni-struttura'):
            response=client.get(path)
            assert response.status_code==401
            assert response.headers['cache-control']=='no-store'


def test_director_invite_has_a_structure_and_no_patient():
    assert Invite(email='q@example.org',role='director',director_structure='123').director_structure=='123'
    with pytest.raises(ValidationError):
        Invite(email='q@example.org',role='director')
    with pytest.raises(ValidationError):
        Invite(email='q@example.org',role='director',director_structure='123',patient_code='X')


def test_pharmacy_website_or_expired_observation_never_confirms_stock():
    now=datetime(2026,12,3,17,tzinfo=timezone.utc)
    valid={'aic':'000000001','farmacia':'X','canale':'ritiro_in_sede','esito':'disponibile',
           'verificata_il':'2026-12-03T16:00:00+00:00','valida_fino':'2026-12-03T18:00:00+00:00'}
    assert current_observations([valid,{**valid,'canale':'sito_web'},
        {**valid,'verificata_il':'2026-12-03T12:00:00+00:00'},
        {**valid,'valida_fino':'2026-12-03T17:00:00+00:00'}],now)==[valid]
    assert any(aic.startswith('0') for aic in packages())


def test_only_public_packages_can_be_searched_by_aic_or_name():
    with TestClient(app) as client:
        assert client.get('/api/farmacie/prodotti', params={'q': '012745218'}).json() == []
        similar = client.get('/api/farmacie/prodotti', params={'q': 'tachipirina'}).json()
        assert similar and all(row['regime'] == 'OTC' and row['aic'] != '012745218' for row in similar)
        assert client.get('/api/farmacie/disponibilita/012745218').status_code == 404
        assert client.get('/api/farmacie/disponibilita/999999999').status_code == 404

        rows = client.get('/api/farmacie/prodotti', params={'q': '024352039'}).json()
        assert [(row['aic'], row['nome'], row['regime']) for row in rows] == [('024352039', 'GAVISCON', 'OTC')]
        info = client.get('/api/farmacie/disponibilita/024352039').json()
        assert info['cercafarmaco'] == 'https://www.cercafarmaco.it/cerca?q=024352039'
        assert info['centri'] == []


def test_hospital_medicine_shows_prescribers_without_pharmacy_stock():
    with TestClient(app) as client:
        drugs = client.get('/api/farmacie/prodotti', params={'q': 'keytruda'}).json()
        package = next(row for row in drugs if row['nome'] == 'KEYTRUDA' and row['regime'] == 'OSP')
        info = client.get('/api/farmacie/disponibilita/' + package['aic']).json()
        assert info['centri']
        assert all(row['edizione'] == '2026-11-27' and row['patologia'] for row in info['centri'])
        assert any(row['registro'] == 'KEYTRUDA - INLYTA' for row in info['centri'])
        assert info['cercafarmaco'] is None
        assert info['conferme'] == info['segnalazioni'] == []


def test_direct_distribution_is_separate_from_prescribers_and_stock():
    with TestClient(app) as client:
        directory = client.get('/api/farmacie/punti-ritiro').json()
        assert {site['provincia'] for site in directory['sedi']} == {'AV', 'BN', 'CE', 'NA', 'SA'}
        assert any(site['nome'] == 'San Giovanni Bosco' for site in directory['sedi'])
        epclusa = client.get('/api/farmacie/disponibilita/044928012').json()
        assert epclusa['centri']
        assert {site['nome'] for path in epclusa['percorsi_ritiro'] if path['tipo'] == 'dispensazione'
                for site in path['sedi']} == {'Ospedale Domenico Cotugno', 'Ospedale Sant’Anna e San Sebastiano'}
        assert epclusa['conferme'] == epclusa['segnalazioni'] == []

        three_pens = client.get('/api/farmacie/disponibilita/044648044').json()
        one_pen = client.get('/api/farmacie/disponibilita/044648032').json()
        assert three_pens['percorsi_ritiro'][0]['tipo'] == 'condizionale'
        assert three_pens['percorsi_ritiro'][0]['sedi'] == []
        assert one_pen['percorsi_ritiro'] == []
        osp = client.get('/api/farmacie/disponibilita/044386023').json()
        assert osp['centri'] and osp['percorsi_ritiro'] == []
        assert client.get('/api/farmacie/disponibilita/024352039').json()['percorsi_ritiro'] == []



def test_direct_distribution_uses_exact_aic_and_separates_therapy_stages():
    with TestClient(app) as client:
        tecfidera = client.get('/api/farmacie/prodotti', params={'q': 'tecfidera'}).json()
        assert {row['aic'] for row in tecfidera if row['regime'] == 'RR'} == {'043217013', '043217025'}
        info = client.get('/api/farmacie/disponibilita/043217013').json()
        assert info['cercafarmaco'] is None
        assert info['percorsi_ritiro'][0]['titolo'].startswith('Primo ciclo')

        sativex = client.get('/api/farmacie/disponibilita/040548113').json()['percorsi_ritiro']
        first, later = sativex[:2]
        assert {site['tipo'] for site in first['sedi']} == {'Farmacia ospedaliera'}
        assert 'Ospedale del Mare' in {site['nome'] for site in first['sedi']}
        assert 'Distretto 14 · Teano e Sessa Aurunca' in {site['nome'] for site in later['sedi']}
        assert 'Farmacia del presidio di Ariano Irpino' in {site['nome'] for site in later['sedi']}
        assert all(path['documenti'] for path in (first, later))

        psoriasis = client.get('/api/farmacie/disponibilita/045493018').json()
        assert not any(path['tipo'] == 'dispensazione' for path in psoriasis['percorsi_ritiro'])



def test_apoteca_requires_same_package_same_address_and_explicit_availability():
    address = 'Via Bartolo Longo, 66/A, 80147, Napoli'
    page = f'<span>{address}</span><p >codice: 012745168<br/></p>'
    assert apoteca_reports_available(page + '<div class="in_disponibilita"> Prodotto disponibile </div>', '012745168', address)
    assert not apoteca_reports_available(page + '<div>Disponibile ritiro in farmacia</div>', '012745168', address)
    assert not apoteca_reports_available(page + '<div class="in_disponibilita">Solitamente disponibile in 1-2 giorni</div>', '012745168', address)
    assert not apoteca_reports_available(page + '<div class="in_disponibilita">Prodotto disponibile</div>', '012745028', address)
    assert not apoteca_reports_available(page + '<div class="in_disponibilita">Prodotto disponibile</div>', '012745168', 'Via Avezzana, 1')


def test_candidate_links_prioritize_the_exact_pack_size_and_form(monkeypatch):
    from health import pharmacy_index

    links = (
        '/nurofen12cpr-riv-200mg.html',
        '/nurofen24cpr-riv-200mg.html',
        '/nurofen24bust-200mg.html',
    )
    monkeypatch.setattr(pharmacy_index, 'link_index', lambda: {'nurofen': links})
    assert pharmacy_index.candidates('NUROFEN', '200 MG COMPRESSE RIVESTITE - 24 COMPRESSE')[0] == links[1]
    assert pharmacy_index.candidates('ALTRO', '20 COMPRESSE') == []


def test_analyst_scopes_generated_statement_and_binds_the_preview(monkeypatch):
    from health.analyst import scoped_sql, seal, unseal

    monkeypatch.setenv('HEALTH_ANALYST_SIGNING_KEY','unit-test')
    query = "SELECT SUM(spesa_euro) AS totale FROM ha_spesa WHERE mese LIKE '2026-%' OR area='Oncologia'"
    sql, binds, view = scoped_sql(query,'AZIENDA_A')
    assert view == 'ha_spesa'
    assert 'AND struttura_codice = :sede_direttore' in sql
    assert binds == {'v0':'2026-%','v1':'Oncologia','sede_direttore':'AZIENDA_A'}
    ticket = seal('utente',query,'AZIENDA_A')
    assert unseal(ticket,'utente','AZIENDA_A') == query
    from fastapi import HTTPException
    with pytest.raises(HTTPException):
        unseal(ticket,'utente','AZIENDA_B')
    with pytest.raises(ValueError):
        scoped_sql('SELECT COUNT(*) FROM ha_centri','AZIENDA_A')
