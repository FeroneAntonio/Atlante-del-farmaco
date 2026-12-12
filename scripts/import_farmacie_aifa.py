#!/usr/bin/env python3
"""Ricava il catalogo di ricerca dal CSV Anagrafica Farmaci AIFA."""
import argparse
import csv
import gzip
import io
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    with args.source.open(encoding='utf-8-sig', newline='') as stream:
        rows = {
            row['CODICE_AIC']: (
                row['DENOMINAZIONE'], row['PA_ASSOCIATI'] or '', row['DESCRIZIONE']
            )
            for row in csv.DictReader(stream, delimiter=';')
            if row['STATO_AMMINISTRATIVO'] == 'Autorizzata'
            and re.fullmatch(r'[0-9]{9}', row['CODICE_AIC'])
        }
    if not rows:
        parser.error('Il CSV AIFA non contiene confezioni autorizzate con AIC valido.')
    with args.destination.open('wb') as stream:
        with gzip.GzipFile(fileobj=stream, filename='', mode='wb', mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding='utf-8', newline='') as text:
                writer = csv.writer(text, delimiter=';', lineterminator='\n')
                writer.writerow(('aic', 'nome', 'principio', 'confezione'))
                writer.writerows((aic, *row) for aic, row in sorted(rows.items()))
    print(f'{len(rows):,} confezioni AIFA')


if __name__ == '__main__':
    main()
