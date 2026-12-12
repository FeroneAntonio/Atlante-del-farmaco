"""Collaudo Oracle reale: isolamento, CSRF, ruoli, deleghe, emergenza e cifratura."""
import base64
import os
import secrets
from pathlib import Path

import oracledb
import pytest
from fastapi.testclient import TestClient

from health.config import Settings
from health.main import app
from health.portal.security import cf_values, limiter, password_hash
from health.portal.store import uid

pytestmark=[pytest.mark.oracle,pytest.mark.skipif(os.getenv('HEALTH_TEST_ORACLE')!='1',reason='Oracle richiesto')]
RUN_ID=secrets.token_hex(8)
PASSWORD='Test-'+secrets.token_urlsafe(20)
ORIGIN='http://127.0.0.1:8046'


@pytest.fixture(scope='module')
def accounts():
    settings=Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as conn:
        cur=conn.cursor()
        cur.execute('SELECT codice FROM paziente ORDER BY codice FETCH FIRST 2 ROWS ONLY')
        patients=[r[0] for r in cur]
        cur.execute('SELECT codice FROM medico FETCH FIRST 1 ROW ONLY');medic=cur.fetchone()[0]
        result={}
        for index,role in enumerate(('patient','patient','clinician','admin','reviewer','member')):
            key=f'p{index}' if index<2 else role
            account_id=uid();email=f'qa-portal-{RUN_ID}-{account_id}@example.invalid'
            cf='RSSMRA80A01F839U' if index==0 else None
            lookup,encrypted=cf_values(cf) if cf else (None,None)
            cur.execute('''INSERT INTO hp_account(id,email,display_name,password_hash,role,patient_code,clinician_code,cf_lookup,cf_cipher)
                VALUES(:id,:email,:name,:password,:role,:patient,:clinician,:lookup,:encrypted)''',
                dict(id=account_id,email=email,name='QA sintetico',password=password_hash(PASSWORD),role=role,
                     patient=patients[index] if index<2 else None,clinician=medic if role=='clinician' else None,lookup=lookup,encrypted=encrypted))
            result[key]={'id':account_id,'email':email}
        conn.commit()
        yield result
        # Pulizia riservata al proprietario. Il runtime non può cancellare l'audit.
        ids=[item['id'] for item in result.values()]
        cur.execute("SELECT id FROM hp_account WHERE email LIKE :pattern", {"pattern":f"qa-portal-{RUN_ID}-%@example.invalid"})
        ids=list(set(ids+[row[0] for row in cur]))
        for account_id in ids:
            cur.execute('DELETE FROM hp_reset WHERE account_id=:id OR created_by=:id',{'id':account_id})
            cur.execute('DELETE FROM hp_mfa WHERE account_id=:id',{'id':account_id})
            cur.execute('DELETE FROM hp_comment WHERE account_id=:id OR ticket_id IN(SELECT id FROM hp_ticket WHERE account_id=:id)',{'id':account_id})
            for table,column in [('hp_session','account_id'),('hp_saved','account_id'),('hp_document','owner_id'),('hp_review','author_id'),('hp_ticket','account_id'),('hp_audit','actor_id')]:
                cur.execute(f'DELETE FROM {table} WHERE {column}=:id',{'id':account_id})
            cur.execute('DELETE FROM hp_invite WHERE created_by=:id',{'id':account_id})
            cur.execute('DELETE FROM hp_delegation WHERE owner_id=:id OR delegate_id=:id',{'id':account_id})
            cur.execute('DELETE FROM hp_emergency WHERE clinician_id=:id OR patient_id=:id',{'id':account_id})
        for account_id in ids:
            cur.execute('DELETE FROM hp_pairing WHERE account_id=:id',{'id':account_id})
        for account_id in ids:
            cur.execute('DELETE FROM hp_account WHERE id=:id',{'id':account_id})
        conn.commit()


@pytest.fixture(autouse=True)
def reset_limits(monkeypatch,tmp_path):
    limiter._events.clear()
    monkeypatch.setenv('HEALTH_PUBLIC_ORIGIN',ORIGIN)
    monkeypatch.setenv('HEALTH_PRIVATE_DIR',str(tmp_path))


def client(accounts,role):
    cli=TestClient(app,base_url=ORIGIN)
    response=cli.post('/api/portal/login',json={'identifier':accounts[role]['email'],'password':PASSWORD},headers={'Origin':ORIGIN})
    assert response.status_code==200,response.text
    cli.headers.update({'Origin':ORIGIN,'X-CSRF-Token':response.json()['csrf']})
    return cli


