#!/usr/bin/env python3
"""Add field-level review provenance; partial DDL requires operator reconciliation."""
import os,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import oracledb
from health.config import Settings, SQL_ROOT


def main():
    settings=Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as connection:
        cursor=connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM hp_migration WHERE version='007_review_evidence'");applied=cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM user_tables WHERE table_name IN('HP_REVIEW_EVIDENCE','HP_REVIEW_ATTESTATION','HP_REVIEW_EVIDENCE_HISTORY')");tables=cursor.fetchone()[0]
        if applied and tables!=3:raise RuntimeError('Migrazione incoerente; verificare prima di proseguire')
        if not applied:
            if tables:raise RuntimeError('Migrazione parziale; nessun DDL eseguito')
            for statement in re.split(r'^/\s*$',(SQL_ROOT / 'extra/07_review_evidence.sql').read_text(),flags=re.M):
                if statement.strip():cursor.execute(statement.strip())
            connection.commit()
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as connection:
        cursor=connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM hp_migration WHERE version='008_review_target'");applied=cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM user_constraints WHERE table_name='HP_REVIEW_EVIDENCE' AND constraint_name='HP_REV_EV_FIELD_CK' AND status='ENABLED'");target_constraint=cursor.fetchone()[0]
        if applied and not target_constraint:raise RuntimeError('Vincolo riscontro chiusura mancante')
        if not applied:
            if target_constraint:raise RuntimeError('Migrazione target parziale; riconciliare prima di proseguire')
            for statement in re.split(r'^/\s*$',(SQL_ROOT / 'extra/08_review_target.sql').read_text(),flags=re.M):
                if statement.strip():cursor.execute(statement.strip())
            connection.commit()
    with oracledb.connect(user='system',password=os.environ['ORACLE_SYSTEM_PASSWORD'],dsn=settings.dsn) as connection:
        cursor=connection.cursor()
        for table in ('hp_review_evidence','hp_review_attestation','hp_review_evidence_history'):
            privileges='SELECT,INSERT' if table in ('hp_review_evidence_history','hp_review_attestation') else 'SELECT,INSERT,UPDATE,DELETE'
            cursor.execute(f'GRANT {privileges} ON health.{table} TO health_portal')
            cursor.execute(f'CREATE OR REPLACE SYNONYM health_portal.{table} FOR health.{table}')
        # Parent deletion would cascade into the supposedly append-only history.
        for table,forbidden in [('HP_REVIEW',('DELETE',)),('HP_REVIEW_ATTESTATION',('UPDATE','DELETE')),('HP_REVIEW_EVIDENCE_HISTORY',('UPDATE','DELETE'))]:
            cursor.execute("SELECT privilege FROM dba_tab_privs WHERE owner='HEALTH' AND grantee='HEALTH_PORTAL' AND table_name=:object_name",{'object_name':table})
            granted={row[0] for row in cursor}
            for privilege in forbidden:
                if privilege in granted:cursor.execute(f'REVOKE {privilege} ON health.{table} FROM health_portal')
    print('Provenienza campi disponibile; nessuna bozza storica retroconfermata.')


if __name__=='__main__':main()
