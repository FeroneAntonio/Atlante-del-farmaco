"""Real Oracle procedures in disposable schemas: never publish QA events to production."""
import json,os,re,secrets
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import oracledb
import pytest
from fastapi import HTTPException
from health.config import ROOT,Settings
from health.db import Database
from health.portal import publications,evidence
from health.portal.reviews import Proposal
from health.portal.evidence import canonical,proposal_hash,evidence_summary
from health.portal.security import limiter

class RedactedSandbox(dict):
    def __repr__(self):return '<temporary Oracle QA schema; credentials redacted>'


pytestmark=[pytest.mark.oracle,pytest.mark.skipif(os.getenv('HEALTH_TEST_ORACLE')!='1',reason='Oracle richiesto')]


def drop_schemas(system, names):
    errors=[]
    try:
        for name in reversed(names):
            if not re.fullmatch(r'HP[QR]_[0-9A-F]{10}',name):
                errors.append('invalid QA schema name');continue
            try:
                with system.cursor() as cursor:cursor.execute(f'DROP USER {name} CASCADE')
            except Exception as error:errors.append(name+': '+type(error).__name__)
    finally:
        try:system.close()
        except Exception as error:errors.append('system close: '+type(error).__name__)
    if errors:raise RuntimeError('QA cleanup incomplete: '+', '.join(errors))


def cleanup_world(database, owner):
    errors=[]
    try:
        if not re.fullmatch(r'HPR_[0-9A-F]{10}',database.settings.user) or not re.fullmatch(r'HPQ_[0-9A-F]{10}',owner.username):
            raise RuntimeError('Refusing cleanup outside disposable QA schemas')
        try:database.close()
        except Exception as error:
            errors.append('runtime close: '+type(error).__name__)
            # This pool belongs only to the disposable QA runtime, never the production pools.
            try:
                if database._pool:database._pool.close(force=True)
            except Exception as forced:errors.append('runtime force close: '+type(forced).__name__)
        try:
            with owner.cursor() as cursor:
                for table in ('hp_notification','hp_publication_event','hp_withdrawal','hp_publication','hp_review_evidence','hp_review_attestation','hp_review','hp_saved','hp_audit'):
                    cursor.execute('DELETE FROM '+table)
            owner.commit()
        except Exception as error:
            errors.append('owner cleanup: '+type(error).__name__)
            try:owner.rollback()
            except Exception as rollback:errors.append('owner rollback: '+type(rollback).__name__)
    finally:
        try:owner.close()
        except Exception as error:errors.append('owner close: '+type(error).__name__)
    if errors:raise RuntimeError('QA teardown incomplete: '+', '.join(errors))


