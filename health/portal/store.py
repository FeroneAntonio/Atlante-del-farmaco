import os
import json
import uuid
import oracledb
from contextlib import contextmanager

from health.config import Settings
from health.db import Database

portal_db = Database(Settings(
    dsn=os.getenv('ORACLE_DSN', 'localhost:1521/FREEPDB1'),
    user=os.getenv('ORACLE_PORTAL_USER', 'health_portal'),
    password=os.getenv('ORACLE_PORTAL_PASSWORD', ''), pool_max=4,
))


def uid():
    return uuid.uuid4().hex


def records(cursor):
    columns = [column[0].lower() for column in cursor.description]
    return [dict(zip(columns, [Database._value(v) for v in row])) for row in cursor]


def query(cursor, sql, binds=None):
    cursor.execute(sql, binds or {})
    return records(cursor)


def audit(cursor, actor, action, resource, detail=None):
    cursor.execute('INSERT INTO hp_audit(id,actor_id,action,resource_key,detail) VALUES(:id,:actor,:action,:target_resource,:detail)',
                   dict(id=uid(), actor=actor, action=action, target_resource=resource, detail=detail))


@contextmanager
def transaction():
    with portal_db.connection() as connection, connection.cursor() as cursor:
        try:
            yield cursor
            connection.commit()
        except BaseException:
            connection.rollback()
            raise


def lock_account(cursor,account_id):
    """Ordine dei lock: account prima di MFA/sessioni/quote del titolare."""
    from fastapi import HTTPException
    cursor.execute('SELECT id FROM hp_account WHERE id=:id AND disabled=0 FOR UPDATE',{'id':account_id})
    if not cursor.fetchone():
        raise HTTPException(401,'Account non disponibile')


def json_value(value):
    # Oracle può restituire JSON già decodificato oppure un CLOB letto come testo.
    return json.loads(value) if isinstance(value,(str,bytes,bytearray)) else value


def clob_value(cursor, value):
    """Bind explicit CLOBs for Unicode provenance snapshots larger than VARCHAR2."""
    variable=cursor.var(oracledb.DB_TYPE_CLOB)
    variable.setvalue(0,value)
    return variable
