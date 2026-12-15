#!/usr/bin/env python3
"""Migrazione MFA verificata prima del DDL; nessuna ripetizione cieca di uno stato parziale."""
import os
import re
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import oracledb
from health.config import Settings, SQL_ROOT


def main():
    settings=Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as conn:
        cur=conn.cursor()
        cur.execute("SELECT COUNT(*) FROM hp_migration WHERE version='003_security'")
        applied=cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM user_tables WHERE table_name='HP_MFA'")
        table=cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM user_tab_columns WHERE table_name='HP_SESSION' AND column_name='FACTOR_LEVEL'")
        column=cur.fetchone()[0]
        if applied and not(table and column):
            raise RuntimeError('Stato migrazione incoerente: verificare prima di proseguire')
        if not applied:
            if table or column:
                raise RuntimeError('Stato parziale rilevato: nessun DDL eseguito')
            for statement in re.split(r'^/\s*$',(SQL_ROOT / 'extra/03_security.sql').read_text(),flags=re.M):
                if statement.strip():cur.execute(statement.strip())
            conn.commit()
    with oracledb.connect(user='system',password=os.environ['ORACLE_SYSTEM_PASSWORD'],dsn=settings.dsn) as conn:
        cur=conn.cursor()
        cur.execute('GRANT SELECT, INSERT, UPDATE, DELETE ON health.hp_mfa TO health_portal')
        cur.execute('CREATE OR REPLACE SYNONYM health_portal.hp_mfa FOR health.hp_mfa')
    print('Migrazione MFA pronta; sessioni esistenti conservate con livello base.')

if __name__=='__main__':main()
