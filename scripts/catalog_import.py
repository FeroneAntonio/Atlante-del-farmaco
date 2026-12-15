#!/usr/bin/env python3
"""Import additivo del censimento ufficiale Campania, con hash e provenienza per riga."""
import argparse
import json
import os
import re
import sys
from datetime import date
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import oracledb
from health.config import Settings, SQL_ROOT


def main():
    parser=argparse.ArgumentParser();parser.add_argument('normalized_json',type=Path);args=parser.parse_args()
    data=json.loads(args.normalized_json.read_text());source=data['source'];sites=data['sites']
    if len(sites)!=source['region_rows'] or len({s['site_key'] for s in sites})!=len(sites):
        raise ValueError('Conteggi o chiavi non riconciliati')
    owner=Settings.from_env(owner=True)
    with oracledb.connect(user=owner.user,password=owner.password,dsn=owner.dsn) as conn:
        cur=conn.cursor();cur.execute("SELECT table_name FROM user_tables WHERE table_name IN('HC_SOURCE','HC_SITE')")
        existing={r[0] for r in cur}
        if existing and existing!={'HC_SOURCE','HC_SITE'}:
            raise RuntimeError('Schema catalogo parziale: verificare prima di procedere')
        if not existing:
            for statement in re.split(r'^/\s*$',(SQL_ROOT / 'extra/02_catalog.sql').read_text(),flags=re.M):
                if statement.strip():cur.execute(statement.strip())
        cur.execute('SELECT COUNT(*) FROM hc_source WHERE sha256=:sha',{'sha':source['sha256']})
        if not cur.fetchone()[0]:
            values={**source,'reference_date':date.fromisoformat(source['reference_date'])}
            cur.execute('''INSERT INTO hc_source(sha256,title,url,reference_date,region_rows,distinct_structures,license_note)
                VALUES(:sha256,:title,:url,:reference_date,:region_rows,:distinct_structures,:license_note)''',values)
            keys=list(sites[0])
            statement='INSERT INTO hc_site(source_sha,'+','.join(keys)+') VALUES(:source_sha,'+','.join(':b_'+k for k in keys)+')'
            binds=[{'source_sha':source['sha256'],**{'b_'+k:v for k,v in site.items()}} for site in sites]
            cur.executemany(statement,binds)
            conn.commit()
        cur.execute('SELECT COUNT(*),COUNT(DISTINCT structure_code) FROM hc_site WHERE source_sha=:sha',{'sha':source['sha256']})
        total,distinct=cur.fetchone()
        assert(total,distinct)==(source['region_rows'],source['distinct_structures'])
    with oracledb.connect(user='system',password=os.environ['ORACLE_SYSTEM_PASSWORD'],dsn=owner.dsn) as conn:
        cur=conn.cursor()
        for table in ('hc_source','hc_site'):
            cur.execute(f'GRANT SELECT ON health.{table} TO health_read')
        cur.execute('GRANT SELECT ON health.atto TO health_portal')
        for table in ('hc_source','hc_site'):
            cur.execute(f'CREATE OR REPLACE SYNONYM health_read.{table} FOR health.{table}')
    print(json.dumps({'catalog_sites':total,'distinct_structures':distinct,'reference_date':source['reference_date'],'sha256':source['sha256']}))

if __name__=='__main__':main()
