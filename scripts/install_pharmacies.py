#!/usr/bin/env python3
"""Crea e aggiorna in Oracle le anagrafiche pubbliche usate da Farmacie."""
import argparse
import csv
from datetime import datetime, timedelta
import gzip
from hashlib import sha256
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import oracledb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from health.config import ROOT, Settings, SQL_ROOT
from health.pharmacies import AIFA_PACKAGES, CATALOG, OBSERVATIONS, SOURCES, packages
from scripts.manage import statements

PARTNERS = ROOT / 'data/catalog/farmacie-schede-campania.json'


def merge(cursor, table, keys, rows):
    if not rows:
        return
    fields = list(rows[0])
    match = ' AND '.join(f't.{field} = s.{field}' for field in keys)
    source = ', '.join(f':{field} AS {field}' for field in fields)
    changes = ', '.join(f't.{field} = s.{field}' for field in fields if field not in keys)
    names = ', '.join(fields)
    values = ', '.join(f's.{field}' for field in fields)
    revision = f'WHEN MATCHED THEN UPDATE SET {changes}' if changes else ''
    statement = f"""
        MERGE INTO {table} t USING (SELECT {source} FROM dual) s ON ({match})
        {revision} WHEN NOT MATCHED THEN INSERT ({names}) VALUES ({values})
    """
    for start in range(0, len(rows), 1000):
        cursor.executemany(statement, rows[start:start + 1000])


def seed_data():
    sites = json.loads(CATALOG.read_text())['sedi']
    sites = [dict((field, row[field]) for field in ('id', 'nome', 'indirizzo', 'comune', 'provincia', 'cap', 'tipo'))
             | dict(zip(('lat', 'lng'), row['posizione'] or (None, None))) for row in sites]
    with gzip.open(AIFA_PACKAGES, mode='rt', encoding='utf-8', newline='') as stream:
        aifa = {row['aic'] for row in csv.DictReader(stream, delimiter=';')}
    drugs = [{**row, 'origine': 'AIFA' if row['aic'] in aifa else 'CORSO'} for row in packages().values()]
    sources = []
    for i, row in enumerate(json.loads(SOURCES.read_text()), 1):
        sources.append({'id': f'portale-{i}', 'sede': row['farmacia'], 'nome': row['nome'], 'url': row['url'],
                        'tipo': row['tipo'], 'metodo': 'collegamento', 'indirizzo_fonte': None})
    partner_data = json.loads(PARTNERS.read_text())
    sources.extend(partner_data['fonti'])
    links = partner_data['schede']
    manual = {}
    manual_sources = {}
    for row in json.loads(OBSERVATIONS.read_text()):
        if row.get('esito') != 'disponibile' or row.get('canale') != 'ritiro_in_sede':
            continue
        url, site, aic = row['fonte'], row['farmacia'], row['aic']
        source_id = 'lettura-' + sha256(f'{site}/{url}'.encode()).hexdigest()[:24]
        checked = datetime.fromisoformat(row['verificata_il'])
        expires = datetime.fromisoformat(row['valida_fino'])
        if checked.tzinfo is None or expires.tzinfo is None or expires <= checked:
            raise ValueError(f'Validità incoerente per il riscontro {site}/{aic}')
        manual_sources[source_id] = {
            'id': source_id, 'sede': site, 'nome': 'Conferma per ritiro in sede', 'url': url,
            'tipo': 'Conferma documentata', 'metodo': 'lettura', 'indirizzo_fonte': None,
        }
        key = (source_id, aic)
        if key not in manual or checked > manual[key]['verificata_il']:
            manual[key] = {'fonte': source_id, 'aic': aic, 'url': url, 'esito': 'confermato',
                           'verificata_il': checked, 'valida_fino': min(expires, checked + timedelta(hours=4))}
    sources.extend(manual_sources.values())
    site_ids = {row['id'] for row in sites}
    sources_by_id = {row['id']: row for row in sources}
    assert len(sources) == len(sources_by_id)
    assert len(links) == len({(row['fonte'], row['aic']) for row in links})
    for row in sources:
        assert row['sede'] is None or row['sede'] in site_ids
        assert urlparse(row['url']).scheme == 'https'
    for row in [*links, *manual.values()]:
        assert row['aic'] in packages() and urlparse(row['url']).scheme == 'https'
        source = sources_by_id[row['fonte']]
        assert urlparse(source['url']).netloc == urlparse(row['url']).netloc
    return sites, drugs, sources, links, list(manual.values())


def install(connection, *, sources_only=False):
    sites, drugs, sources, links, manual = seed_data()
    with connection.cursor() as cursor:
        cursor.execute('SELECT table_name FROM user_tables')
        existing = {row[0].lower() for row in cursor}
        cursor.execute("SELECT COUNT(*) FROM user_tab_columns WHERE table_name='HF_GIACENZA' AND column_name='RICONTROLLA_FINO'")
        has_refresh_column = bool(cursor.fetchone()[0])
        for filename in ('11_pharmacies.sql', '12_pharmacy_discovery.sql'):
            for ddl in statements(SQL_ROOT / 'extra' / filename):
                table = re.match(r'CREATE TABLE (\w+)', ddl, re.IGNORECASE)
                if ddl.startswith('ALTER TABLE hf_giacenza ADD ricontrolla_fino') and has_refresh_column:
                    continue
                if not table or table[1].lower() not in existing:
                    cursor.execute(ddl)
        cursor.execute("SELECT text FROM user_errors WHERE name IN ('HF_MONITOR','HF_RICERCHE') AND attribute = 'ERROR'")
        if errors := cursor.fetchall():
            raise RuntimeError(f'Pacchetto hf_monitor non valido: {errors}')
        if not sources_only:
            merge(cursor, 'hf_sede', ('id',), sites)
            merge(cursor, 'hf_aic', ('aic',), drugs)
        merge(cursor, 'hf_fonte', ('id',), sources)
        merge(cursor, 'hf_giacenza', ('fonte', 'aic'), links)
        if manual:
            cursor.setinputsizes(verificata_il=oracledb.DB_TYPE_TIMESTAMP_TZ, valida_fino=oracledb.DB_TYPE_TIMESTAMP_TZ)
            merge(cursor, 'hf_giacenza', ('fonte', 'aic'), manual)
        if not has_refresh_column:
            cursor.execute("""
                UPDATE hf_giacenza SET ricontrolla_fino = SYSTIMESTAMP + INTERVAL '30' MINUTE
                WHERE fonte IN (SELECT id FROM hf_fonte WHERE metodo = 'apoteca')
            """)
        connection.commit()
        for table in ('hf_sede', 'hf_aic', 'hf_fonte', 'hf_giacenza'):
            cursor.execute(f'SELECT COUNT(*) FROM {table}')
            print(f'{table} {cursor.fetchone()[0]}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dsn', help='DSN Oracle per la migrazione')
    parser.add_argument('--solo-fonti', action='store_true', help='Aggiorna fonti e schede su un catalogo Oracle già caricato')
    args = parser.parse_args()
    settings = Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user, password=settings.password, dsn=args.dsn or settings.dsn) as connection:
        install(connection, sources_only=args.solo_fonti)


if __name__ == '__main__':
    main()
