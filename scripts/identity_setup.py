#!/usr/bin/env python3
"""Verifica invarianti prima di applicare ruoli coerenti e recupero account."""
import os,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import oracledb
from health.config import Settings, SQL_ROOT
from scripts.director_setup import install as install_director

COHERENT="""(role='patient' AND patient_code IS NOT NULL AND clinician_code IS NULL)
 OR(role='clinician' AND clinician_code IS NOT NULL AND patient_code IS NULL)
 OR(role IN('member','reviewer','admin') AND patient_code IS NULL AND clinician_code IS NULL)"""


def main():
    s=Settings.from_env(owner=True)
    with oracledb.connect(user=s.user,password=s.password,dsn=s.dsn) as conn:
        cur=conn.cursor();cur.execute("SELECT COUNT(*) FROM hp_migration WHERE version='004_identity'");applied=cur.fetchone()[0]
        if not applied:
            cur.execute("SELECT COUNT(*) FROM user_tables WHERE table_name='HP_RESET'");partial=cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM user_constraints WHERE constraint_name IN('HP_ACCOUNT_ROLE_LINKS','HP_INVITE_ROLE_LINKS')");partial+=cur.fetchone()[0]
            if partial:raise RuntimeError('Stato parziale: verificare prima di riprendere')
            for table in ('hp_account','hp_invite'):
                cur.execute('SELECT COUNT(*) FROM '+table+' WHERE NOT('+COHERENT+')')
                if cur.fetchone()[0]:raise RuntimeError('Associazioni incoerenti in '+table+': nessun dato modificato')
            for statement in re.split(r'^/\s*$',(SQL_ROOT / 'extra/04_identity.sql').read_text(),flags=re.M):
                if statement.strip():cur.execute(statement.strip())
            conn.commit()
        install_director(conn)
    with oracledb.connect(user='system',password=os.environ['ORACLE_SYSTEM_PASSWORD'],dsn=s.dsn) as conn:
        cur=conn.cursor();cur.execute('GRANT SELECT,INSERT,UPDATE,DELETE ON health.hp_reset TO health_portal')
        cur.execute('CREATE OR REPLACE SYNONYM health_portal.hp_reset FOR health.hp_reset')
    print('Coerenza ruoli e recupero monouso pronti; nessuna associazione clinica modificata.')

if __name__=='__main__':main()
