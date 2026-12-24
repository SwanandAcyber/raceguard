from flask import Blueprint, current_app, jsonify, request
from app.models import SimulationSession, TelemetryRecord, TelemetrySource
from app.security.auth import get_current_user, require_auth, require_roles
from app.security.audit import log_audit
from app.security.engine import record_security_incident
from app.security.rate_limiter import rate_limiter
from app.services.ingestion import ingest_telemetry_envelope
from app.simulator.runner import simulator_runner
from app.simulator.vehicle_sim import SCENARIOS, TRACK_CONDITIONS

telemetry_bp = Blueprint("telemetry", __name__, url_prefix="/api")


def _check_ingest_rate_limit():
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "127.0.0.1")
    limit = current_app.config.get("INGEST_RATE_LIMIT_REQUESTS", 240)
    window = current_app.config.get("RATE_LIMIT_WINDOW_SECONDS", 60)
    allowed, remaining, reset_in = rate_limiter.check(f"ingest:{ip}", limit, window)
    if not allowed:
        record_security_incident(
            incident_type="RATE_LIMIT_EXCEEDED",
            severity="HIGH",
            description=f"Ingestion rate limit exceeded from IP {ip} ({limit}/{window}s).",
            source_identifier="rate_limiter",
            source_ip=ip,
            transport_protocol="REST",
            evidence={"limit": limit, "window_seconds": window},
        )
    return allowed, remaining, reset_in, limit


@telemetry_bp.post("/telemetry/ingest")
def ingest_single():
    allowed, remaining, reset_in, limit = _check_ingest_rate_limit()
    if not allowed:
        resp = jsonify({"error": "Rate limit exceeded", "code": "RATE_LIMITED"})
        resp.headers["Retry-After"] = str(reset_in)
        resp.headers["X-RateLimit-Limit"] = str(limit)
        resp.headers["X-RateLimit-Remaining"] = "0"
        return resp, 429

    envelope = request.get_json(silent=True)
    if envelope is None:
        return jsonify({"error": "Invalid JSON body", "code": "INVALID_JSON"}), 400

    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "127.0.0.1")
    ok, code, result = ingest_telemetry_envelope(envelope, source_ip=ip, transport_protocol="REST", run_inference=True)
    resp = jsonify(result)
    resp.headers["X-RateLimit-Limit"] = str(limit)
    resp.headers["X-RateLimit-Remaining"] = str(remaining)
    return resp, code


@telemetry_bp.post("/telemetry/ingest/batch")
def ingest_batch():
    allowed, remaining, reset_in, limit = _check_ingest_rate_limit()
    if not allowed:
        return jsonify({"error": "Rate limit exceeded", "code": "RATE_LIMITED"}), 429

    body = request.get_json(silent=True) or {}
    items = body.get("records")
    if not isinstance(items, list) or not items:
        return jsonify({"error": "Body must contain a non-empty 'records' array"}), 400
    if len(items) > 100:
        return jsonify({"error": "Maximum batch size is 100 records"}), 400

    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "127.0.0.1")
    accepted, rejected = 0, 0
    results = []
    for idx, env in enumerate(items):
        # Run full ML inference on final frame of batch for high throughput
        ok, status_code, res = ingest_telemetry_envelope(
            env,
            source_ip=ip,
            transport_protocol="REST_BATCH",
            run_inference=(idx == len(items) - 1),
        )
        if ok:
            accepted += 1
        else:
            rejected += 1
            results.append({"index": idx, "status_code": status_code, "error": res.get("error"), "code": res.get("code")})

    return jsonify({"accepted": accepted, "rejected": rejected, "errors": results}), (201 if accepted > 0 else 400)


@telemetry_bp.get("/telemetry/history")
@require_auth
def telemetry_history():
    limit = min(300, max(10, int(request.args.get("limit", 80))))
    session_id = request.args.get("session_id", type=int)
    query = TelemetryRecord.query
    if session_id:
        query = query.filter_by(session_id=session_id)
    rows = query.order_by(TelemetryRecord.recorded_at.desc(), TelemetryRecord.id.desc()).limit(limit).all()
    return jsonify({"records": [r.to_dict() for r in reversed(rows)], "is_simulated": True})


@telemetry_bp.get("/telemetry/sessions")
@require_auth
def list_sessions():
    rows = SimulationSession.query.order_by(SimulationSession.started_at.desc()).limit(25).all()
    return jsonify({"sessions": [s.to_dict() for s in rows], "is_simulated": True})


@telemetry_bp.get("/telemetry/sources")
@require_roles("admin", "race_engineer", "security_analyst")
def list_sources():
    sources = TelemetrySource.query.order_by(TelemetrySource.id.asc()).all()
    return jsonify({"sources": [s.to_dict() for s in sources]})


@telemetry_bp.get("/simulator/status")
@require_auth
def simulator_status():
    return jsonify(
        {
            **simulator_runner.get_status(current_app._get_current_object()),
            "available_scenarios": SCENARIOS,
            "available_track_conditions": list(TRACK_CONDITIONS.keys()),
        }
    )


@telemetry_bp.post("/simulator/start")
@require_roles("admin", "race_engineer")
def simulator_start():
    status = simulator_runner.start(current_app._get_current_object())
    log_audit("simulator_started", "/api/simulator/start", "success", user=get_current_user(), details=status)
    return jsonify(status)


@telemetry_bp.post("/simulator/stop")
@require_roles("admin", "race_engineer")
def simulator_stop():
    status = simulator_runner.stop(current_app._get_current_object())
    log_audit("simulator_stopped", "/api/simulator/stop", "success", user=get_current_user())
    return jsonify(status)


@telemetry_bp.post("/simulator/configure")
@require_roles("admin", "race_engineer")
def simulator_configure():
    params = request.get_json(silent=True) or {}
    status = simulator_runner.configure(current_app._get_current_object(), params)
    log_audit("simulator_configured", "/api/simulator/configure", "success", user=get_current_user(), details=params)
    return jsonify(status)


@telemetry_bp.post("/simulator/step")
@require_roles("admin", "race_engineer")
def simulator_step():
    res = simulator_runner.emit_one(current_app._get_current_object())
    return jsonify(res), (201 if res["ok"] else res["status_code"])
