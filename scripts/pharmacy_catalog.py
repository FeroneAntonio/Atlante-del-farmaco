#!/usr/bin/env python3
"""Proietta il registro ministeriale sulle sedi attive e sui dati pubblici di mappa."""
import argparse
import csv
import hashlib
import json
from datetime import date, datetime
from pathlib import Path


SOURCE = 'https://www.dati.salute.gov.it/it/dataset/farmacie/'


def parse_date(value):
    value = (value or '').strip()
    return datetime.strptime(value, '%d/%m/%Y').date() if value not in ('', '-') else None


def coordinates(row):
    try:
        lat = float(row['latitudine'].replace(',', '.'))
        lng = float(row['longitudine'].replace(',', '.'))
    except (AttributeError, ValueError):
        return None
    if 39.9 <= lat <= 42.1 and 13.5 <= lng <= 16:
        return [round(lat, 6), round(lng, 6)]
    return None


def import_sites(path, reference):
    rows = {}
    with path.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream, delimiter=';'):
            if row['cod_regione'] != '150':
                continue
            start, end = parse_date(row['data_inizio_validita']), parse_date(row['data_fine_validita'])
            if start and start > reference or end and end < reference:
                continue
            code = row['cod_farmacia'].strip()
            if code in rows and (start or date.min) <= rows[code][0]:
                continue
            rows[code] = (start or date.min, {'id': code, 'nome': row['descrizione_farmacia'].strip(),
                'comune': row['comune'].strip(), 'provincia': row['sigla_provincia'].strip(),
                'indirizzo': row['indirizzo'].strip(), 'cap': row['cap'].strip(),
                'tipo': row['descrizione_tipologia'].strip(), 'posizione': coordinates(row)})
    sites = sorted((site for _, site in rows.values()), key=lambda site: (site['comune'], site['nome'], site['id']))
    if len(sites) < 1000:
        raise ValueError('Registro campano incompleto')
    return {'fonte': SOURCE, 'data': reference.isoformat(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'totale': len(sites), 'geolocalizzate': sum(site['posizione'] is not None for site in sites), 'sedi': sites}


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('csv', type=Path)
    cli.add_argument('riferimento', type=date.fromisoformat)
    cli.add_argument('destinazione', type=Path)
    args = cli.parse_args()
    result = import_sites(args.csv, args.riferimento)
    args.destinazione.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':'))+'\n')
    print(result['totale'], 'sedi attive;', result['geolocalizzate'], 'sedi con coordinate valide')
