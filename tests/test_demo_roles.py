import pytest
from fastapi import HTTPException

from health.portal import access
from health.portal.router import demo_allows


def test_demo_access_stays_within_the_assigned_functions():
    patient = {"id": "test-patient", "role": "patient"}
    assert demo_allows(patient, "GET", "/api/portal/clinical/test-patient")
    assert not demo_allows(patient, "GET", "/api/portal/clinical/other")
    assert not demo_allows(patient, "POST", "/api/portal/documents")

    pharmacist = {"id": "test-pharmacist", "role": "pharmacist"}
    assert demo_allows(pharmacist, "GET", "/api/portal/sources/12/pages/1/ocr")
    assert not demo_allows(pharmacist, "POST", "/api/portal/reviews")

    doctor = {"id": "test-doctor", "role": "clinician"}
    assert not demo_allows(doctor, "POST", "/api/portal/emergencies")
    assert not demo_allows(doctor, "GET", "/api/portal/clinical/test-patient")

    director = {"id": "test-director", "role": "director"}
    assert demo_allows(director, "GET", "/api/spesa")
    assert not demo_allows(director, "POST", "/api/analyst/execute")

    admin_demo = {"id": "test-admin-demo", "role": "system_demo"}
    assert demo_allows(admin_demo, "GET", "/api/portal/me")
    assert demo_allows(admin_demo, "POST", "/api/portal/logout")
    assert not demo_allows(admin_demo, "POST", "/api/portal/invites")
    assert not demo_allows(admin_demo, "GET", "/api/analisi/accesso")


def test_demo_director_dashboard_without_mfa_is_scoped(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    account = {"role": "director", "demo_mode": 1, "director_structure": "demo", "factor_level": 1}
    monkeypatch.setattr(access, "current_account", lambda request: account)

    assert access.analytics_scope(None) == "demo"
    with pytest.raises(HTTPException, match="fuori dal tuo perimetro"):
        access.scoped_structure("demo", "altra")
    with pytest.raises(HTTPException, match="due fattori"):
        access.reporting_scope(account)

    account["demo_mode"] = 0
    with pytest.raises(HTTPException, match="due fattori"):
        access.analytics_scope(None)
