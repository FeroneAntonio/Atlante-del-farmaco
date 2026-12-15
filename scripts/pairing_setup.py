#!/usr/bin/env python3
"""Migrazione additiva: le deleghe storiche richiedono un nuovo collegamento."""
import os,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import oracledb
from health.config import Settings, SQL_ROOT


def main():
    settings=Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as connection:
        cursor=connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM hp_migration WHERE version='006_pairing'")
        applied=cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM user_tables WHERE table_name='HP_PAIRING'")
        table=cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM user_tab_columns WHERE table_name='HP_DELEGATION' AND column_name='PAIRING_HASH'")
        column=cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM user_constraints WHERE constraint_name IN('HP_DELEGATION_PAIR_FK','HP_DELEGATION_PAIR_UNIQUE','HP_PAIRING_ACCOUNT_TOKEN') AND status='ENABLED'")
        constraints=cursor.fetchone()[0]
        if applied and not(table and column and constraints==3):
            raise RuntimeError('Migrazione incoerente: verificare prima di proseguire')
        if not applied:
            if table or column or constraints:
                raise RuntimeError('Migrazione parziale: nessun DDL eseguito')
            for statement in re.split(r'^/\s*$',(SQL_ROOT / 'extra/06_pairing.sql').read_text(),flags=re.M):
                if statement.strip():cursor.execute(statement.strip())
            connection.commit()
    with oracledb.connect(user='system',password=os.environ['ORACLE_SYSTEM_PASSWORD'],dsn=settings.dsn) as connection:
        cursor=connection.cursor()
        cursor.execute('GRANT SELECT,INSERT,UPDATE,DELETE ON health.hp_pairing TO health_portal')
        cursor.execute('CREATE OR REPLACE SYNONYM health_portal.hp_pairing FOR health.hp_pairing')
    print('Collegamento destinatario pronto; storico conservato, nessuna email marcata come verificata.')


if __name__=='__main__':main()