@pytest.fixture(scope='module')
def sandbox():
    settings=Settings.from_env(owner=True);suffix=secrets.token_hex(5).upper()
    owner='HPQ_'+suffix;runtime='HPR_'+suffix;owner_password='Qx1'+secrets.token_hex(20);runtime_password='Qx2'+secrets.token_hex(20)
    system=oracledb.connect(user='system',password=os.environ['ORACLE_SYSTEM_PASSWORD'],dsn=settings.dsn)
    system.call_timeout=5000
    made=[]
    try:
        c=system.cursor()
        for name,password in ((owner,owner_password),(runtime,runtime_password)):
            c.execute(f'CREATE USER {name} IDENTIFIED BY "{password}" DEFAULT TABLESPACE users QUOTA 100M ON users');made.append(name)
            c.execute(f'GRANT CREATE SESSION TO {name}')
        c.execute(f'GRANT CREATE TABLE,CREATE VIEW,CREATE SEQUENCE,CREATE PROCEDURE TO {owner}')
        tables=('HP_ACCOUNT','HP_MFA','HP_REVIEW','HP_REVIEW_EVIDENCE','HP_REVIEW_ATTESTATION','HP_SAVED','HP_AUDIT',
                'STRUTTURA','PRINCIPIO_ATTIVO','INDICAZIONE','ATTO','AUTORIZZAZIONE','HP_MIGRATION')
        for table in tables:
            c.execute("SELECT column_name FROM dba_tab_columns WHERE owner='HEALTH' AND table_name=:object_name ORDER BY column_id",{'object_name':table})
            columns=[row[0] for row in c if not (table=='HP_REVIEW_ATTESTATION' and row[0]=='PROPOSAL_SNAPSHOT')]
            assert columns and all(re.fullmatch('[A-Z0-9_]+',name) for name in columns)
            # Empty structure only: no accounts, secrets, patients or production rows are copied.
            c.execute(f'CREATE TABLE {owner}.{table} AS SELECT '+','.join(columns)+f' FROM health.{table} WHERE 1=0')
            c.execute("SELECT column_name,data_default FROM dba_tab_columns WHERE owner='HEALTH' AND table_name=:object_name AND default_length>0",{'object_name':table})
            defaults=c.fetchall()
            for column,expression in defaults:
                if column not in columns or not expression or 'NEXTVAL' in expression.upper():continue
                assert re.fullmatch('[A-Z0-9_]+',column)
                c.execute(f'ALTER TABLE {owner}.{table} MODIFY {column} DEFAULT '+expression.strip())
        for table,key in [('HP_ACCOUNT','ID'),('HP_MFA','ACCOUNT_ID'),('HP_REVIEW','ID'),('HP_REVIEW_ATTESTATION','REVIEW_ID'),
                          ('STRUTTURA','CODICE'),('PRINCIPIO_ATTIVO','ID'),('INDICAZIONE','CODICE'),('ATTO','ID')]:
            c.execute(f'ALTER TABLE {owner}.{table} ADD PRIMARY KEY({key})')
        with oracledb.connect(user=owner,password=owner_password,dsn=settings.dsn) as conn:
            q=conn.cursor()
            for file in ('09_publication.sql','10_publication_package.sql'):
                for sql in re.split(r'^/\s*$',(ROOT/'sql/extra'/file).read_text(),flags=re.M):
                    if sql.strip():q.execute(sql.strip())
            q.execute("SELECT line,text FROM user_errors WHERE name='HP_PUBLICATION_API'");assert not q.fetchall()
            for i,role in enumerate(('reviewer','reviewer','member','member')):
                q.execute("INSERT INTO hp_account(id,email,display_name,password_hash,role,disabled) VALUES(:id,:email,'Synthetic QA','not-a-login-hash',:role,0)",{'id':f'actor{i}','email':f'actor{i}@example.invalid','role':role})
                if role=='reviewer':q.execute("INSERT INTO hp_mfa(account_id,secret_cipher,enabled,recovery_hashes) VALUES(:id,'synthetic-not-a-secret',1,'[]')",{'id':f'actor{i}'})
            q.execute("INSERT INTO struttura(codice,denominazione) VALUES('SQA','Synthetic QA structure')")
            q.execute("INSERT INTO principio_attivo(id,nome) VALUES(1,'Synthetic QA principle')")
            q.execute("INSERT INTO indicazione(codice,principio_id,descrizione,area) VALUES('IQA',1,'Synthetic QA indication','QA')")
            q.execute("INSERT INTO atto(id,protocollo,tipo,file_origine) VALUES(1,'QA-PROTOCOL','Synthetic','synthetic-source.pdf')")
            q.execute("INSERT INTO autorizzazione(id,atto_id,struttura_codice,denominazione_fonte,indicazione_codice,data_inizio,data_fine) VALUES(1,1,'SQA','QA','IQA',DATE'2020-01-01',DATE'2020-12-31')")
            conn.commit()
        for table in (*tables,'HP_PUBLICATION','HP_PUBLICATION_EVENT','HP_PUBLICATION_CLOCK','HP_NOTIFICATION','HP_WITHDRAWAL','HP_ACTIVE_PUBLICATION','HP_EFFECTIVE_AUTHORIZATION','HP_PUBLICATION_PUBLIC'):
            c.execute(f'GRANT SELECT ON {owner}.{table} TO {runtime}')
            c.execute(f'CREATE SYNONYM {runtime}.{table} FOR {owner}.{table}')
        c.execute(f'GRANT UPDATE(read_at) ON {owner}.hp_notification TO {runtime}')
        c.execute(f'GRANT EXECUTE ON {owner}.hp_publication_api TO {runtime}')
        c.execute(f'CREATE SYNONYM {runtime}.hp_publication_api FOR {owner}.hp_publication_api')
        yield RedactedSandbox(owner=owner,owner_password=owner_password,runtime=runtime,runtime_password=runtime_password,dsn=settings.dsn)
    finally:
        drop_schemas(system,made)


