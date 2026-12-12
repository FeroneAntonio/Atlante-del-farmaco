import threading
from contextlib import contextmanager
from decimal import Decimal

import oracledb

from health.config import Settings


class Database:
    """Un pool per processo, connessioni brevi per richiesta."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._pool = None
        self._lock = threading.Lock()

    @contextmanager
    def connection(self):
        with self._lock:
            if self._pool is None:
                if not self.settings.password:
                    raise RuntimeError("Configurare ORACLE_APP_PASSWORD nel file .env")
                self._pool = oracledb.create_pool(
                    user=self.settings.user,
                    password=self.settings.password,
                    dsn=self.settings.dsn,
                    min=0,
                    max=self.settings.pool_max,
                    increment=1,
                    getmode=oracledb.POOL_GETMODE_TIMEDWAIT,
                    wait_timeout=5000,
                )
        with self._pool.acquire() as connection:
            connection.call_timeout = 15000
            yield connection

    def query(self, sql: str, binds: dict | None = None) -> list[dict]:
        with self.connection() as connection, connection.cursor() as cursor:
            cursor.execute(sql, binds or {})
            columns = [column[0].lower() for column in cursor.description]
            return [
                dict(zip(columns, [self._value(value) for value in row]))
                for row in cursor
            ]

    @staticmethod
    def _value(value):
        if isinstance(value, oracledb.LOB):
            return value.read()
        if isinstance(value, Decimal):
            return float(value)
        return value

    def close(self):
        with self._lock:
            if self._pool:
                self._pool.close()
                self._pool = None