def test_login_cookie_csrf_and_logout(accounts):
    cli=client(accounts,'member')
    assert 'HttpOnly' in cli.post('/api/portal/login',json={'identifier':accounts['member']['email'],'password':PASSWORD}).headers.get('set-cookie','')
    assert cli.get('/api/portal/me').json()['role']=='member'
    assert cli.get('/api/portal/me').headers['cache-control']=='no-store'
    cli.headers.pop('X-CSRF-Token')
    assert cli.post('/api/portal/logout').status_code==403
    cli.headers['X-CSRF-Token']=cli.cookies['health_csrf']
    assert cli.post('/api/portal/logout').status_code==200
    assert cli.get('/api/portal/me').status_code==401


def test_origin_required_and_wrong_password(accounts):
    cli=TestClient(app,base_url=ORIGIN)
    body={'identifier':accounts['member']['email'],'password':'bad'}
    assert cli.post('/api/portal/login',json=body).status_code==403
    assert cli.post('/api/portal/login',json=body,headers={'Origin':'https://evil.invalid'}).status_code==403
    assert cli.post('/api/portal/login',json=body,headers={'Origin':ORIGIN}).status_code==401


def test_registration_cannot_self_assign_role(accounts):
    cli=TestClient(app,base_url=ORIGIN)
    email=f'qa-portal-{RUN_ID}-{uid()}@example.invalid'
    r=cli.post('/api/portal/register',json={'email':email,'display_name':'QA member','password':PASSWORD,'role':'admin','patient_code':'anything'},headers={'Origin':ORIGIN})
    assert r.status_code==201,r.text
    assert cli.get('/api/portal/me').json()['role']=='member'
    assert cli.get('/api/portal/me').json()['patient_code'] is None


def test_identifier_is_not_authentication(accounts):
    cli=TestClient(app,base_url=ORIGIN)
    r=cli.post('/api/portal/login',json={'identifier':'RSSMRA80A01F839U','password':'wrong'},headers={'Origin':ORIGIN})
    assert r.status_code==401
    r=cli.post('/api/portal/login',json={'identifier':'RSSMRA80A01F839U','password':PASSWORD},headers={'Origin':ORIGIN})
    assert r.status_code==200


def test_clinical_cross_account_and_admin_denied(accounts):
    cli=client(accounts,'p0')
    r=cli.get('/api/portal/clinical/'+accounts['p0']['id'])
    assert r.status_code==200,r.text
    assert r.json()['dataset'].startswith('Dati sintetici')
    assert cli.get('/api/portal/clinical/'+accounts['p1']['id']).status_code==404
    assert client(accounts,'admin').get('/api/portal/clinical/'+accounts['p0']['id']).status_code==404


def test_delegation_grant_and_immediate_revocation(accounts):
    owner=client(accounts,'p0');delegate=client(accounts,'member')
    response=owner.post('/api/portal/delegations',json={'email':accounts['member']['email'],'days':1,'recipient_code':delegate.post('/api/portal/delegations/pairing').json()['code']})
    assert response.status_code==201,response.text
    resource='/api/portal/clinical/'+accounts['p0']['id']
    assert delegate.get(resource).status_code==200
    assert owner.delete('/api/portal/delegations/'+response.json()['id']).status_code==200
    assert delegate.get(resource).status_code==404


def test_emergency_requires_verified_clinician_and_reason(accounts):
    body={'codice_fiscale':'RSSMRA80A01F839U','reason':'Valutazione sintetica di emergenza per il collaudo del progetto'}
    assert client(accounts,'member').post('/api/portal/emergencies',json=body).status_code==403
    doctor=client(accounts,'clinician')
    assert doctor.post('/api/portal/emergencies',json={**body,'reason':'breve'}).status_code==422
    r=doctor.post('/api/portal/emergencies',json=body)
    assert r.status_code==201,r.text
    assert doctor.get('/api/portal/clinical/'+accounts['p0']['id']).status_code==200
    assert any(x['action']=='emergency.open' for x in client(accounts,'p0').get('/api/portal/audit').json())


def test_document_encrypted_and_hidden_from_delegate(accounts):
    owner=client(accounts,'p1');delegate=client(accounts,'member')
    r=owner.post('/api/portal/delegations',json={'email':accounts['member']['email'],'recipient_code':delegate.post('/api/portal/delegations/pairing').json()['code']})
    assert r.status_code==201
    import io
    from pypdf import PdfWriter
    writer=PdfWriter();writer.add_blank_page(width=100,height=100)
    stream=io.BytesIO();writer.write(stream);original=stream.getvalue()
    body={'title':'Documento QA','content_base64':base64.b64encode(original).decode(),'hidden':True}
    r=owner.post('/api/portal/documents',json=body)
    assert r.status_code==201,r.text
    doc=r.json()['id'];resource='/api/portal/documents/'+doc
    assert owner.get(resource).content==original
    assert r.json()['checks']['pages']==1
    assert delegate.get(resource).status_code==404
    path=Path(os.environ['HEALTH_PRIVATE_DIR'])/'documents'/(doc+'.enc')
    assert not path.read_bytes().startswith(b'%PDF-')
    assert owner.patch(resource,json={'hidden':False}).status_code==200
    assert delegate.get(resource).status_code==200


