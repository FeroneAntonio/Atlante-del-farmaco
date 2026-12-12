import pytest
from fastapi.testclient import TestClient

from health.main import PUBLIC_API_PATHS, app
from health.portal import router as portal
from health.portal.security import RateLimiter


ORIGIN = "https://health.example.test"


def test_invalid_login_never_returns_submitted_values():
    with TestClient(app) as client:
        response = client.post(
            "/api/portal/login",
            json={"identifier": "x", "password": "password-sintetica", "code": ["codice-sintetico"]},
        )
    assert response.status_code == 422
    assert response.headers["cache-control"] == "no-store"
    assert "password-sintetica" not in response.text
    assert "codice-sintetico" not in response.text


def test_public_spec_excludes_reserved_routes_and_models():
    with TestClient(app) as client:
        spec = client.get("/openapi.json").json()
        assert set(spec["paths"]) == PUBLIC_API_PATHS
        assert "Login" not in spec.get("components", {}).get("schemas", {})
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404


@pytest.mark.parametrize(("vary_account", "limit"), [(False, 8), (True, 20)])
def test_login_rate_limits(monkeypatch, vary_account, limit):
    monkeypatch.setenv("HEALTH_PUBLIC_ORIGIN", ORIGIN)
    monkeypatch.setattr(portal, "limiter", RateLimiter())
    monkeypatch.setattr(portal.portal_db, "query", lambda *_: [])
    monkeypatch.setattr(portal, "password_matches", lambda *_: False)
    with TestClient(app, base_url=ORIGIN) as client:
        def login(attempt):
            identifier = f"utente-{attempt if vary_account else 0}@example.invalid"
            return client.post(
                "/api/portal/login", headers={"Origin": ORIGIN},
                json={"identifier": identifier, "password": "prova"},
            )

        assert all(login(attempt).status_code == 401 for attempt in range(limit))
        denied = login(limit)
    assert denied.status_code == 429
    assert denied.headers["retry-after"] == "900"
