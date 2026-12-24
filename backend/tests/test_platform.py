"""Functional & integration tests for ML, RUL, Digital Twin, RAG Assistant, and PDF reports."""

from .conftest import auth_headers, login_token


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.get_json()["data_source"] == "SIMULATED_SYNTHETIC"


def test_simulator_step_and_overview(client):
    tok = login_token(client, "engineer", "Engineer@2026!")
    step = client.post("/api/simulator/step", headers=auth_headers(tok))
    assert step.status_code == 201
    assert step.get_json()["ok"] is True

    ov = client.get("/api/overview", headers=auth_headers(tok))
    assert ov.status_code == 200
    body = ov.get_json()
    assert body["is_simulated"] is True
    assert len(body["components"]) == 5


def test_maintenance_and_rul_endpoints(client):
    tok = login_token(client, "engineer", "Engineer@2026!")
    client.post("/api/simulator/step", headers=auth_headers(tok))

    maint = client.get("/api/maintenance/summary", headers=auth_headers(tok))
    assert maint.status_code == 200
    assert maint.get_json()["validation_status"] == "SYNTHETIC_DEMONSTRATION"

    rul = client.get("/api/rul/predictions", headers=auth_headers(tok))
    assert rul.status_code == 200
    assert len(rul.get_json()["predictions"]) == 5


def test_digital_twin_comparison(client):
    tok = login_token(client, "engineer", "Engineer@2026!")
    resp = client.post(
        "/api/digital-twin/simulate",
        json={"deltas": {"engine_temp_delta": 22, "oil_pressure_delta": -1.8, "vibration_delta": 2.5}},
        headers=auth_headers(tok),
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["overall_health"]["simulated"] <= body["overall_health"]["baseline"]
    assert len(body["subsystem_comparison"]) == 5


def test_rag_assistant_grounded_citations(client):
    tok = login_token(client, "viewer", "Viewer@2026!")
    eng_tok = login_token(client, "engineer", "Engineer@2026!")
    client.post("/api/simulator/step", headers=auth_headers(eng_tok))

    resp = client.post(
        "/api/assistant/ask",
        json={"question": "Which component currently has the highest risk and is it mechanical or cyber?"},
        headers=auth_headers(tok),
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert "answer" in body and len(body["answer"]) > 40
    assert len(body["citations"]) >= 1
    assert "synthetic" in body["answer"].lower() or "simulated" in body["answer"].lower()


def test_pdf_reports_export(client):
    tok = login_token(client, "viewer", "Viewer@2026!")
    for rtype in ("executive", "security", "ml"):
        resp = client.get(f"/api/reports/pdf/{rtype}", headers=auth_headers(tok))
        assert resp.status_code == 200
        assert resp.mimetype == "application/pdf"
        assert resp.data[:4] == b"%PDF"