def test_ticket_and_saved_ownership(accounts):
    one=client(accounts,'p0');two=client(accounts,'p1')
    r=one.post('/api/portal/tickets',json={'kind':'bug','title':'QA isolation','body':'Passi di riproduzione sintetici'})
    assert r.status_code==201,r.text
    resource='/api/portal/tickets/'+r.json()['id']
    assert two.get(resource).status_code==404
    assert two.post(resource+'/comments',json={'body':'unauthorized'}).status_code==404
    assert one.post(resource+'/comments',json={'body':'verifica commento'}).status_code==201
    assert one.patch(resource,json={'state':'resolved'}).status_code==403
    r=one.post('/api/portal/saved',json={'kind':'question','label':'Domanda QA','payload':{'text':'spesa'}})
    assert r.status_code==201
    assert two.delete('/api/portal/saved/'+r.json()['id']).status_code==404
    assert one.delete('/api/portal/saved/'+r.json()['id']).status_code==200


def test_saved_search_accepts_only_known_sections_and_is_private(accounts):
    member = client(accounts, 'member')
    patient = client(accounts, 'p0')
    path = '/api/portal/saved'
    for section, query in (('pharmacy', '012745218'), ('research', 'diabete tipo 1')):
        request = {'kind': 'search', 'label': 'Ricerca', 'payload': {'section': section, 'query': f'  {query}  '}}
        result = member.post(path, json=request)
        assert result.status_code == 201, result.text
        item = next(row for row in member.get(path).json() if row['id'] == result.json()['id'])
        assert item['label'] == query
        assert patient.delete(f"{path}/{item['id']}").status_code == 404
        assert member.delete(f"{path}/{item['id']}").status_code == 200
    for payload in ({'section': 'external', 'query': 'Qualsiasi'}, {'section': 'research', 'query': '  '}):
        assert member.post(path, json={'kind': 'search', 'label': 'Ricerca', 'payload': payload}).status_code == 422


def test_runtime_cannot_modify_audit_or_clinical_data(accounts):
    with oracledb.connect(user=os.environ['ORACLE_PORTAL_USER'],password=os.environ['ORACLE_PORTAL_PASSWORD'],dsn=os.environ['ORACLE_DSN']) as conn:
        cur=conn.cursor()
        for sql in ('DELETE FROM hp_audit WHERE 1=0','UPDATE health.paziente SET sesso=sesso WHERE 1=0','CREATE TABLE qa_unallowed(id NUMBER)'):
            with pytest.raises(oracledb.DatabaseError):
                cur.execute(sql)
        conn.rollback()


def test_body_limit_and_injection(accounts):
    cli=client(accounts,'member')
    r=cli.post('/api/portal/tickets',content='x'*65000,headers={'Content-Type':'application/json'})
    assert r.status_code==413
    r=cli.post('/api/portal/login',json={'identifier':"' OR 1=1 --@example.invalid",'password':PASSWORD})
    assert r.status_code in (401,422)



def register_member():
    cli=TestClient(app,base_url=ORIGIN)
    email=f'qa-portal-{RUN_ID}-{uid()}@example.invalid'
    response=cli.post('/api/portal/register',json={'email':email,'display_name':'QA protezione','password':PASSWORD},headers={'Origin':ORIGIN})
    assert response.status_code==201
    cli.headers.update({'Origin':ORIGIN,'X-CSRF-Token':response.json()['csrf']})
    return cli,email