@pytest.fixture
def world(sandbox,monkeypatch):
    s=sandbox;limiter._events.clear()
    owner=oracledb.connect(user=s['owner'],password=s['owner_password'],dsn=s['dsn'])
    database=None
    try:
        owner.call_timeout=5000
        database=Database(Settings(s['dsn'],s['runtime'],s['runtime_password'],4))
        @contextmanager
        def transaction():
            with database.connection() as conn,conn.cursor() as cursor:
                try:yield cursor;conn.commit()
                except BaseException:conn.rollback();raise
        monkeypatch.setattr(publications,'transaction',transaction);monkeypatch.setattr(publications,'portal_db',database);monkeypatch.setattr(publications,'public_db',database)
        monkeypatch.setattr(evidence,'original',lambda *a,**k:(b'synthetic public source','a'*64))
        actors=[{'id':f'actor{i}','role':'reviewer' if i<2 else 'member','factor_level':2} for i in range(4)]
        def draft(operation='add',starts='2021-01-01',ends=None,target=None):
            identifier=secrets.token_hex(16);p=Proposal(title='Synthetic QA publication',structure='SQA',principle_id=1,indication='IQA',starts=starts,ends=ends,operation=operation,source_act_id=1,target_authorization_id=target,rationale='Synthetic test only, isolated Oracle schema')
            q=owner.cursor();q.execute("INSERT INTO hp_review(id,author_id,title,proposal,state,version,approved_by) VALUES(:id,'actor0',:title,:proposal,'approved',8,'actor1')",{'id':identifier,'title':p.title,'proposal':p.model_dump_json()})
            values=p.model_dump(mode='json')
            for field in evidence.required_fields(p):
                q.execute('''INSERT INTO hp_review_evidence(review_id,field_name,proposal_sha256,value_json,source_act_id,source_sha256,page_number,method,quotation,explanation,verified_by,extraction_truncated)
                    VALUES(:id,:field,:hash,:value,1,:source,1,'visual','Synthetic quote','Synthetic explicit source mapping','actor0',0)''',dict(id=identifier,field=field,hash=proposal_hash(p),value=canonical({'value':values[field]}),source='a'*64))
            item={'id':identifier,'proposal':p.model_dump_json(),'author_id':'actor0'};digest=evidence_summary(q,item)['evidence_sha256']
            q.execute("INSERT INTO hp_review_attestation(review_id,proposal_sha256,evidence_sha256,source_sha256,reviewer_id,decision,rationale,reviewed_version,proposal_snapshot) VALUES(:id,:proposal,:evidence,:source,'actor1','approved','Synthetic QA second review',7,:snapshot)",dict(id=identifier,proposal=proposal_hash(p),evidence=digest,source='a'*64,snapshot=canonical(p.model_dump(mode='json'))))
            owner.commit();return identifier
        def follow(actor='actor2',structure='SQA',principle=1):
            q=owner.cursor();q.execute("INSERT INTO hp_saved(id,account_id,kind,label,payload) VALUES(:id,:actor,'alert','QA filter',:payload)",{'id':secrets.token_hex(16),'actor':actor,'payload':canonical({'filter_version':1,'structure':structure,'principle_id':principle})});owner.commit()
        yield dict(db=database,owner=owner,actors=actors,draft=draft,follow=follow)
    finally:
        if database is None:owner.close()
        else:cleanup_world(database,owner)


def publish(world,review):
    return publications.publish(review,publications.Publish(version=8,confirmed=True),world['actors'][1])['publication']


def test_publish_overlay_notifications_idempotence_and_no_course_change(world):
    world['follow']();world['follow']();review=world['draft']();item=publish(world,review)
    again=publish(world,review);assert again['id']==item['id']
    rows=world['db'].query('SELECT * FROM hp_effective_authorization WHERE id=:id',{'id':item['authorization_id']});assert len(rows)==1
    assert world['db'].query('SELECT COUNT(*) n FROM autorizzazione')[0]['n']==1
    notes=publications.notifications(world['actors'][2],0);assert len(notes['items'])==1 and notes['unread']==1
    assert publications.notifications(world['actors'][3],0)['items']==[]
    with pytest.raises(HTTPException) as denial:publications.mark_read(notes['items'][0]['id'],world['actors'][3])
    assert denial.value.status_code==404
    publications.mark_read(notes['items'][0]['id'],world['actors'][2]);assert publications.notifications(world['actors'][2],0)['unread']==0


def test_reject_forged_snapshot_missing_field_wrong_actor_and_overlap(world):
    review=world['draft']()
    with pytest.raises(HTTPException) as denial:publications.publish(review,publications.Publish(version=8,confirmed=True),world['actors'][0])
    assert denial.value.status_code==403
    q=world['owner'].cursor();q.execute("UPDATE hp_review SET proposal=JSON_MERGEPATCH(proposal,'{\"starts\":\"2022-01-01\"}' RETURNING CLOB) WHERE id=:id",{'id':review});world['owner'].commit()
    with pytest.raises(HTTPException) as denial:publish(world,review)
    assert denial.value.status_code==409
    assert world['db'].query('SELECT COUNT(*) n FROM hp_publication')[0]['n']==0
    first=world['draft']();publish(world,first);second=world['draft']()
    with pytest.raises(HTTPException) as denial:publish(world,second)
    assert denial.value.status_code==409
    assert world['db'].query('SELECT COUNT(*) n FROM hp_publication')[0]['n']==1


