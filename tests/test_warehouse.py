"""Confronto tra data mart e viste Oracle operative dopo warehouse_setup.py."""
from datetime import date
import os

import pytest
from fastapi.testclient import TestClient

from health import queries
from health.config import Settings
from health.db import Database
from health.main import app

pytestmark = [
    pytest.mark.oracle,
    pytest.mark.skipif(os.getenv("HEALTH_TEST_WAREHOUSE") != "1", reason="Data mart Oracle richiesto"),
]


def test_warehouse_matches_operational_views(monkeypatch):
    database = Database(Settings.from_env())
    try:
        measures = "COUNT(*) n, SUM(confezioni) confezioni, SUM(costo_euro) spesa, SUM(orfana) orfane"
        expected = database.query(f"""
            SELECT TRUNC(data_erogazione, 'MM') mese, asl, principio, {measures}
            FROM hp_v_fatti_spesa GROUP BY TRUNC(data_erogazione, 'MM'), asl, principio
            ORDER BY mese, asl, principio
        """)
        actual = database.query(f"""
            SELECT mese, asl, principio, {measures}
            FROM health_dw.v_erogazioni GROUP BY mese, asl, principio ORDER BY mese, asl, principio
        """)
        assert expected and actual == expected
        assert sum(row["orfane"] for row in actual) == 8

        scope = database.query("SELECT struttura_codice FROM hp_v_piani FETCH FIRST 1 ROW ONLY")[0]
        for structure in (None, scope["struttura_codice"]):
            binds = queries.filter_binds(date(2024, 1, 1), date(2026, 9, 30), struttura=structure)
            for report in (queries.overview, queries.spending, queries.timeline):
                assert database.query(report(True), binds) == database.query(report(), binds)
            for group in ("asl", "struttura"):
                assert database.query(queries.compliance(group, True), binds) == database.query(queries.compliance(group), binds)
    finally:
        database.close()

    monkeypatch.setenv("HEALTH_USE_WAREHOUSE", "1")
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("HEALTH_COURSE_LOCAL_ANALYTICS", "1")
    with TestClient(app) as client:
        ready = client.get("/api/ready")
        assert ready.status_code == 200
        filters = client.get("/api/filtri")
        assert filters.status_code == 200
        assert filters.json()["warehouse"]["aggiornato_il"].endswith("Z")
        assert ready.json()["warehouse"] == filters.json()["warehouse"]
        for path in ("indicatori", "spesa", "andamento", "conformita"):
            assert client.get(f"/api/{path}").status_code == 200