def test_mfa_enrollment_replay_recovery_and_password_reset(accounts):
    import pyotp
    cli,email=register_member()
    response=cli.post('/api/portal/mfa/enroll',json={'password':PASSWORD})
    assert response.status_code==200
    enrollment=response.json();secret=enrollment['secret']
    assert enrollment['qr_data_url'].startswith('data:image/svg+xml;base64,')
    assert cli.get('/api/portal/mfa').json()['pending'] is True
    code=pyotp.TOTP(secret).now()
    response=cli.post('/api/portal/mfa/enable',json={'code':code})
    assert response.status_code==200
    recovery=response.json()['recovery_codes']
    assert len(recovery)==10
    assert cli.get('/api/portal/mfa').json()['session_factor_level']==2
    assert cli.post('/api/portal/logout').status_code==200
    # Lo stesso codice temporale già usato per l'enrollment non viene accettato di nuovo.
    response=cli.post('/api/portal/login',json={'identifier':email,'password':PASSWORD,'code':code})
    assert response.status_code==401
    response=cli.post('/api/portal/login',json={'identifier':email,'password':PASSWORD,'code':recovery[0]})
    assert response.status_code==200
    cli.headers['X-CSRF-Token']=response.json()['csrf']
    assert cli.get('/api/portal/mfa').json()['recovery_remaining']==9
    assert cli.post('/api/portal/logout').status_code==200
    assert cli.post('/api/portal/login',json={'identifier':email,'password':PASSWORD,'code':recovery[0]}).status_code==401
    response=cli.post('/api/portal/login',json={'identifier':email,'password':PASSWORD,'code':recovery[1]})
    assert response.status_code==200
    cli.headers['X-CSRF-Token']=response.json()['csrf']
    admin=client(accounts,'admin')
    issued=admin.post('/api/portal/recovery/issue',json={'email':email})
    assert issued.status_code==201
    token=issued.json()['token']
    reset=TestClient(app,base_url=ORIGIN,headers={'Origin':ORIGIN})
    body={'token':token,'new_password':PASSWORD+'reset'}
    assert reset.post('/api/portal/recovery/complete',json=body).status_code==422
    response=reset.post('/api/portal/recovery/complete',json={**body,'code':recovery[2]})
    assert response.status_code==200
    assert cli.get('/api/portal/me').status_code==401
    assert reset.post('/api/portal/recovery/complete',json={**body,'code':recovery[3]}).status_code==422
    assert reset.post('/api/portal/login',json={'identifier':email,'password':PASSWORD+'reset'}).status_code==422
    response=reset.post('/api/portal/login',json={'identifier':email,'password':PASSWORD+'reset','code':recovery[3]})
    assert response.status_code==200
    assert reset.get('/api/portal/mfa').json()['enabled'] is True


def test_password_change_rotates_session_and_revokes_others(accounts):
    cli,email=register_member()
    other=TestClient(app,base_url=ORIGIN,headers={'Origin':ORIGIN})
    assert other.post('/api/portal/login',json={'identifier':email,'password':PASSWORD}).status_code==200
    assert len(cli.get('/api/portal/sessions').json())==2
    response=cli.post('/api/portal/password',json={'password':PASSWORD,'new_password':PASSWORD+'new'})
    assert response.status_code==200
    assert other.get('/api/portal/me').status_code==401
    assert cli.get('/api/portal/me').status_code==200
    assert other.post('/api/portal/login',json={'identifier':email,'password':PASSWORD}).status_code==401
    assert other.post('/api/portal/login',json={'identifier':email,'password':PASSWORD+'new'}).status_code==200


def test_existing_member_can_redeem_verified_invite(accounts):
    cli,email=register_member()
    admin=client(accounts,'admin')
    response=admin.post('/api/portal/invites',json={'email':email,'role':'reviewer'})
    assert response.status_code==201
    token=response.json()['invite']
    response=cli.post('/api/portal/invites/redeem',json={'invite':token,'password':PASSWORD})
    assert response.status_code==200
    assert cli.get('/api/portal/me').json()['role']=='reviewer'


def test_assigned_clinician_can_read_comment_and_work_ticket(accounts):
    patient=client(accounts,'p0');admin=client(accounts,'admin');doctor=client(accounts,'clinician')
    response=patient.post('/api/portal/tickets',json={'kind':'care','title':'Percorso QA assegnato','body':'Richiesta sintetica senza dati clinici reali'})
    assert response.status_code==201
    resource='/api/portal/tickets/'+response.json()['id']
    assert doctor.get(resource).status_code==404
    response=admin.patch(resource,json={'state':'in_progress','assigned_to':accounts['clinician']['id']})
    assert response.status_code==200
    assert doctor.get(resource).status_code==200
    assert doctor.post(resource+'/comments',json={'body':'Presa in carico sintetica QA'}).status_code==201
    assert doctor.patch(resource,json={'state':'resolved'}).status_code==200
    assert doctor.get(resource).json()['assigned_to']==accounts['clinician']['id']
    assert doctor.patch(resource,json={'state':'closed'}).status_code==403
    assert admin.patch(resource,json={'state':'resolved','assigned_to':None}).status_code==200
    assert doctor.get(resource).status_code==404


def test_mfa_gate_applies_to_existing_emergency_and_staff_reads(accounts,monkeypatch):
    patient=client(accounts,'p0');doctor=client(accounts,'clinician');admin=client(accounts,'admin')
    emergency=doctor.post('/api/portal/emergencies',json={'codice_fiscale':'RSSMRA80A01F839U','reason':'Verifica sintetica del percorso di emergenza durante il collaudo'})
    assert emergency.status_code==201
    ticket=patient.post('/api/portal/tickets',json={'kind':'bug','title':'Verifica MFA lettura','body':'Segnalazione sintetica per controllo privilegi'})
    assert ticket.status_code==201
    reviewer=client(accounts,'reviewer')
    code=reviewer.post('/api/portal/delegations/pairing').json()['code']
    delegated=patient.post('/api/portal/delegations',json={'email':accounts['reviewer']['email'],'recipient_code':code})
    assert delegated.status_code==201
    monkeypatch.setenv('HEALTH_REQUIRE_STAFF_MFA','1')
    assert doctor.get('/api/portal/clinical/'+accounts['p0']['id']).status_code==403
    assert admin.get('/api/portal/tickets/'+ticket.json()['id']).status_code==403
    assert admin.post('/api/portal/tickets/'+ticket.json()['id']+'/comments',json={'body':'Non autorizzato prima di MFA'}).status_code==403
    assert patient.get('/api/portal/clinical/'+accounts['p0']['id']).status_code==200

    assert reviewer.get('/api/portal/clinical/'+accounts['p0']['id']).status_code==403
    assert patient.delete('/api/portal/delegations/'+delegated.json()['id']).status_code==200