def test_second_review_withdrawal_restores_overlay_and_delivers_version(world):
    world['follow']();item=publish(world,world['draft']())
    request=publications.request_withdrawal(item['id'],publications.Rationale(rationale='Synthetic motivated withdrawal request'),world['actors'][0])
    with pytest.raises(HTTPException) as denial:publications.decide_withdrawal(request['id'],publications.WithdrawalDecision(version=1,approve=True,rationale='Synthetic second reviewer confirms withdrawal'),world['actors'][0])
    assert denial.value.status_code==403
    publications.decide_withdrawal(request['id'],publications.WithdrawalDecision(version=1,approve=True,rationale='Synthetic second reviewer confirms withdrawal'),world['actors'][1])
    assert not world['db'].query('SELECT id FROM hp_effective_authorization WHERE id=:id',{'id':item['authorization_id']})
    assert len(publications.notifications(world['actors'][2],0)['items'])==2
    assert publications.publication_detail(item['id'])['withdrawn_revision'] is not None


def test_parallel_overlapping_publications_only_one_commits(world):
    reviews=[world['draft'](),world['draft']()]
    def attempt(identifier):
        try:return publish(world,identifier)['id']
        except HTTPException as error:return error.status_code
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(attempt,reviews))
    assert sum(isinstance(result,str) for result in results)==1 and results.count(409)==1
    assert world['db'].query('SELECT COUNT(*) n FROM hp_publication')[0]['n']==1


def test_runtime_cannot_mutate_publication_events_clock_or_other_notification_columns(world):
    with world['db'].connection() as conn:
        for sql in ('DELETE FROM hp_publication WHERE 1=0','UPDATE hp_publication_clock SET revision=0 WHERE 1=0','DELETE FROM hp_publication_event WHERE 1=0','UPDATE hp_notification SET title=title WHERE 1=0'):
            with pytest.raises(oracledb.Error) as denial:conn.cursor().execute(sql)
            assert denial.value.args[0].code in (1031,41900)
        conn.rollback()


def test_notification_failure_rolls_back_publication_revision_and_event(world):
    world['follow']();review=world['draft']();before=world['db'].query('SELECT revision FROM hp_publication_clock')[0]['revision']
    q=world['owner'].cursor();q.execute('ALTER TABLE hp_notification ADD CONSTRAINT qa_fail_notification CHECK(1=0)')
    try:
        with pytest.raises(HTTPException) as failure:publish(world,review)
        assert failure.value.status_code==503
        for table in ('hp_publication','hp_publication_event','hp_notification'):
            assert world['db'].query('SELECT COUNT(*) n FROM '+table)[0]['n']==0
        assert world['db'].query('SELECT revision FROM hp_publication_clock')[0]['revision']==before
    finally:q.execute('ALTER TABLE hp_notification DROP CONSTRAINT qa_fail_notification')
    publish(world,review)
    assert world['db'].query('SELECT revision FROM hp_publication_clock')[0]['revision']==before+1


def test_close_then_withdraw_restores_original_end_without_mutation(world):
    review=world['draft'](operation='close',starts='2020-06-01',target=1);item=publish(world,review)
    row=world['db'].query('SELECT data_fine FROM hp_effective_authorization WHERE id=1')[0]
    assert row['data_fine'].date()==date(2020,5,31)
    request=publications.request_withdrawal(item['id'],publications.Rationale(rationale='Synthetic rollback of the closing interval'),world['actors'][0])
    publications.decide_withdrawal(request['id'],publications.WithdrawalDecision(version=1,approve=True,rationale='Synthetic second approval restores original end'),world['actors'][1])
    assert world['db'].query('SELECT data_fine FROM hp_effective_authorization WHERE id=1')[0]['data_fine'].date()==date(2020,12,31)
    assert world['db'].query('SELECT data_fine FROM autorizzazione WHERE id=1')[0]['data_fine'].date()==date(2020,12,31)


def test_reject_withdrawal_even_if_request_author_has_lost_mfa(world):
    item=publish(world,world['draft']());request=publications.request_withdrawal(item['id'],publications.Rationale(rationale='Synthetic withdrawal request to be rejected'),world['actors'][0])
    q=world['owner'].cursor();q.execute("UPDATE hp_mfa SET enabled=0 WHERE account_id='actor0'");world['owner'].commit()
    try:
        publications.decide_withdrawal(request['id'],publications.WithdrawalDecision(version=1,approve=False,rationale='Synthetic rejection by the second reviewer'),world['actors'][1])
        assert publications.publication_detail(item['id'])['withdrawn_revision'] is None
    finally:q.execute("UPDATE hp_mfa SET enabled=1 WHERE account_id='actor0'");world['owner'].commit()
