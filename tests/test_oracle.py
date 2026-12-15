"""Prove REALI Oracle. Eseguire con HEALTH_TEST_ORACLE=1 dopo install."""
import os
import time
from datetime import timedelta

import oracledb
import pytest

from health.config import Settings

pytestmark = [
    pytest.mark.oracle,
    pytest.mark.skipif(os.getenv("HEALTH_TEST_ORACLE") != "1", reason="Oracle locale richiesto"),
]


@pytest.fixture
def connection():
    settings = Settings.from_env(owner=True)
    with oracledb.connect(user=settings.user, password=settings.password, dsn=settings.dsn) as conn:
        yield conn
        conn.rollback()


def valid_plan(cursor):
    cursor.execute("""
        SELECT p.codice, p.data_emissione, p.data_scadenza
        FROM piano p WHERE p.data_scadenza > p.data_emissione
        AND health_rules.autorizzata(p.struttura_codice,
            p.indicazione_codice, p.data_emissione) = 1
        AND EXISTS (SELECT 1 FROM prescrizione r WHERE r.piano_codice = p.codice)
        FETCH FIRST 1 ROW ONLY
    """)
    return cursor.fetchone()


def test_rejects_expired_prescription_and_accepts_valid_one(connection):
    with connection.cursor() as cursor:
        code, start, expiry = valid_plan(cursor)
        cursor.callproc("health_rules.crea_prescrizione", ["TEST_OK", code, start, 1])
        with pytest.raises(oracledb.DatabaseError) as caught:
            cursor.callproc("health_rules.crea_prescrizione", ["TEST_BAD", code, expiry + timedelta(days=1), 1])
        assert caught.value.args[0].code == 20001
        cursor.execute("SELECT COUNT(*) FROM prescrizione WHERE codice = 'TEST_OK'")
        assert cursor.fetchone()[0] == 1


def test_rejects_unauthorized_structure(connection):
    with connection.cursor() as cursor:
        cursor.execute("SELECT codice, data_emissione FROM v_piani WHERE aut_emissione = 0 FETCH FIRST 1 ROW ONLY")
        code, day = cursor.fetchone()
        with pytest.raises(oracledb.DatabaseError) as caught:
            cursor.callproc("health_rules.crea_prescrizione", ["TEST_UNAUTH", code, day, 1])
        assert caught.value.args[0].code == 20002


