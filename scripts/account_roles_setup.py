#!/usr/bin/env python3
"""Aggiunge i profili farmacia e dimostrativi dopo la migrazione direttore."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.manage import connect, execute_file


if __name__ == "__main__":
    with connect() as connection:
        execute_file(connection, "extra/14_account_roles.sql")
        connection.commit()
