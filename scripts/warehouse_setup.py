#!/usr/bin/env python3
"""Installa e aggiorna il data mart Oracle su uno schema senza login."""
import argparse
import os
import re
import sys
from pathlib import Path

import oracledb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from health.config import Settings, SQL_ROOT
from scripts.manage import statements

SCHEMA = "HEALTH_DW"
JOB = f"{SCHEMA}.REFRESH_DAILY"


def identifier(value):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,29}", value):
        raise ValueError(f"Identificatore Oracle non valido: {value!r}")
    return value.upper()


def install(cursor, owner, reader):
    cursor.execute("SELECT authentication_type FROM dba_users WHERE username=:name", name=SCHEMA)
    account = cursor.fetchone()
    if account is None:
        cursor.execute(f"CREATE USER {SCHEMA} NO AUTHENTICATION QUOTA 64M ON USERS")
    elif account[0] != "NONE":
        raise RuntimeError(f"Lo schema {SCHEMA} esiste e ammette l'autenticazione")

    base_views = ("V_FATTI_SPESA", "V_EROGAZIONI", "V_PIANI")
    cursor.execute("""SELECT object_name, status FROM dba_objects WHERE owner=:owner AND object_type='VIEW'
        AND object_name IN ('HP_V_FATTI_SPESA','HP_V_EROGAZIONI','HP_V_PIANI')""", owner=owner)
    extended = dict(cursor.fetchall())
    if extended and (len(extended) != len(base_views) or set(extended.values()) != {"VALID"}):
        raise RuntimeError("Le viste del portale sono incomplete o non valide")
    views = tuple(f"HP_{name}" for name in base_views) if extended else base_views
    source = (SQL_ROOT / "extra/13_warehouse_source.sql").read_text(encoding="utf-8").strip()
    for name, value in zip(("OWNER", "SPENDING", "DISPENSING", "PLANS"), (owner, *views)):
        source = source.replace(f"@{name}@", value)
    cursor.execute(source)
    cursor.execute(f"GRANT SELECT ON {owner}.hdw_sorgente TO {SCHEMA}")

    cursor.execute("SELECT table_name FROM dba_tables WHERE owner=:name", name=SCHEMA)
    tables = {name for (name,) in cursor}
    for sql in statements(SQL_ROOT / "extra/13_warehouse.sql"):
        table = re.match(r"CREATE (?:GLOBAL TEMPORARY )?TABLE health_dw\.(\w+)", sql)
        if table and table[1].upper() in tables:
            continue
        cursor.execute(sql.replace("@OWNER@", owner))

    cursor.execute("""SELECT name, line, text FROM dba_errors
        WHERE owner=:name AND attribute='ERROR' ORDER BY name, sequence""", name=SCHEMA)
    errors = cursor.fetchall()
    if errors:
        raise RuntimeError(f"Compilazione data mart: {errors}")

    cursor.execute(f"""MERGE INTO {SCHEMA}.stato_caricamento target
        USING (SELECT 1 id FROM dual) source ON (target.id=source.id)
        WHEN NOT MATCHED THEN INSERT (id) VALUES (1)""")
    cursor.callproc(f"{SCHEMA}.aggiorna")
    for view in ("v_erogazioni", "v_piani", "stato_caricamento"):
        cursor.execute(f"GRANT SELECT ON {SCHEMA}.{view} TO {reader}")
    cursor.execute("SELECT enabled FROM dba_scheduler_jobs WHERE owner=:name AND job_name='REFRESH_DAILY'", name=SCHEMA)
    scheduled = cursor.fetchone()
    if scheduled is None:
        cursor.execute("""BEGIN
            DBMS_SCHEDULER.CREATE_JOB(job_name => :job, job_type => 'STORED_PROCEDURE',
              job_action => :action, repeat_interval => 'FREQ=DAILY;BYHOUR=3;BYMINUTE=0;BYSECOND=0',
              start_date => SYSTIMESTAMP AT TIME ZONE 'Europe/Rome', enabled => TRUE);
            END;""", job=JOB, action=f"{SCHEMA}.AGGIORNA")
    elif scheduled[0] != "TRUE":
        cursor.callproc("DBMS_SCHEDULER.ENABLE", [JOB])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Esegue solo il ricaricamento")
    args = parser.parse_args()
    settings = Settings.from_env(owner=True)
    owner = identifier(settings.user)
    reader = identifier(Settings.from_env().user)
    if len({owner, reader, SCHEMA, "SYSTEM"}) != 4:
        raise ValueError("Proprietario, lettore e warehouse devono essere schemi distinti")
    with oracledb.connect(user="system", password=os.environ["ORACLE_SYSTEM_PASSWORD"], dsn=settings.dsn) as conn:
        with conn.cursor() as cursor:
            if args.refresh:
                cursor.callproc(f"{SCHEMA}.aggiorna")
            else:
                install(cursor, owner, reader)
            cursor.execute(f"SELECT aggiornato_il, erogazioni, piani FROM {SCHEMA}.stato_caricamento")
            refreshed, dispensings, plans = cursor.fetchone()
    print(f"Data mart aggiornato alle {refreshed}: {dispensings} erogazioni, {plans} piani.")


if __name__ == "__main__":
    main()
