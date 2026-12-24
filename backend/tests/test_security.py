"""Cybersecurity test suite for RaceGuard (local simulator & API gate only)."""

from datetime import datetime, timedelta, timezone
from app.config import TestConfig
from app.models import SecurityIncident
from app.security.hmac_verifier import sign_telemetry_envelope
from app.simulator.attack_sim import build_attack_envelope
from app.simulator.vehicle_sim import VehicleTelemetrySimulator
from .conftest import auth_headers, login_token


def _make_valid_envelope(seq: int = 1):
    sim = VehicleTelemetrySimulator(
        vehicle_code="RG-01",
        source_id=TestConfig.DEFAULT_SOURCE_ID,
        api_key=TestConfig.DEFAULT_SOURCE_API_KEY,
        hmac_secret=TestConfig.DEFAULT_SOURCE_HMAC_SECRET,
        start_seq=seq,
        seed=7,
    )
    return sim.build_signed_envelope(transport="REST")


def test_unauthorized_api_access_rejected(client):
    assert client.get("/api/overview").status_code == 401
    assert client.get("/api/security/incidents").status_code == 401
    assert client.get("/api/audit-logs").status_code == 401


def test_invalid_jwt_token_rejected(client):
    resp = client.get("/api/overview", headers={"Authorization": "Bearer totally.invalid.token"})
    assert resp.status_code == 401
    assert resp.get_json()["code"] == "INVALID_TOKEN"


def test_rbac_permission_enforcement(client):
    viewer_tok = login_token(client, "viewer", "Viewer@2026!")
    # Viewer can read overview
    assert client.get("/api/overview", headers=auth_headers(viewer_tok)).status_code == 200
    # Viewer cannot view audit logs, start simulator, or simulate attacks
    assert client.get("/api/audit-logs", headers=auth_headers(viewer_tok)).status_code == 403
    assert client.post("/api/simulator/start", headers=auth_headers(viewer_tok)).status_code == 403
    assert client.post("/api/security/simulate-attack", json={"attack_type": "invalid_signature"}, headers=auth_headers(viewer_tok)).status_code == 403

    # Security analyst can access audit logs & simulate attacks, but cannot start vehicle sim
    analyst_tok = login_token(client, "analyst", "Analyst@2026!")
    assert client.get("/api/audit-logs", headers=auth_headers(analyst_tok)).status_code == 200
    assert client.post("/api/simulator/start", headers=auth_headers(analyst_tok)).status_code == 403


def test_valid_hmac_telemetry_accepted(client):
    env = _make_valid_envelope(seq=1)
    resp = client.post("/api/telemetry/ingest", json=env)
    assert resp.status_code == 201
    assert resp.get_json()["telemetry"]["hmac_verified"] is True


def test_invalid_hmac_signature_rejected_and_logged(client, app):
    env = build_attack_envelope(
        "invalid_signature", "RG-01",
        TestConfig.DEFAULT_SOURCE_ID, TestConfig.DEFAULT_SOURCE_API_KEY,
        TestConfig.DEFAULT_SOURCE_HMAC_SECRET, last_sequence=0,
    )
    resp = client.post("/api/telemetry/ingest", json=env)
    assert resp.status_code == 401
    assert resp.get_json()["code"] == "INVALID_HMAC"
    with app.app_context():
        assert SecurityIncident.query.filter_by(incident_type="INVALID_HMAC_SIGNATURE").count() == 1


def test_tampered_telemetry_rejected(client):
    env = build_attack_envelope(
        "tampered_payload", "RG-01",
        TestConfig.DEFAULT_SOURCE_ID, TestConfig.DEFAULT_SOURCE_API_KEY,
        TestConfig.DEFAULT_SOURCE_HMAC_SECRET, last_sequence=0,
    )
    resp = client.post("/api/telemetry/ingest", json=env)
    assert resp.status_code == 401
    assert resp.get_json()["code"] == "INVALID_HMAC"


def test_replayed_timestamp_and_sequence_rejected(client):
    # Accept seq 10 first
    env1 = _make_valid_envelope(seq=10)
    assert client.post("/api/telemetry/ingest", json=env1).status_code == 201

    # Duplicate sequence
    dup = _make_valid_envelope(seq=10)
    r_dup = client.post("/api/telemetry/ingest", json=dup)
    assert r_dup.status_code == 409
    assert r_dup.get_json()["code"] == "DUPLICATE_SEQUENCE"

    # Replayed old sequence
    old_seq = _make_valid_envelope(seq=5)
    r_seq = client.post("/api/telemetry/ingest", json=old_seq)
    assert r_seq.status_code == 409
    assert r_seq.get_json()["code"] == "REPLAY_SEQUENCE"

    # Stale timestamp
    stale = _make_valid_envelope(seq=11)
    stale["timestamp"] = (datetime.now(timezone.utc) - timedelta(minutes=20)).isoformat().replace("+00:00", "Z")
    stale["signature"] = sign_telemetry_envelope(stale, TestConfig.DEFAULT_SOURCE_HMAC_SECRET)
    r_stale = client.post("/api/telemetry/ingest", json=stale)
    assert r_stale.status_code == 409
    assert r_stale.get_json()["code"] == "REPLAY_TIMESTAMP"


def test_unauthorized_source_and_malformed_input_rejected(client):
    unauth = build_attack_envelope(
        "unauthorized_source", "RG-01",
        TestConfig.DEFAULT_SOURCE_ID, TestConfig.DEFAULT_SOURCE_API_KEY,
        TestConfig.DEFAULT_SOURCE_HMAC_SECRET, last_sequence=0,
    )
    assert client.post("/api/telemetry/ingest", json=unauth).status_code == 401

    malformed = build_attack_envelope(
        "malformed_payload", "RG-01",
        TestConfig.DEFAULT_SOURCE_ID, TestConfig.DEFAULT_SOURCE_API_KEY,
        TestConfig.DEFAULT_SOURCE_HMAC_SECRET, last_sequence=0,
    )
    resp = client.post("/api/telemetry/ingest", json=malformed)
    assert resp.status_code == 400
    assert resp.get_json()["code"] == "MALFORMED_PAYLOAD"


def test_sensor_spoofing_classified_as_cyber_suspected(client):
    spoof = build_attack_envelope(
        "sensor_spoofing", "RG-01",
        TestConfig.DEFAULT_SOURCE_ID, TestConfig.DEFAULT_SOURCE_API_KEY,
        TestConfig.DEFAULT_SOURCE_HMAC_SECRET, last_sequence=0,
    )
    resp = client.post("/api/telemetry/ingest", json=spoof)
    assert resp.status_code == 201
    anomaly = resp.get_json()["anomaly"]
    assert anomaly is not None
    assert anomaly["classification"] == "CYBER_SUSPECTED"


def test_rate_limiting_enforced(client):
    # TestConfig INGEST_RATE_LIMIT_REQUESTS = 15
    statuses = []
    for i in range(1, 20):
        env = _make_valid_envelope(seq=i)
        statuses.append(client.post("/api/telemetry/ingest", json=env).status_code)
    assert 429 in statuses
