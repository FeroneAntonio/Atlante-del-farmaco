#!/usr/bin/env python3
"""Gestione locale: prepare, profile, init, load, verify e install."""
import argparse
import io
import json
import os
import re
import sys
import zipfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from health.config import ROOT, Settings, SQL_ROOT
from health.import_data import Dataset, LOAD_ORDER


def prepare(archive: Path):
    destination = ROOT / "data"
    destination.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as outer:
        entries = [name for name in outer.namelist() if name.lower().endswith(".zip")]
        briefs = [name for name in outer.namelist() if name.lower().endswith(".pdf")]
        if len(entries) != 1 or len(briefs) != 1:
            raise ValueError("Health.zip deve contenere una traccia PDF e uno ZIP dataset")
        (destination / "traccia.pdf").write_bytes(outer.read(briefs[0]))
        with zipfile.ZipFile(io.BytesIO(outer.read(entries[0]))) as inner:
            root = (destination / "materiali").resolve()
            for item in inner.infolist():
                path = (root / item.filename).resolve()
                if not path.is_relative_to(root):
                    raise ValueError("Percorso ZIP non sicuro")
                if item.is_dir():
                    path.mkdir(parents=True, exist_ok=True)
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(inner.read(item))
    print("Traccia e dataset estratti in data/")


def dataset():
    return Dataset(ROOT / "data/materiali/Datasets").build()


def profile():
    data = dataset()
    report = data.report()
    (ROOT / "docs/importazione.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))


def connect():
    import oracledb
    settings = Settings.from_env(owner=True)
    if not settings.password:
        raise RuntimeError("Configurare ORACLE_PASSWORD nel file .env")
    return oracledb.connect(user=settings.user, password=settings.password, dsn=settings.dsn)


def statements(path: Path):
    for statement in re.split(r"(?m)^/\s*$", path.read_text(encoding="utf-8")):
        # Mantiene i commenti dentro il PL/SQL. Rimuove solo righe di commento esterne.
        code = "\n".join(line for line in statement.splitlines() if not line.lstrip().startswith("--")).strip()
        if code:
            yield code


def execute_file(connection, name, *, ddl_only=False):
    with connection.cursor() as cursor:
        for code in statements(SQL_ROOT / name):
            if ddl_only and not code.upper().startswith("CREATE"):
                continue
            cursor.execute(code)
    print(f"Eseguito {name}")


def load(connection):
    import oracledb
    data = dataset()
    with connection.cursor() as cursor:
        cursor.execute("SELECT sha256 FROM dataset_info WHERE id = 1")
        existing = cursor.fetchone()
        if existing:
            if existing[0] != data.sha256:
                raise RuntimeError("Dataset differente: usare uno schema nuovo, evitando sovrascritture")
            print("Dataset già caricato, SHA-256 identico")
            return
        cursor.execute("SELECT COUNT(*) FROM source_row")
        if cursor.fetchone()[0]:
            raise RuntimeError("Schema contiene dati parziali o estranei: usare uno schema nuovo")
        cursor.execute("SELECT COUNT(*) FROM user_triggers WHERE status = 'ENABLED'")
        if cursor.fetchone()[0]:
            raise RuntimeError("Caricare lo storico prima di installare i trigger operativi")
        try:
            for table in LOAD_ORDER:
                rows = data.tables[table]
                if not rows:
                    continue
                columns = list(rows[0])
                # Lascia avanzare l'identity Oracle durante il caricamento.
                if table == "autorizzazione":
                    columns.remove("id")
                records = [{key: row[key] for key in columns} for row in rows]
                binds = ", ".join(f":{key}" for key in columns)
                sizes = {}
                for key in columns:
                    value = next((row[key] for row in records if row[key] is not None), None)
                    if isinstance(value, str):
                        sizes[key] = max(1, max(len((row[key] or "").encode("utf-8")) for row in records))
                    elif isinstance(value, date):
                        sizes[key] = oracledb.DB_TYPE_DATE
                    elif value is not None:
                        sizes[key] = oracledb.DB_TYPE_NUMBER
                sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({binds})"
                # Stringhe dirette anche per i CLOB: evita un round-trip LOB per riga.
                with connection.cursor() as batch_cursor:
                    batch_cursor.setinputsizes(**sizes)
                    for start in range(0, len(records), 500):
                        batch_cursor.executemany(sql, records[start:start + 500])
                print(f"{table}: {len(records)}")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
    profile()


def verify(connection):
    from collections import Counter
    data = dataset()
    with connection.cursor() as cursor:
        cursor.execute("SELECT object_name, object_type FROM user_objects WHERE status = 'INVALID'")
        invalid = cursor.fetchall()
        if invalid:
            cursor.execute("SELECT name, line, text FROM user_errors ORDER BY name, sequence")
            raise RuntimeError(f"Oggetti non validi: {invalid}; errori: {cursor.fetchall()}")
        for table in LOAD_ORDER:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            actual = cursor.fetchone()[0]
            expected = len(data.tables[table])
            if actual != expected:
                raise RuntimeError(f"{table}: attesi {expected}, trovati {actual}")
        cursor.execute("SELECT COUNT(*) FROM user_triggers WHERE status = 'ENABLED'")
        # 6 guardie + trg_aut_periodi, trg_piano, trg_prescrizione, trg_erogazione,
        # trg_erogazione_farmacia, trg_quantita_erogata, trg_sostituzione.
        if cursor.fetchone()[0] != 13:
            raise RuntimeError("Il numero dei trigger operativi non corrisponde allo schema")
    from datetime import datetime, timezone
    evidence = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "dataset_sha256": data.sha256,
        "counts_and_compilation": "passed",
        "operational_integration_tests": "eseguire separatamente pytest -m oracle",
    }
    (ROOT / "docs/oracle-verifica.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    print("Conteggi e compilazione Oracle verificati")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "profile", "init", "load", "install", "verify"])
    parser.add_argument("--archive", type=Path, default=ROOT / "data/Health.zip")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.archive)
        return
    if args.command == "profile":
        profile()
        return
    with connect() as connection:
        if args.command == "init":
            with connection.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM user_tables")
                if cursor.fetchone()[0]:
                    raise RuntimeError("init richiede uno schema vuoto")
            execute_file(connection, "01_ddl.sql")
            connection.commit()
        if args.command in ("load", "install"):
            load(connection)
        if args.command == "install":
            execute_file(connection, "04_procedure.sql")
            execute_file(connection, "03_trigger.sql")
            execute_file(connection, "05_query.sql", ddl_only=True)
            execute_file(connection, "06_viste_percorso.sql", ddl_only=True)
        if args.command in ("verify", "install"):
            verify(connection)


if __name__ == "__main__":
    main()