def test_concurrent_session_creation_keeps_limit(accounts):
    from concurrent.futures import ThreadPoolExecutor
    from fastapi import Response
    from health.portal.router import issue_session
    from health.portal.store import transaction,portal_db
    target=accounts['member']['id']
    with transaction() as cur:
        cur.execute('DELETE FROM hp_session WHERE account_id=:id',{'id':target})
        for _ in range(4):issue_session(cur,target,Response())
    def create(_):
        with transaction() as cur:issue_session(cur,target,Response())
    with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(create,range(2)))
    assert portal_db.query('SELECT COUNT(*) n FROM hp_session WHERE account_id=:id',{'id':target})[0]['n']==5


def test_database_rejects_clinical_mapping_on_member(accounts):
    settings=Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as conn:
        cur=conn.cursor();cur.execute('SELECT codice FROM paziente FETCH FIRST 1 ROW ONLY');code=cur.fetchone()[0]
        with pytest.raises(oracledb.IntegrityError):
            cur.execute('UPDATE hp_account SET patient_code=:code WHERE id=:id',dict(code=code,id=accounts['member']['id']))
        conn.rollback()


def test_review_simulation_proves_before_after_and_structured_source(accounts):
    from datetime import timedelta
    settings=Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as conn:
        cur=conn.cursor();cur.execute('''SELECT id,atto_id,struttura_codice,principio_id,indicazione_codice,data_inizio
            FROM autorizzazione WHERE struttura_codice IS NOT NULL AND (data_fine IS NULL OR data_fine>data_inizio)
            FETCH FIRST 1 ROWS ONLY''');auth=cur.fetchone()
    cli=client(accounts,'reviewer')
    body=dict(title='Chiusura sintetica di collaudo',structure=auth[2],principle_id=auth[3],indication=auth[4],
        starts=(auth[5].date()+timedelta(days=1)).isoformat(),operation='close',source_act_id=auth[1],
        target_authorization_id=auth[0],rationale='Test sintetico: verifica inclusività intervalli e confronto prima dopo')
    response=cli.post('/api/portal/reviews',json=body);assert response.status_code==201,response.text
    item=response.json()['id'];result=cli.post('/api/portal/reviews/'+item+'/simulate')
    assert result.status_code==200,result.text
    data=result.json()
    assert data['references_exist'] and data['source_principle_structured_link']
    assert not data['source_semantically_verified'] and not data['changes_applied']
    assert data['impact']['authorized_after']<=data['impact']['authorized_before']
    assert data['proposal_sha256'] and data['version']==1


def test_delegation_requires_control_of_recipient_account_not_only_email(accounts):
    from health.portal.security import digest
    owner=client(accounts,'p0');recipient=client(accounts,'member')
    body={'email':accounts['member']['email']}
    assert owner.post('/api/portal/delegations',json=body).status_code==422
    assert owner.post('/api/portal/delegations',json={**body,'recipient_code':'x'*43}).status_code==422
    response=recipient.post('/api/portal/delegations/pairing')
    assert response.status_code==201 and response.headers['cache-control']=='no-store'
    code=response.json()['code'];assert len(code)==43
    # A valid code for another account/email must neither grant access nor consume it.
    assert owner.post('/api/portal/delegations',json={'email':accounts['p1']['email'],'recipient_code':code}).status_code==422
    granted=owner.post('/api/portal/delegations',json={**body,'recipient_code':code})
    assert granted.status_code==201 and granted.json()['recipient_confirmed']
    assert client(accounts,'p1').post('/api/portal/delegations',json={**body,'recipient_code':code}).status_code==422
    assert recipient.get('/api/portal/clinical/'+accounts['p0']['id']).status_code==200
    settings=Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as conn:
        cursor=conn.cursor()
        cursor.execute('SELECT token_hash,used_at FROM hp_pairing WHERE account_id=:id AND token_hash=:token',dict(id=accounts['member']['id'],token=digest(code)))
        stored=cursor.fetchone();assert stored[0]!=code and stored[1] is not None
        cursor.execute('SELECT detail FROM hp_audit WHERE actor_id=:id',{'id':accounts['member']['id']})
        assert all(code not in str(row[0]) for row in cursor)
    assert owner.delete('/api/portal/delegations/'+granted.json()['id']).status_code==200


