from fastapi.testclient import TestClient

from health.main import app, get_database


class RecordingDatabase:
    def __init__(self):
        self.calls = []

    def query(self, sql, binds=None):
        self.calls.append((sql, binds))
        return [{"test": 1}]


def test_health_and_static_page_work_without_oracle():
    with TestClient(app) as client:
        assert client.get("/api/health").json()["status"] == "ok"
        page = client.get("/")
        assert page.status_code == 200
        assert 'id="project-query"' in page.text
        assert 'id="filters"' in client.get('/analisi').text
        assert 'href="/schema-er"' in page.text
        diagram = client.get("/schema-er")
        assert diagram.status_code == 200
        assert diagram.text.count('class="er-relation"') == 28
        svg = client.get("/static/schema-er.svg")
        assert svg.headers["content-type"] == "image/svg+xml"
        assert svg.text.count('class="cardinality"') == 57
        assert "Content-Security-Policy" in page.headers
        assert client.get("/static/app.js").status_code == 200


def test_errors_never_look_like_real_zero_values(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("HEALTH_COURSE_LOCAL_ANALYTICS", "1")
    class Offline:
        def query(self, *args):
            raise RuntimeError("simulated connection failure")
    app.dependency_overrides[get_database] = Offline
    try:
        with TestClient(app) as client:
            response = client.get("/api/indicatori")
            assert response.status_code == 503
            assert "spesa_euro" not in response.json()
    finally:
        app.dependency_overrides.clear()


def test_sql_injection_is_bound_and_wildcards_are_escaped():
    db = RecordingDatabase()
    app.dependency_overrides[get_database] = lambda: db
    try:
        with TestClient(app) as client:
            payload = "' OR 1=1 --%_"
            response = client.get("/api/autorizzazioni", params={"principio": payload})
            assert response.status_code == 200
            sql, binds = db.calls[-1]
            assert payload not in sql
            assert "ESCAPE '!'" in sql
            assert binds["principio"] == "%' or 1=1 --!%!_%"
    finally:
        app.dependency_overrides.clear()


def test_invalid_filters_are_rejected_before_accessing_database(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("HEALTH_COURSE_LOCAL_ANALYTICS", "1")
    db = RecordingDatabase()
    app.dependency_overrides[get_database] = lambda: db
    try:
        with TestClient(app) as client:
            assert client.get("/api/indicatori?dal=2026-10-01&al=2026-09-30").status_code == 422
            assert client.get("/api/pazienti-spesa?gruppo=DROP_TABLE").status_code == 422
            assert client.get("/api/autorizzazioni?limit=100000").status_code == 422
            assert client.get("/api/recepimenti?dal=2026-10-01&al=2026-09-30").status_code == 422
            assert not db.calls
    finally:
        app.dependency_overrides.clear()
