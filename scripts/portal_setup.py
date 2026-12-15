#!/usr/bin/env python3
"""Migrazione additiva e privilegi minimi. Non elimina dati esistenti."""
import os
import re
import secrets
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import oracledb
from cryptography.fernet import Fernet
from dotenv import load_dotenv
from health.config import ROOT, SQL_ROOT
from health.portal.security import password_hash
from health.portal.store import uid


def migrate_saved_searches(cursor):
    cursor.execute("""SELECT constraint_name, search_condition_vc
        FROM user_constraints WHERE table_name='HP_SAVED' AND constraint_type='C'""")
    constraints = dict(cursor.fetchall())
    if 'HP_SAVED_KIND' not in constraints:
        cursor.execute("""ALTER TABLE hp_saved ADD CONSTRAINT hp_saved_kind
            CHECK(kind IN('structure','question','alert','search'))""")
    for name, condition in constraints.items():
        if name != 'HP_SAVED_KIND' and re.search(r'\bkind\s+IN\s*\(', condition or '', re.I):
            if not re.fullmatch(r'[A-Z0-9_$#]+', name):
                raise RuntimeError('Nome del vincolo dei salvati non previsto')
            cursor.execute(f'ALTER TABLE hp_saved DROP CONSTRAINT {name}')


def main():
    load_dotenv(ROOT/'.env')
    path=ROOT/'.env'
    existing=path.read_text()
    additions={
        'ORACLE_PORTAL_USER':'health_portal',
        'ORACLE_PORTAL_PASSWORD':'Hp1'+secrets.token_hex(20),
        'HEALTH_ENCRYPTION_KEY':Fernet.generate_key().decode(),
        'HEALTH_CF_HMAC_KEY':secrets.token_hex(32),
        'HEALTH_PUBLIC_ORIGIN':'http://127.0.0.1:8046',
        'HEALTH_OLLAMA_URL':'http://127.0.0.1:11436',
        'HEALTH_OLLAMA_MODEL':'qwen3:4b',
    }
    with path.open('a') as stream:
        for key,value in additions.items():
            if not re.search(r'^'+key+'=',existing,re.M):
                stream.write(f'{key}={value}\n')
    os.chmod(path,0o600)
    load_dotenv(path,override=True)
    dsn=os.environ['ORACLE_DSN']
    with oracledb.connect(user=os.environ['ORACLE_USER'],password=os.environ['ORACLE_PASSWORD'],dsn=dsn) as owner:
        cursor=owner.cursor()
        cursor.execute("SELECT COUNT(*) FROM user_tables WHERE table_name='HP_MIGRATION'")
        if not cursor.fetchone()[0]:
            for statement in re.split(r'^/\s*$',(SQL_ROOT / 'extra/01_portal.sql').read_text(),flags=re.M):
                if statement.strip():
                    if not statement.strip():
                        continue
                    match = re.search(r'CREATE (?:TABLE|INDEX) (hp_[a-z_]+)', statement, re.I)
                    if match:
                        cursor.execute('SELECT COUNT(*) FROM user_objects WHERE object_name=:name', {'name':match[1].upper()})
                        if cursor.fetchone()[0]:
                            continue
                    cursor.execute(statement.strip())
            owner.commit()
        migrate_saved_searches(cursor)
        cursor.execute("SELECT table_name FROM user_tables WHERE table_name LIKE 'HP\\_%' ESCAPE '\\'")
        tables=[r[0] for r in cursor]
    with oracledb.connect(user='system',password=os.environ['ORACLE_SYSTEM_PASSWORD'],dsn=dsn) as admin:
        cursor=admin.cursor()
        cursor.execute("SELECT COUNT(*) FROM dba_users WHERE username='HEALTH_PORTAL'")
        if not cursor.fetchone()[0]:
            secret=os.environ['ORACLE_PORTAL_PASSWORD']
            if not re.fullmatch('[A-Za-z0-9_]+',secret):
                raise ValueError('Password non conforme')
            cursor.execute(f'CREATE USER health_portal IDENTIFIED BY "{secret}"')
            cursor.execute('GRANT CREATE SESSION TO health_portal')
        for table in tables:
            # Audit append-only e migrazioni in sola lettura per il runtime.
            privileges='SELECT, INSERT' if table in ('HP_AUDIT','HP_REVIEW_EVIDENCE_HISTORY','HP_REVIEW_ATTESTATION') else ('SELECT' if table in ('HP_MIGRATION','HP_PUBLICATION','HP_PUBLICATION_EVENT','HP_PUBLICATION_CLOCK','HP_WITHDRAWAL','HP_NOTIFICATION') else ('SELECT, INSERT, UPDATE' if table=='HP_REVIEW' else 'SELECT, INSERT, UPDATE, DELETE'))
            cursor.execute(f'GRANT {privileges} ON health.{table} TO health_portal')
        if 'HP_NOTIFICATION' in tables:cursor.execute('GRANT UPDATE(read_at) ON health.hp_notification TO health_portal')
        for table in ('paziente','diagnosi','piano','visita','struttura','principio_attivo','autorizzazione','indicazione','atto','determina_farmaco'):
            cursor.execute(f'GRANT SELECT ON health.{table} TO health_portal')
        for table in tables:
            cursor.execute(f'CREATE OR REPLACE SYNONYM health_portal.{table} FOR health.{table}')
        cursor.execute("SELECT COUNT(*) FROM dba_sys_privs WHERE grantee='HEALTH_PORTAL' AND privilege='CREATE SYNONYM'")
        if cursor.fetchone()[0]:cursor.execute('REVOKE CREATE SYNONYM FROM health_portal')
    print(f'Portale pronto: {len(tables)} tabelle; audit append-only; nessuna modifica al nucleo del corso.')

if __name__=='__main__':
    main()
