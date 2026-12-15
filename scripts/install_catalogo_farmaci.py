#!/usr/bin/env python3
"""Carica in Oracle il catalogo pubblico AIFA, mantenendo lo storico Health."""
from datetime import date
from hashlib import sha256
import json

from health.config import SQL_ROOT
from health.pharmacy_catalog import snapshot
from scripts.manage import connect, statements


def install(connection):
    data = snapshot()
    packages = data['confezioni']
    edition = date.fromisoformat(data['edizione_centri'])
    authorizations = [
        dict(row, edizione=edition, id=sha256(json.dumps(row, sort_keys=True).encode()).hexdigest())
        for row in data['abilitazioni']
    ]
    if not packages or not authorizations:
        raise ValueError('Snapshot AIFA incompleto')

    with connection.cursor() as cursor:
        cursor.execute('SELECT object_name FROM user_objects WHERE object_type IN (\'TABLE\', \'INDEX\')')
        existing = {row[0].lower() for row in cursor}
        for ddl in statements(SQL_ROOT / 'extra/15_catalogo_farmaci_pubblico.sql'):
            words = ddl.split()
            if words[0] != 'CREATE' or words[2].split('(')[0] not in existing:
                cursor.execute(ddl)

        # I monitor esistenti continuano a usare HF_AIC e conservano le rilevazioni storiche.
        cursor.execute('LOCK TABLE hf_perimetro IN EXCLUSIVE MODE')
        cursor.execute('DELETE FROM hf_perimetro')
        cursor.execute('DELETE FROM hf_centro_aifa')
        for start in range(0, len(packages), 1000):
            group = packages[start:start + 1000]
            cursor.executemany("""
                MERGE INTO hf_aic t
                USING (SELECT :aic AS aic, :nome AS nome, :principio AS principio,
                              :confezione AS confezione FROM dual) s
                ON (t.aic = s.aic)
                WHEN MATCHED THEN UPDATE SET t.nome = s.nome, t.principio = s.principio,
                                             t.confezione = s.confezione, t.origine = 'AIFA'
                WHEN NOT MATCHED THEN INSERT (aic, nome, principio, confezione, origine)
                    VALUES (s.aic, s.nome, s.principio, s.confezione, 'AIFA')
            """, [{key: value for key, value in row.items() if key != 'regime'} for row in group])
            cursor.executemany('INSERT INTO hf_perimetro (aic, regime) VALUES (:aic, :regime)',
                               [{'aic': row['aic'], 'regime': row['regime']} for row in group])
        for start in range(0, len(authorizations), 1000):
            cursor.executemany("""
                INSERT INTO hf_centro_aifa (id, nome_aifa, struttura, registro, patologia, indicazione, edizione)
                VALUES (:id, :nome_aifa, :struttura, :registro, :patologia, :indicazione, :edizione)
            """, authorizations[start:start + 1000])
        for table, expected in (('hf_perimetro', len(packages)), ('hf_centro_aifa', len(authorizations))):
            cursor.execute(f'SELECT COUNT(*) FROM {table}')
            if cursor.fetchone()[0] != expected:
                raise RuntimeError(f'Conteggio inatteso in {table}')
    connection.commit()
    print(f'{len(packages)} confezioni, {len(authorizations)} voci del registro AIFA')


if __name__ == '__main__':
    with connect() as connection:
        install(connection)
