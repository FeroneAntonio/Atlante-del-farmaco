#!/usr/bin/env python3
"""Aggiunge il ruolo direttore e l’associazione verificata alla struttura."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.manage import connect


VERSION = '011_director'


def install(connection):
    with connection.cursor() as cur:
        cur.execute('SELECT COUNT(*) FROM hp_migration WHERE version=:v', v=VERSION)
        if cur.fetchone()[0]:
            return
        for table in ('HP_ACCOUNT', 'HP_INVITE'):
            cur.execute("SELECT COUNT(*) FROM user_tab_columns WHERE table_name=:t AND column_name='DIRECTOR_STRUCTURE'", t=table)
            if not cur.fetchone()[0]:
                cur.execute(f'ALTER TABLE {table} ADD (director_structure VARCHAR2(100))')
            cur.execute("SELECT constraint_name,search_condition_vc FROM user_constraints WHERE table_name=:t AND constraint_type='C'", t=table)
            constraints = dict(cur.fetchall())
            replacement = table + '_DIRECTOR_ROLE'
            if replacement not in constraints:
                cur.execute(f'''ALTER TABLE {table} ADD CONSTRAINT {replacement} CHECK (
                    (role='patient' AND patient_code IS NOT NULL AND clinician_code IS NULL AND director_structure IS NULL)
                    OR (role='clinician' AND clinician_code IS NOT NULL AND patient_code IS NULL AND director_structure IS NULL)
                    OR (role='director' AND patient_code IS NULL AND clinician_code IS NULL AND director_structure IS NOT NULL)
                    OR (role IN('member','reviewer','admin') AND patient_code IS NULL AND clinician_code IS NULL AND director_structure IS NULL)
                )''')
            reference = table + '_DIRECTOR_FK'
            cur.execute('SELECT COUNT(*) FROM user_constraints WHERE constraint_name=:n', n=reference)
            if not cur.fetchone()[0]:
                cur.execute(f'ALTER TABLE {table} ADD CONSTRAINT {reference} FOREIGN KEY (director_structure) REFERENCES struttura(codice)')
            # Le nuove invarianti sono già attive prima di rimuovere i CHECK precedenti.
            for name, condition in constraints.items():
                if name != replacement and condition and re.search(r"\brole\s+IN\s*\(", condition, re.I):
                    if not re.fullmatch(r'[A-Z0-9_$#]+', name):
                        raise RuntimeError('Nome di vincolo non previsto')
                    cur.execute(f'ALTER TABLE {table} DROP CONSTRAINT {name}')
        cur.execute('INSERT INTO hp_migration(version) VALUES (:v)', v=VERSION)
    connection.commit()


if __name__ == '__main__':
    with connect() as connection:
        install(connection)
    print('Ruolo direttore collegato a struttura per account e inviti')
