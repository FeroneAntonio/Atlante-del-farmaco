"""Confini strutturali Text-to-SQL e privilegi Oracle realmente separati."""
import os
import oracledb
import pytest
from fastapi import HTTPException
from health import analyst

@pytest.mark.parametrize('sql',[
 'DELETE FROM ha_spesa','SELECT * FROM paziente','SELECT * FROM health.ha_spesa',
 'SELECT * FROM ha_spesa@remote','SELECT * FROM ha_spesa; SELECT * FROM ha_centri',
 'SELECT UTL_HTTP.REQUEST(\'https://example.invalid\') FROM ha_spesa',
 'SELECT DBMS_PIPE.RECEIVE_MESSAGE(\'x\',10) FROM ha_spesa',
 'SELECT SYS_CONTEXT(\'USERENV\',\'SESSION_USER\') FROM ha_spesa',
 'SELECT * FROM ha_spesa FOR UPDATE','SELECT * FROM ha_spesa JOIN ha_centri ON 1=1',
 'SELECT * FROM (SELECT * FROM ha_spesa)','WITH x AS (SELECT * FROM ha_spesa) SELECT * FROM x',
 'SELECT * FROM all_users','SELECT * FROM ha_spesa WHERE EXISTS(SELECT 1 FROM ha_centri)',
 'SELECT /*+ PARALLEL(100) */ * FROM ha_spesa','SELECT * FROM ha_spesa SAMPLE(99)',
 'SELECT * FROM ha_spesa CONNECT BY LEVEL<100000',
 'SELECT codice_fiscale FROM ha_spesa','SELECT SUM(spesa_euro) OVER() FROM ha_spesa',
 'SELECT * FROM ha_spesa OFFSET 999999 ROWS','SELECT * FROM ha_spesa FETCH FIRST 100000 ROWS ONLY',
 'SELECT * FROM ha_spesa WHERE area=:user_bind',
])
def test_rejects_unsafe_sql(sql):
 with pytest.raises((ValueError,analyst.sqlglot.errors.ParseError)):analyst.validate_sql(sql)


def test_binds_untrusted_literals_and_caps_rows():
 sql,binds,view=analyst.validate_sql("SELECT area,SUM(spesa_euro) totale FROM ha_spesa WHERE LOWER(principio) = 'x'' OR 1=1' AND mese>='2026-01' GROUP BY area ORDER BY totale DESC")
 assert "x'' OR 1=1" not in sql
 assert set(binds.values())=={"x' OR 1=1",'2026-01'}
 assert 'FETCH FIRST 101 ROWS ONLY' in sql and view=='ha_spesa'


def test_preview_ticket_is_bound_to_account_and_expiry(monkeypatch):
 monkeypatch.setenv('HEALTH_ANALYST_SIGNING_KEY','test-key')
 token=analyst.seal('a','SELECT COUNT(*) FROM ha_centri')
 assert analyst.unseal(token,'a')=='SELECT COUNT(*) FROM ha_centri'
 for ticket,account in [(token,'b'),(token+'x','a')]:
  with pytest.raises(HTTPException):analyst.unseal(ticket,account)
 monkeypatch.setattr(analyst.time,'time',lambda:10**12)
 with pytest.raises(HTTPException):analyst.unseal(token,'a')


@pytest.mark.oracle
@pytest.mark.skipif(os.getenv('HEALTH_TEST_ORACLE')!='1',reason='Oracle richiesto')
def test_real_oracle_reader_has_no_clinical_or_ddl_rights():
 with analyst.database.connection() as conn,conn.cursor() as cur:
  for view in analyst.SCHEMA:
   sql, binds, _ = analyst.scoped_sql(f'SELECT COUNT(*) FROM {view}', None)
   cur.execute(sql, binds)
   assert cur.fetchone()[0] > 0
  for sql in ['SELECT * FROM health.paziente FETCH FIRST 1 ROWS ONLY','SELECT * FROM health.hp_account FETCH FIRST 1 ROWS ONLY','DELETE FROM health.ha_spesa WHERE 1=0','CREATE TABLE health_analyst.qa_forbidden(id NUMBER)']:
   with pytest.raises(oracledb.DatabaseError):cur.execute(sql)
  sql,binds,_=analyst.validate_sql("SELECT area,SUM(spesa_euro) totale FROM ha_spesa WHERE mese>='2026-01' GROUP BY area ORDER BY totale DESC")
  cur.execute('SET TRANSACTION READ ONLY');cur.execute(sql,binds);rows=cur.fetchmany(101);assert rows and len(rows)<=101
  conn.rollback()

@pytest.mark.parametrize('sql',[
 "SELECT SUM(spesa_euro) totale FROM ha_spesa WHERE mese LIKE '2026-%'",
 "SELECT area,SUM(spesa_euro) totale FROM ha_spesa WHERE mese='2 2026-03' GROUP BY area",
 "SELECT area,SUM(spesa_euro) totale FROM ha_spesa WHERE mese='2026-13' GROUP BY area",
])
def test_rejects_known_semantic_failures(sql):
 with pytest.raises(ValueError):analyst.validate_semantics('Spesa per area nel 2026',sql)


def test_accepts_requested_grouping_and_month_prefix():
 analyst.validate_semantics('Spesa per area nel 2026',"SELECT area,SUM(spesa_euro) totale FROM ha_spesa WHERE mese LIKE '2026-%' GROUP BY area")

def test_manual_query_skips_model_and_keeps_signed_confirmation(monkeypatch):
 monkeypatch.setenv('HEALTH_ANALYST_SIGNING_KEY','test-key')
 monkeypatch.setattr(analyst, 'http_json', lambda *args, **kwargs: pytest.fail('Nessuna chiamata al modello'))
 account = {'id': 'manual-sql-test', 'role': 'admin'}
 candidate = "SELECT totale_atti FROM v_atti_regionali_giorno WHERE giorno = '2024-09-12'"
 result = analyst.generate(analyst.Generate(text=candidate), account)
 assert result['provider'] == 'sql_diretto'
 assert 'health.v_atti_regionali_giorno' in result['sql']
 assert result['parameters'] == {'v0': '2024-09-12'}
 assert analyst.unseal(result['ticket'], account['id']) == candidate
 with pytest.raises(HTTPException) as error:
  analyst.generate(analyst.Generate(text='SELECT * FROM paziente'), account)
 assert error.value.status_code == 422