def test_pairing_rotation_expiry_cancel_and_csrf(accounts):
    from health.portal.security import digest
    recipient=client(accounts,'member');owner=client(accounts,'p0')
    first=recipient.post('/api/portal/delegations/pairing').json()['code']
    second=recipient.post('/api/portal/delegations/pairing').json()['code']
    body={'email':accounts['member']['email']}
    assert owner.post('/api/portal/delegations',json={**body,'recipient_code':first}).status_code==422
    assert recipient.delete('/api/portal/delegations/pairing').status_code==200
    assert owner.post('/api/portal/delegations',json={**body,'recipient_code':second}).status_code==422
    third=recipient.post('/api/portal/delegations/pairing').json()['code']
    settings=Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as conn:
        cursor=conn.cursor();cursor.execute("UPDATE hp_pairing SET expires_at=SYS_EXTRACT_UTC(SYSTIMESTAMP)-INTERVAL '1' SECOND WHERE token_hash=:token",{'token':digest(third)});conn.commit()
    assert owner.post('/api/portal/delegations',json={**body,'recipient_code':third}).status_code==422
    recipient.headers.pop('X-CSRF-Token')
    assert recipient.post('/api/portal/delegations/pairing').status_code==403
    assert recipient.delete('/api/portal/delegations/pairing').status_code==403


def test_legacy_unpaired_delegation_is_visible_but_cannot_authorize(accounts):
    recipient=TestClient(app,base_url=ORIGIN,headers={'Origin':ORIGIN})
    registered=recipient.post('/api/portal/register',json={'email':f'qa-portal-{RUN_ID}-{uid()}@example.invalid','password':PASSWORD,'display_name':'QA legacy recipient'})
    assert registered.status_code==201
    recipient_id=registered.json()['id']
    legacy=uid();settings=Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as conn:
        cursor=conn.cursor()
        cursor.execute("INSERT INTO hp_delegation(id,owner_id,delegate_id,expires_at) VALUES(:id,:owner,:delegate,SYS_EXTRACT_UTC(SYSTIMESTAMP)+INTERVAL '1' DAY)",
                       dict(id=legacy,owner=accounts['p1']['id'],delegate=recipient_id));conn.commit()
    owner=client(accounts,'p1')
    rows=owner.get('/api/portal/delegations').json()
    assert next(row for row in rows if row['id']==legacy)['recipient_confirmed']==0
    assert recipient.get('/api/portal/clinical/'+accounts['p1']['id']).status_code==404
    assert owner.delete('/api/portal/delegations/'+legacy).status_code==200


def test_pairing_single_use_with_two_real_concurrent_oracle_transactions(accounts):
    from concurrent.futures import ThreadPoolExecutor
    import threading
    from health.portal.security import digest
    recipient=client(accounts,'member')
    code=recipient.post('/api/portal/delegations/pairing').json()['code']
    owners=[client(accounts,'p0'),client(accounts,'p1')];barrier=threading.Barrier(2)
    def redeem(owner):
        barrier.wait(timeout=5)
        return owner.post('/api/portal/delegations',json={'email':accounts['member']['email'],'recipient_code':code})
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(redeem,owners))
    assert sorted(result.status_code for result in results)==[201,422]
    settings=Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as conn:
        cursor=conn.cursor();cursor.execute('SELECT COUNT(*) FROM hp_delegation WHERE pairing_hash=:token',{'token':digest(code)})
        assert cursor.fetchone()[0]==1
    for index,result in enumerate(results):
        if result.status_code==201:assert owners[index].delete('/api/portal/delegations/'+result.json()['id']).status_code==200


def evidence_proposal():
    settings=Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as conn:
        c=conn.cursor();c.execute('''SELECT struttura_codice,principio_id,indicazione_codice,data_inizio,atto_id
            FROM autorizzazione WHERE struttura_codice IS NOT NULL AND atto_id IN(SELECT id FROM atto WHERE file_origine IS NOT NULL)
            FETCH FIRST 1 ROWS ONLY''');row=c.fetchone()
    return dict(title='Riscontro sintetico di collaudo',structure=row[0],principle_id=row[1],indication=row[2],
                starts=row[3].date().isoformat(),operation='add',source_act_id=row[4],rationale='Proposta sintetica: nessuna pubblicazione né modifica allo storico')


def mock_evidence_extraction(monkeypatch):
    from health.portal import evidence
    # Only OCR/visual parsing is mocked; locks, versions, history and privileges use real Oracle.
    monkeypatch.setattr(evidence,'original',lambda *a,**k:(b'synthetic public PDF','a'*64))
    monkeypatch.setattr(evidence,'extract',lambda *a,**k:{'text':'Citazione sintetica per test del riscontro umano.', 'truncated':False})
    return evidence


