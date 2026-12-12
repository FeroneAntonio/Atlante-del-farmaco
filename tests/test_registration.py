from contextlib import contextmanager
from types import SimpleNamespace
import importlib

import pytest
from fastapi.testclient import TestClient

from health.main import app

portal = importlib.import_module("health.portal.router")
ORIGIN = "https://health.example.test"


@pytest.fixture
def registration(monkeypatch):
    queries = []
    writes = []
    invite = {
        "role": "reviewer", "patient_code": None, "clinician_code": None,
        "director_structure": None, "cf_lookup": None, "cf_cipher": None,
    }

    def lookup(cursor, statement, binds):
        queries.append(binds)
        return [invite] if binds["token"] == portal.digest("VALID-INVITE") else []

    @contextmanager
    def transaction():
        yield SimpleNamespace(execute=lambda sql, binds: writes.append((sql, binds)))

    monkeypatch.setenv("HEALTH_PUBLIC_ORIGIN", ORIGIN)
    monkeypatch.setattr(portal.limiter, "check", lambda *args: None)
    monkeypatch.setattr(portal, "transaction", transaction)
    monkeypatch.setattr(portal, "query", lookup)
    monkeypatch.setattr(portal, "issue_session", lambda *args: "test-csrf")
    monkeypatch.setattr(portal, "audit", lambda *args: None)
    monkeypatch.setattr(portal, "password_hash", lambda value: "test-hash")

    def submit(**fields):
        with TestClient(app, base_url=ORIGIN) as client:
            return client.post("/api/portal/register", headers={"Origin": ORIGIN}, json={
                "email": "qa@example.invalid", "display_name": "Health QA",
                "password": "Synthetic-QA-passphrase", **fields,
            })

    return submit, queries, writes


def test_blank_invite_creates_only_a_member(registration):
    submit, queries, writes = registration
    response = submit(invite="  \t ", role="admin")
    assert response.status_code == 201
    assert response.json()["role"] == "member"
    assert not queries
    assert writes[0][1]["role"] == "member"


def test_professional_interest_without_invite_creates_a_member(registration):
    submit, queries, writes = registration
    response = submit(profile="reviewer", invite=" ")
    assert response.status_code == 201
    assert response.json()["role"] == "member"
    assert not queries
    assert writes[0][1]["role"] == "member"


def test_provided_invite_must_match_selected_profile(registration):
    submit, queries, writes = registration
    assert submit(profile="director", invite="VALID-INVITE").status_code == 422
    assert not writes

    response = submit(profile="reviewer", invite="  VALID-INVITE  ")
    assert response.status_code == 201
    assert response.json()["role"] == "reviewer"
    assert writes[0][1]["role"] == "reviewer"
    assert writes[1][1]["token"] == portal.digest("VALID-INVITE")
