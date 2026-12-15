#!/usr/bin/env python3
"""Genera segreti locali oppure crea utenti e privilegi su Oracle."""
import argparse
import os
import re
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from health.config import ROOT

READ_OBJECTS = (
    "dataset_info", "struttura", "indicazione", "paziente", "source_row",
    "data_issue", "atto", "autorizzazione", "v_piani", "v_fatti_spesa",
    "v_erogazioni", "v_recepimenti", "v_atti_regionali_giorno", "abilitazione_registro", "registro",
    "principio_attivo", "v_percorso_medicinali", "v_percorso_ue", "v_percorso_aifa",
)


# Sullo schema del corso i nomi usati dalla dashboard puntano alle viste base.
# Nel portale esteso puntano alle viste aggiornate dal registro delle pubblicazioni.
REPORTING_ALIASES = {
    "hp_v_piani": "v_piani",
    "hp_v_erogazioni": "v_erogazioni",
    "hp_v_fatti_spesa": "v_fatti_spesa",
    "hp_effective_authorization": "autorizzazione",
}


def credential(key: str, default: str | None = None):
    value = os.getenv(key, default)
    if not value or not re.fullmatch(r"[A-Za-z0-9_]{1,64}", value):
        raise RuntimeError(f"{key} deve contenere solo lettere, cifre o underscore")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["env", "users", "read-grants"])
    args = parser.parse_args()
    if args.command == "env":
        path = ROOT / ".env"
        content = (
            "ORACLE_DSN=localhost:1521/FREEPDB1\n"
            "ORACLE_USER=health\n"
            f"ORACLE_PASSWORD=Ha1{secrets.token_hex(18)}\n"
            "ORACLE_APP_USER=health_read\n"
            f"ORACLE_APP_PASSWORD=Ha1{secrets.token_hex(18)}\n"
            f"ORACLE_SYSTEM_PASSWORD=Ha1{secrets.token_hex(18)}\n"
            "ORACLE_POOL_MAX=4\n"
        )
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write(content)
        print(".env creato con segreti casuali e permessi 600")
        return
    import oracledb
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    owner = credential("ORACLE_USER", "health")
    reader = credential("ORACLE_APP_USER", "health_read")
    if owner.lower() == reader.lower():
        raise RuntimeError("Gli account proprietario e lettura devono essere distinti")
    dsn = os.getenv("ORACLE_DSN", "localhost:1521/FREEPDB1")
    with oracledb.connect(
        user="system", password=credential("ORACLE_SYSTEM_PASSWORD"), dsn=dsn
    ) as admin:
        with admin.cursor() as cursor:
            if args.command == "users":
                accounts = ((owner, "ORACLE_PASSWORD"), (reader, "ORACLE_APP_PASSWORD"))
                for name, secret_key in accounts:
                    credential(secret_key)
                    cursor.execute("SELECT COUNT(*) FROM dba_users WHERE username = :u", u=name.upper())
                    if cursor.fetchone()[0]:
                        raise RuntimeError(f"Utente {name} già presente: nessun utente creato")
                for name, secret_key in accounts:
                    password = credential(secret_key)
                    cursor.execute(f'CREATE USER {name} IDENTIFIED BY "{password}"')
                    cursor.execute(f"GRANT CREATE SESSION TO {name}")
                cursor.execute(f"GRANT CREATE TABLE, CREATE VIEW, CREATE PROCEDURE, "
                               f"CREATE SEQUENCE, CREATE TRIGGER TO {owner}")
                cursor.execute(f"ALTER USER {owner} QUOTA 500M ON USERS")
            else:
                for name in READ_OBJECTS:
                    cursor.execute(f"GRANT SELECT ON {owner}.{name} TO {reader}")
                    cursor.execute(f"CREATE OR REPLACE SYNONYM {reader}.{name} FOR {owner}.{name}")
                for alias, fallback in REPORTING_ALIASES.items():
                    cursor.execute("""SELECT object_name FROM dba_objects
                        WHERE owner = :owner AND object_name = :name
                          AND object_type = 'VIEW' AND status = 'VALID'""",
                        owner=owner.upper(), name=alias.upper())
                    target = alias if cursor.fetchone() else fallback
                    if target == alias:
                        cursor.execute(f"GRANT SELECT ON {owner}.{target} TO {reader}")
                    cursor.execute(f"CREATE OR REPLACE SYNONYM {reader}.{alias} FOR {owner}.{target}")
                cursor.execute("SELECT COUNT(*) FROM dba_sys_privs WHERE grantee=:u AND privilege='CREATE SYNONYM'",{'u':reader.upper()})
                if cursor.fetchone()[0]:cursor.execute(f"REVOKE CREATE SYNONYM FROM {reader}")
    print("Operazione completata")


if __name__ == "__main__":
    main()