def evidence_body(field,version=1):
    return dict(version=version,field=field,source_sha256='a'*64,page=1,method='ocr',
                quotation='Citazione sintetica per test',explanation='Confronto sintetico di collaudo del valore proposto con la pagina',confirmed=True)


def test_review_evidence_rejects_missing_forged_or_other_author(accounts,monkeypatch):
    mock_evidence_extraction(monkeypatch)
    author=client(accounts,'reviewer');other=client(accounts,'admin');body=evidence_proposal()
    item=author.post('/api/portal/reviews',json=body).json()['id'];path='/api/portal/reviews/'+item
    response=author.patch(path,json={'version':1,'state':'submitted'});assert response.status_code==409,response.text
    data=evidence_body('structure')
    assert other.post(path+'/evidence',json=data).status_code==403
    assert author.post(path+'/evidence',json={**data,'confirmed':False}).status_code==422
    assert author.post(path+'/evidence',json={**data,'confirmed':1}).status_code==422
    assert author.post(path+'/evidence',json={**data,'source_sha256':'b'*64}).status_code==409
    assert author.post(path+'/evidence',json={**data,'quotation':'Non compare nel testo originale'}).status_code==422
    assert author.get(path).json()['version']==1


def test_review_evidence_complete_second_review_and_read_only_after_decision(accounts,monkeypatch):
    from health.portal.evidence import required_fields
    from health.portal.reviews import Proposal
    mock_evidence_extraction(monkeypatch)
    author=client(accounts,'reviewer');other=client(accounts,'admin');body=evidence_proposal()
    item=author.post('/api/portal/reviews',json=body).json()['id'];path='/api/portal/reviews/'+item;version=1
    for field in required_fields(Proposal.model_validate(body)):
        response=author.post(path+'/evidence',json=evidence_body(field,version));assert response.status_code==200,response.text
        version=response.json()['version']
    detail=author.get(path).json();assert detail['evidence']['complete'];assert len(detail['evidence_history'])==5
    assert author.post(path+'/evidence',json=evidence_body('structure',1)).status_code==409
    response=author.patch(path,json={'version':version,'state':'submitted'});assert response.status_code==200,response.text
    version+=1;decision=dict(version=version,state='approved',confirm_source_review=True,rationale='Secondo riscontro sintetico motivato su tutti i campi e le citazioni')
    assert author.patch(path,json=decision).status_code==403
    assert other.patch(path,json={**decision,'confirm_source_review':False}).status_code==422
    response=other.patch(path,json=decision);assert response.status_code==200,response.text
    detail=other.get(path).json();assert detail['state']=='approved' and detail['approved_by']==accounts['admin']['id']
    assert detail['attestation'][0]['reviewer_id']==accounts['admin']['id']
    assert detail['attestation'][0]['evidence_sha256']==detail['evidence']['evidence_sha256']
    assert len(detail['evidence_history'])==7 and response.json()['authorizations_changed'] is False
    assert author.post(path+'/evidence',json=evidence_body('structure',detail['version'])).status_code==403
    assert author.put(path+'/proposal',json={'version':detail['version'],'proposal':body}).status_code==403


def test_review_proposal_revision_retains_history_and_invalidates_confirmation(accounts,monkeypatch):
    mock_evidence_extraction(monkeypatch)
    author=client(accounts,'reviewer');other=client(accounts,'admin');body=evidence_proposal()
    item=author.post('/api/portal/reviews',json=body).json()['id'];path='/api/portal/reviews/'+item
    assert author.post(path+'/evidence',json=evidence_body('structure')).status_code==200
    revised={**body,'title':'Proposta sintetica corretta e versionata'}
    assert other.put(path+'/proposal',json={'version':2,'proposal':revised}).status_code==403
    assert author.put(path+'/proposal',json={'version':1,'proposal':revised}).status_code==409
    response=author.put(path+'/proposal',json={'version':2,'proposal':revised});assert response.status_code==200,response.text
    assert response.json()['evidence_invalidated']==1
    detail=author.get(path).json();assert detail['version']==3 and detail['evidence']['missing_fields']
    assert detail['evidence']['items']==[] and len(detail['evidence_history'])==2
    assert detail['evidence_history'][0]['field_name']=='_proposal'


