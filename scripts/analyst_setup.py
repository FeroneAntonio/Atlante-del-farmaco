#!/usr/bin/env python3
"""Crea viste e account SQL analista con soli CREATE SESSION e SELECT sulle tre viste."""
import os,re,secrets,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from health.config import ROOT, Settings, SQL_ROOT
from dotenv import load_dotenv
import oracledb

def main():
 env=ROOT/'.env';text=env.read_text()
 if not re.search(r'^ORACLE_ANALYST_PASSWORD=',text,re.M):
  with env.open('a') as stream:stream.write('ORACLE_ANALYST_USER=health_analyst\nORACLE_ANALYST_PASSWORD=Ha1'+secrets.token_hex(24)+'\n')
  env.chmod(0o600)
 load_dotenv(env,override=True);s=Settings.from_env(owner=True)
 with oracledb.connect(user=s.user,password=s.password,dsn=s.dsn) as conn:
  cur=conn.cursor()
  for statement in re.split(r'^/\s*$',(SQL_ROOT / 'extra/05_analyst.sql').read_text(),flags=re.M):
   if statement.strip():cur.execute(statement.strip())
  cur.execute("SELECT object_name FROM user_objects WHERE object_name LIKE 'HA!_%' ESCAPE '!' AND status='INVALID'")
  if cur.fetchall():raise RuntimeError('Vista analista non compilata')
 with oracledb.connect(user='system',password=os.environ['ORACLE_SYSTEM_PASSWORD'],dsn=s.dsn) as conn:
  cur=conn.cursor();cur.execute("SELECT COUNT(*) FROM dba_users WHERE username='HEALTH_ANALYST'")
  if not cur.fetchone()[0]:
   password=os.environ['ORACLE_ANALYST_PASSWORD']
   if not re.fullmatch('[A-Za-z0-9]+',password):raise ValueError('Password bootstrap non conforme')
   cur.execute(f'CREATE USER health_analyst IDENTIFIED BY "{password}"')
  cur.execute('GRANT CREATE SESSION TO health_analyst')
  for name in ['ha_spesa','ha_conformita','ha_centri']:
   cur.execute(f'GRANT SELECT ON health.{name} TO health_analyst')
   cur.execute(f'CREATE OR REPLACE SYNONYM health_analyst.{name} FOR health.{name}')
  cur.execute('GRANT SELECT ON health.v_atti_regionali_giorno TO health_analyst')
 print('Account analista e viste aggregate pronti; nessun accesso a tabelle cliniche.')

if __name__=='__main__':main()
