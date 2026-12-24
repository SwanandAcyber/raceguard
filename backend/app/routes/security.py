from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import func
from app.extensions import db
from app.models import AnomalyRecord, AuditLog, SecurityIncident, TelemetrySource, Vehicle
from app.security.auth import get_current_user, require_auth, require_roles
from app.security.audit import log_audit
from app.services.ingestion import ingest_telemetry_envelope
from app.simulator.attack_sim import ATTACK_TYPES, build_attack_envelope

security_bp = Blueprint("security", __name__, url_prefix="/api")


@security_bp.get("/security/overview")
@require_auth
def security_overview():
    total_incidents = SecurityIncident.query.count()
    open_incidents = SecurityIncident.query.filter_by(status="open").count()
    critical_incidents = SecurityIncident.query.filter_by(severity="CRITICAL").count()

    by_type = dict(
        db.session.query(SecurityIncident.incident_type, func.count(SecurityIncident.id))
        .group_by(SecurityIncident.incident_type)
        .all()
    )
    by_class = dict(
        db.session.query(AnomalyRecord.classification, func.count(AnomalyRecord.id))
        .group_by(AnomalyRecord.classification)
        .all()
    )
    return jsonify(
        {
            "totals": {
                "incidents": total_incidents,
                "open_incidents": open_incidents,
                "critical_incidents": critical_incidents,
                "physical_anomalies": int(by_class.get("PHYSICAL_ANOMALY", 0)),
                "cyber_suspected_anomalies": int(by_class.get("CYBER_SUSPECTED", 0)),
                "sensor_faults": int(by_class.get("SENSOR_FAULT", 0)),
            },
            "incidents_by_type": by_type,
            "anomalies_by_classification": by_class,
            "attack_scenarios": ATTACK_TYPES,
        }
    )


@security_bp.get("/security/incidents")
@require_auth
def list_incidents():
    severity = request.args.get("severity")
    inc_type = request.args.get("type")
    limit = min(200, max(10, int(request.args.get("limit", 60))))
    q = SecurityIncident.query
    if severity:
        q = q.filter_by(severity=severity.upper())
    if inc_type:
        q = q.filter_by(incident_type=inc_type.upper())
    rows = q.order_by(SecurityIncident.detected_at.desc(), SecurityIncident.id.desc()).limit(limit).all()
    return jsonify({"incidents": [r.to_dict() for r in rows]})


@security_bp.patch("/security/incidents/<int:inc_id>")
@require_roles("admin", "security_analyst")
def update_incident(inc_id: int):
    inc = db.session.get(SecurityIncident, inc_id)
    if not inc:
        return jsonify({"error": "Incident not found"}), 404
    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status", "")).lower()
    if new_status not in ("open", "investigating", "mitigated", "resolved"):
        return jsonify({"error": "Invalid incident status"}), 400
    inc.status = new_status
    db.session.commit()
    log_audit(
        "security_incident_triaged",
        f"/api/security/incidents/{inc_id}",
        "success",
        user=get_current_user(),
        details={"new_status": new_status},
    )
    return jsonify({"incident": inc.to_dict()})


@security_bp.get("/security/anomalies")
@require_auth
def list_anomalies():
    classification = request.args.get("classification")
    limit = min(200, max(10, int(request.args.get("limit", 60))))
    q = AnomalyRecord.query
    if classification:
        q = q.filter_by(classification=classification.upper())
    rows = q.order_by(AnomalyRecord.detected_at.desc(), AnomalyRecord.id.desc()).limit(limit).all()
    return jsonify({"anomalies": [r.to_dict() for r in rows]})


@security_bp.post("/security/simulate-attack")
@require_roles("admin", "security_analyst", "race_engineer")
def simulate_attack():
    data = request.get_json(silent=True) or {}
    attack_type = str(data.get("attack_type", "invalid_signature")).strip()

    vehicle = Vehicle.query.filter_by(code="RG-01").first()
    source = TelemetrySource.query.filter_by(source_id=current_app.config["DEFAULT_SOURCE_ID"]).first()
    if not vehicle or not source:
        return jsonify({"error": "Simulation target not seeded"}), 500

    try:
        envelope = build_attack_envelope(
            attack_type=attack_type,
            vehicle_code=vehicle.code,
            source_id=source.source_id,
            api_key=current_app.config["DEFAULT_SOURCE_API_KEY"],
            hmac_secret=source.hmac_secret,
            last_sequence=source.last_sequence_number,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    ok, status_code, result = ingest_telemetry_envelope(
        envelope,
        source_ip="127.0.0.1",
        transport_protocol="ATTACK_SIM",
        run_inference=True,
    )
    log_audit(
        "local_attack_simulated",
        "/api/security/simulate-attack",
        "detected" if (not ok or result.get("anomaly")) else "accepted",
        user=get_current_user(),
        details={"attack_type": attack_type, "ingestion_status": status_code},
    )
    return jsonify(
        {
            "attack_type": attack_type,
            "blocked_at_gate": not ok,
            "detected_as_anomaly": bool(result.get("anomaly")),
            "ingestion_status_code": status_code,
            "result": result,
            "note": "Safe local simulation only. No external infrastructure targeted.",
        }
    )


@security_bp.get("/audit-logs")
@require_roles("admin", "security_analyst")
def audit_logs():
    limit = min(200, max(10, int(request.args.get("limit", 80))))
    rows = AuditLog.query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()
    return jsonify({"audit_logs": [r.to_dict() for r in rows]})
