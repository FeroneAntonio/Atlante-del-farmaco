#!/usr/bin/env python3
"""Add a regulatory overlay and definer-rights publication API; never edit course rows."""
import os,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import oracledb
from health.config import Settings, SQL_ROOT


def statements(path):
    return [s.strip() for s in re.split(r'^/\s*$',path.read_text(),flags=re.M) if s.strip()]


def main():
    settings=Settings.from_env(owner=True)
    names=('HP_PUBLICATION_CLOCK','HP_PUBLICATION','HP_WITHDRAWAL','HP_PUBLICATION_EVENT','HP_NOTIFICATION')
    with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as conn:
        c=conn.cursor();c.execute('SELECT NVL(MAX(id),0) FROM autorizzazione')
        if c.fetchone()[0]>=1_000_000_000:raise RuntimeError('Riserva ID prodotto non disponibile')
        c.execute("SELECT COUNT(*) FROM hp_migration WHERE version='009_publication'");applied=c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM user_tables WHERE table_name IN('HP_PUBLICATION_CLOCK','HP_PUBLICATION','HP_WITHDRAWAL','HP_PUBLICATION_EVENT','HP_NOTIFICATION')");tables=c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM user_tab_columns WHERE table_name='HP_REVIEW_ATTESTATION' AND column_name='PROPOSAL_SNAPSHOT'");column=c.fetchone()[0]
        if applied and (tables!=5 or column!=1):raise RuntimeError('Schema pubblicazione incoerente')
        if not applied:
            if tables or column:raise RuntimeError('DDL pubblicazione parziale: riconciliare prima di proseguire')
            for sql in statements(SQL_ROOT / 'extra/09_publication.sql'):c.execute(sql)
            conn.commit()
        effective = next(sql for sql in statements(SQL_ROOT / 'extra/09_publication.sql')
                         if sql.startswith('CREATE OR REPLACE VIEW hp_effective_authorization AS'))
        c.execute(effective)
        for sql in statements(SQL_ROOT / 'extra/10_publication_package.sql'):c.execute(sql)
        c.execute("SELECT line,position,text FROM user_errors WHERE name='HP_PUBLICATION_API' ORDER BY sequence")
        errors=c.fetchall()
        if errors:raise RuntimeError('Package non compilato: '+repr(errors))
        # Product copies of the course views: original names and underlying course tables stay intact.
        for sql in statements(SQL_ROOT / '05_query.sql'):
            match=re.match(r'CREATE OR REPLACE VIEW (v_piani|v_erogazioni|v_fatti_spesa) AS',sql)
            if not match:continue
            sql=re.sub(r'\bautorizzazione\b','hp_effective_authorization',sql)
            for name in ('v_piani','v_erogazioni','v_fatti_spesa'):sql=re.sub(r'\b'+name+r'\b','hp_'+name,sql)
            c.execute(sql)
        c.execute('''CREATE OR REPLACE VIEW ha_conformita AS SELECT TO_CHAR(data_emissione,'YYYY-MM') mese,area,principio,asl,struttura,
            COUNT(*) piani,SUM(1-aut_emissione) non_conformi FROM hp_v_piani GROUP BY TO_CHAR(data_emissione,'YYYY-MM'),area,principio,asl,struttura''')
        c.execute("SELECT object_name FROM user_objects WHERE object_name IN('HP_EFFECTIVE_AUTHORIZATION','HP_PUBLICATION_PUBLIC','HP_V_PIANI','HP_V_EROGAZIONI','HP_V_FATTI_SPESA','HA_CONFORMITA','HP_PUBLICATION_API') AND status='INVALID'")
        if c.fetchall():raise RuntimeError('Oggetti prodotto non validi')
    with oracledb.connect(user='system',password=os.environ['ORACLE_SYSTEM_PASSWORD'],dsn=settings.dsn) as conn:
        c=conn.cursor()
        for name in (*names,'HP_ACTIVE_PUBLICATION','HP_EFFECTIVE_AUTHORIZATION','HP_PUBLICATION_PUBLIC'):
            c.execute(f'GRANT SELECT ON health.{name} TO health_portal')
            c.execute(f'CREATE OR REPLACE SYNONYM health_portal.{name} FOR health.{name}')
        c.execute('GRANT EXECUTE ON health.hp_publication_api TO health_portal')
        c.execute('CREATE OR REPLACE SYNONYM health_portal.hp_publication_api FOR health.hp_publication_api')
        for name in names:
            c.execute("SELECT privilege FROM dba_tab_privs WHERE owner='HEALTH' AND grantee='HEALTH_PORTAL' AND table_name=:object_name",{'object_name':name})
            for (privilege,) in c.fetchall():
                if privilege not in ('SELECT',):c.execute(f'REVOKE {privilege} ON health.{name} FROM health_portal')
        c.execute('GRANT UPDATE(read_at) ON health.hp_notification TO health_portal')
        # Column-level UPDATE(read_at) is distinct from a table-level UPDATE grant.
        for name in ('hp_v_piani','hp_v_erogazioni','hp_v_fatti_spesa','hp_effective_authorization','hp_publication_public','hp_publication_clock'):
            c.execute(f'GRANT SELECT ON health.{name} TO health_read')
            c.execute(f'CREATE OR REPLACE SYNONYM health_read.{name} FOR health.{name}')
    print('Registro regolatorio, viste prodotto e package pronti; tabelle e viste originali del corso conservate.')


if __name__=='__main__':main()