def test_concurrent_field_confirmations_only_one_expected_version_wins(accounts,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import threading
    evidence=mock_evidence_extraction(monkeypatch);barrier=threading.Barrier(2)
    def extract(*a,**k):
        barrier.wait(timeout=10)
        return {'text':'Citazione sintetica per test del riscontro umano.','truncated':False}
    monkeypatch.setattr(evidence,'extract',extract)
    first=client(accounts,'reviewer');second=client(accounts,'reviewer');body=evidence_proposal()
    item=first.post('/api/portal/reviews',json=body).json()['id'];path='/api/portal/reviews/'+item
    with ThreadPoolExecutor(max_workers=2) as pool:
        a=pool.submit(first.post,path+'/evidence',json=evidence_body('structure'))
        b=pool.submit(second.post,path+'/evidence',json=evidence_body('operation'))
        responses=[a.result(),b.result()]
    assert sorted(r.status_code for r in responses)==[200,409],[r.text for r in responses]
    detail=first.get(path).json();assert detail['version']==2 and len(detail['evidence']['items'])==1 and len(detail['evidence_history'])==1


def test_review_unicode_provenance_survives_large_clob_revision(accounts,monkeypatch):
    from health.portal.evidence import required_fields
    from health.portal.reviews import Proposal
    mock_evidence_extraction(monkeypatch)
    author=client(accounts,'reviewer');body=evidence_proposal();item=author.post('/api/portal/reviews',json=body).json()['id'];path='/api/portal/reviews/'+item;version=1
    for field in required_fields(Proposal.model_validate(body)):
        payload={**evidence_body(field,version),'method':'visual','quotation':'字'*2000,'explanation':'Confronto visivo sintetico '+'字'*900}
        response=author.post(path+'/evidence',json=payload);assert response.status_code==200,response.text
        version=response.json()['version']
    response=author.put(path+'/proposal',json={'version':version,'proposal':{**body,'title':'Correzione dopo riscontri Unicode lunghi'}})
    assert response.status_code==200,response.text
    detail=author.get(path).json();snapshot=detail['evidence_history'][0]['snapshot']
    import json
    assert len(snapshot.encode())>32767
    assert len(json.loads(snapshot)['invalidated_evidence'])==5


def test_closure_requires_evidence_for_exact_internal_target(accounts,monkeypatch):
    from health.portal.evidence import required_fields
    from health.portal.reviews import Proposal
    mock_evidence_extraction(monkeypatch);author=client(accounts,'reviewer');body=evidence_proposal()
    settings=Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as conn:
        c=conn.cursor();c.execute('''SELECT id FROM autorizzazione WHERE struttura_codice=:s AND principio_id=:p
            AND indicazione_codice=:i AND atto_id=:a FETCH FIRST 1 ROWS ONLY''',dict(s=body['structure'],p=body['principle_id'],i=body['indication'],a=body['source_act_id']));target=c.fetchone()[0]
    body.update(operation='close',target_authorization_id=target)
    item=author.post('/api/portal/reviews',json=body).json()['id'];path='/api/portal/reviews/'+item;version=1
    for field in required_fields(Proposal.model_validate(body)):
        if field=='target_authorization_id':continue
        response=author.post(path+'/evidence',json=evidence_body(field,version));assert response.status_code==200,response.text
        version=response.json()['version']
    detail=author.get(path).json();assert detail['evidence']['missing_fields']==['target_authorization_id']
    assert author.patch(path,json={'version':version,'state':'submitted'}).status_code==409
    response=author.post(path+'/evidence',json=evidence_body('target_authorization_id',version));assert response.status_code==200,response.text
    assert author.get(path).json()['evidence']['complete']


def test_evidence_extraction_uses_same_source_quota(accounts,monkeypatch):
    from unittest.mock import Mock
    import time
    evidence=mock_evidence_extraction(monkeypatch);author=client(accounts,'reviewer');body=evidence_proposal()
    item=author.post('/api/portal/reviews',json=body).json()['id'];extract=Mock();monkeypatch.setattr(evidence,'extract',extract)
    from collections import deque
    limiter._events['source-read:'+accounts['reviewer']['id']]=deque([time.monotonic()]*30)
    response=author.post('/api/portal/reviews/'+item+'/evidence',json=evidence_body('structure'))
    assert response.status_code==429,response.text
    extract.assert_not_called()


def test_evidence_history_is_append_only_for_runtime():
    from health.portal.store import portal_db
    with portal_db.connection() as connection:
        with connection.cursor() as cursor:
            with pytest.raises(oracledb.DatabaseError) as error:
                cursor.execute('DELETE FROM hp_review_evidence_history WHERE 1=0')
            # Oracle26ai identifies the missing object privilege with ORA-41900.
            assert error.value.args[0].code in (1031,41900)
            if error.value.args[0].code==41900:assert 'missing DELETE privilege' in str(error.value)
            cursor.execute("SELECT privilege FROM user_tab_privs_recd WHERE owner='HEALTH' AND table_name='HP_REVIEW_EVIDENCE_HISTORY'")
            assert {row[0] for row in cursor}=={'SELECT','INSERT'}
            for statement in ('DELETE FROM hp_review WHERE 1=0','DELETE FROM hp_review_attestation WHERE 1=0','UPDATE hp_review_attestation SET rationale=rationale WHERE 1=0'):
                with pytest.raises(oracledb.DatabaseError) as denial:cursor.execute(statement)
                assert denial.value.args[0].code in (1031,41900)
        connection.rollback()