def test_full_substitution_closes_only_the_previous_act(connection):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT struttura_codice, denominazione_fonte,
                   indicazione_codice, data_inizio FROM autorizzazione
            FETCH FIRST 1 ROW ONLY
        """)
        structure, label, indication, start = cursor.fetchone()
        # Lo stesso periodo è già coperto: per non violare trg_aut_periodi si usa
        # un'indicazione senza autorizzazioni nella struttura scelta.
        cursor.execute("""
            SELECT codice FROM indicazione i WHERE NOT EXISTS (
                SELECT 1 FROM autorizzazione a WHERE a.indicazione_codice = i.codice
                AND a.struttura_codice = :s) FETCH FIRST 1 ROW ONLY
        """, s=structure)
        indication = cursor.fetchone()[0]
        previous, successor = 900001, 900002
        day = start + timedelta(days=5)
        for identifier, protocol, when in (
            (previous, "TEST/OLD", start), (successor, "TEST/NEW", day)
        ):
            cursor.execute(
                "INSERT INTO atto(id, protocollo, data_atto, tipo) "
                "VALUES (:id, :protocol, :day, 'Test sintetico')",
                id=identifier, protocol=protocol, day=when,
            )
        identifier = cursor.var(oracledb.NUMBER)
        cursor.execute("""
            INSERT INTO autorizzazione (
                atto_id, struttura_codice, denominazione_fonte,
                indicazione_codice, data_inizio
            ) VALUES (:atto, :struttura, :label, :indicazione, :inizio)
            RETURNING id INTO :id
        """, atto=previous, struttura=structure, label=label,
            indicazione=indication, inizio=start, id=identifier)
        auth_id = identifier.getvalue()[0]
        cursor.callproc("health_rules.sostituisci_atto", [successor, previous])
        cursor.execute("SELECT data_fine FROM autorizzazione WHERE id = :id", id=auth_id)
        assert cursor.fetchone()[0] == day - timedelta(days=1)


def test_write_lock_serializes_a_second_session(connection):
    settings = Settings.from_env(owner=True)
    with connection.cursor() as cursor:
        cursor.execute("SELECT id FROM write_guard WHERE id = 1 FOR UPDATE")
    with oracledb.connect(user=settings.user, password=settings.password, dsn=settings.dsn) as second:
        with second.cursor() as cursor:
            code, start, _ = valid_plan(cursor)
            started = time.monotonic()
            with pytest.raises(oracledb.DatabaseError) as caught:
                cursor.callproc("health_rules.crea_prescrizione", ["TEST_LOCK", code, start, 1])
            assert caught.value.args[0].code in (54, 30006)
            assert time.monotonic() - started >= 4
            cursor.execute("SELECT COUNT(*) FROM prescrizione WHERE codice = 'TEST_LOCK'")
            assert cursor.fetchone()[0] == 0


def test_analytics_are_compiled_and_have_the_expected_historical_counts(connection):
    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM v_piani WHERE aut_emissione = 0")
        assert cursor.fetchone()[0] == 20
        cursor.execute("SELECT SUM(orfana), SUM(fuori_piano) FROM v_erogazioni")
        assert cursor.fetchone() == (8, 9)
        cursor.execute("SELECT COUNT(*) FROM user_objects WHERE status = 'INVALID'")
        assert cursor.fetchone()[0] == 0


def test_erogation_quantity_is_checked_after_statement(connection):
    with connection.cursor() as cursor:
        code, day, _ = valid_plan(cursor)
        cursor.execute("""
            SELECT c.aic FROM confezione c
            JOIN indicazione i ON i.principio_id = c.principio_id
            JOIN piano p ON p.indicazione_codice = i.codice
            WHERE p.codice = :code FETCH FIRST 1 ROW ONLY
        """, code=code)
        aic = cursor.fetchone()[0]
        cursor.execute("SELECT MIN(codice) FROM farmacia WHERE tipo = 'OSPEDALIERA'")
        pharmacy = cursor.fetchone()[0]
        cursor.callproc("health_rules.crea_prescrizione", ["TEST_QTY", code, day, 1])
        sql = """
            INSERT INTO erogazione (
                codice, prescrizione_codice, riferimento_fonte, data_erogazione,
                aic, confezioni, canale, costo_euro, farmacia_codice
            ) VALUES (:code, 'TEST_QTY', 'TEST_QTY', :day, :aic, 1, 'Distribuzione diretta', 1, :farmacia)
        """
        cursor.execute(sql, code="TEST_E1", day=day, aic=aic, farmacia=pharmacy)
        with pytest.raises(oracledb.DatabaseError) as caught:
            cursor.execute(sql, code="TEST_E2", day=day, aic=aic, farmacia=pharmacy)
        assert caught.value.args[0].code == 20012
        cursor.execute("SELECT COUNT(*) FROM erogazione WHERE prescrizione_codice = 'TEST_QTY'")
        assert cursor.fetchone()[0] == 1


def test_overlapping_authorization_is_rejected(connection):
    with connection.cursor() as cursor:
        with pytest.raises(oracledb.DatabaseError) as caught:
            cursor.execute("""
                INSERT INTO autorizzazione (atto_id, struttura_codice, denominazione_fonte,
                    indicazione_codice, data_inizio)
                SELECT atto_id, struttura_codice, 'Test', indicazione_codice, data_inizio + 1
                FROM autorizzazione WHERE data_fine IS NULL FETCH FIRST 1 ROW ONLY
            """)
        assert caught.value.args[0].code == 20014


def test_batch_dispensing_is_atomic_and_rejects_unknown_channel(connection):
    with connection.cursor() as cursor:
        code, day, _ = valid_plan(cursor)
        cursor.execute("""
            SELECT MIN(c.aic)
            FROM confezione c JOIN indicazione i ON i.principio_id = c.principio_id
            JOIN piano p ON p.indicazione_codice = i.codice
            WHERE p.codice = :code
        """, code=code)
        aic = cursor.fetchone()[0]
        cursor.execute("SELECT MIN(codice) FROM farmacia WHERE tipo = 'OSPEDALIERA'")
        pharmacy = cursor.fetchone()[0]
        cursor.callproc("health_rules.crea_prescrizione", ["TEST_BATCH", code, day, 1])
        for canal, size, error in (("Errato", 1, 2290), ("Distribuzione diretta", 2, 20012)):
            with pytest.raises(oracledb.DatabaseError) as caught:
                cursor.execute("""
                    INSERT INTO erogazione (
                        codice, prescrizione_codice, riferimento_fonte, data_erogazione,
                        aic, confezioni, canale, costo_euro, farmacia_codice
                    )
                    SELECT 'TEST_BATCH_' || LEVEL, 'TEST_BATCH', 'TEST_BATCH', :day,
                           :aic, 1, :canal, 1, :pharmacy
                    FROM dual CONNECT BY LEVEL <= :row_count
                """, day=day, aic=aic, canal=canal, pharmacy=pharmacy, row_count=size)
            assert caught.value.args[0].code == error
            cursor.execute("SELECT COUNT(*) FROM erogazione WHERE prescrizione_codice = 'TEST_BATCH'")
            assert cursor.fetchone()[0] == 0


def test_dpc_requires_an_enabled_community_pharmacy(connection):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT e.codice FROM erogazione e JOIN farmacia f ON f.codice = e.farmacia_codice
            WHERE f.tipo = 'OSPEDALIERA' FETCH FIRST 1 ROW ONLY
        """)
        code = cursor.fetchone()[0]
        with pytest.raises(oracledb.DatabaseError) as caught:
            cursor.execute("UPDATE erogazione SET canale = 'Distribuzione per conto' WHERE codice = :c", c=code)
        assert caught.value.args[0].code == 20015


