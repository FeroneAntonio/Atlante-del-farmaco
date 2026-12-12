#!/usr/bin/env python3
"""Installa le chiavi composte solo se lo storico è coerente."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.manage import connect

STATEMENTS = (
    ('INDICAZIONE', 'UQ_INDICAZIONE_PRINCIPIO', 'UNIQUE (codice, principio_id)'),
    ('AUTORIZZAZIONE', 'FK_AUT_INDICAZIONE_PRINCIPIO', 'FOREIGN KEY (indicazione_codice, principio_id) REFERENCES indicazione(codice, principio_id)'),
    ('PIANO', 'FK_PIANO_INDICAZIONE_PRINCIPIO', 'FOREIGN KEY (indicazione_codice, principio_id) REFERENCES indicazione(codice, principio_id)'),
)


def install(conn):
    with conn.cursor() as cur:
        for child in ('autorizzazione', 'piano'):
            cur.execute(f'''SELECT COUNT(*) FROM {child} a JOIN indicazione i ON i.codice=a.indicazione_codice
                           WHERE a.principio_id<>i.principio_id''')
            if cur.fetchone()[0]:
                raise RuntimeError(f'Indicazioni incoerenti in {child}; schema invariato')
        for table, constraint, ddl in STATEMENTS:
            cur.execute('SELECT status,validated FROM user_constraints WHERE constraint_name=:name AND table_name=:t', name=constraint, t=table)
            state = cur.fetchone()
            if not state:
                cur.execute(f'ALTER TABLE {table} ADD CONSTRAINT {constraint} {ddl}')
            elif state != ('ENABLED','VALIDATED'):
                cur.execute(f'ALTER TABLE {table} ENABLE VALIDATE CONSTRAINT {constraint}')


if __name__ == '__main__':
    with connect() as connection:
        install(connection)
    print('Vincoli composti attivi e validati')