def test_reader_cannot_insert_or_execute_operational_package():
    settings = Settings.from_env()
    owner = Settings.from_env(owner=True).user
    with oracledb.connect(user=settings.user, password=settings.password, dsn=settings.dsn) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM v_piani")
            assert cursor.fetchone()[0] == 3853
            with pytest.raises(oracledb.DatabaseError) as caught:
                cursor.execute(f"DELETE FROM {owner}.piano WHERE codice = 'TEST_DOES_NOT_EXIST'")
            assert caught.value.args[0].code in (942, 1031)
            with pytest.raises(oracledb.DatabaseError) as package_error:
                cursor.callproc(f"{owner}.health_rules.crea_prescrizione", ["TEST_READER", "missing", None, 1])
            assert package_error.value.args[0].code in (6550, 1031)

def test_runtime_system_privileges_are_session_only():
    from health.main import database as reader
    from health.portal.store import portal_db
    from health.analyst import database as analyst
    for database in (reader,portal_db,analyst):
        privileges={row['privilege'] for row in database.query('SELECT privilege FROM session_privs')}
        assert privileges=={'CREATE SESSION'}
        with database.connection() as conn,conn.cursor() as cur:
            try:
                cur.execute('CREATE SYNONYM qa_forbidden_synonym FOR health.paziente')
            except oracledb.DatabaseError as error:
                assert error.args[0].code==1031
            else:
                cur.execute('DROP SYNONYM qa_forbidden_synonym')
                pytest.fail('Il runtime non deve creare oggetti di schema')
