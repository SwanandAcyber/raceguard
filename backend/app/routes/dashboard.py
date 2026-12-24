from flask import Blueprint, jsonify
from app.models import (
    AnomalyRecord,
    Component,
    FailurePrediction,
    MaintenanceRecommendation,
    RulPrediction,
    SecurityIncident,
    SimulationSession,
    TelemetryRecord,
    Vehicle,
)
from app.security.auth import require_auth

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api")


@dashboard_bp.get("/overview")
@require_auth
def overview():
    vehicle = Vehicle.query.filter_by(code="RG-01").first()
    if not vehicle:
        return jsonify({"error": "No vehicle registered"}), 404

    components = Component.query.filter_by(vehicle_id=vehicle.id).order_by(Component.id.asc()).all()
    latest_telemetry = (
        TelemetryRecord.query.filter_by(vehicle_id=vehicle.id)
        .order_by(TelemetryRecord.recorded_at.desc(), TelemetryRecord.id.desc())
        .first()
    )
    recent_telemetry = (
        TelemetryRecord.query.filter_by(vehicle_id=vehicle.id)
        .order_by(TelemetryRecord.recorded_at.desc(), TelemetryRecord.id.desc())
        .limit(40)
        .all()
    )
    active_session = (
        SimulationSession.query.filter_by(vehicle_id=vehicle.id, is_active=True)
        .order_by(SimulationSession.started_at.desc())
        .first()
    )

    comp_payload = []
    for c in components:
        fp = (
            FailurePrediction.query.filter_by(component_id=c.id)
            .order_by(FailurePrediction.predicted_at.desc(), FailurePrediction.id.desc())
            .first()
        )
        rp = (
            RulPrediction.query.filter_by(component_id=c.id)
            .order_by(RulPrediction.predicted_at.desc(), RulPrediction.id.desc())
            .first()
        )
        comp_payload.append(
            {
                **c.to_dict(),
                "failure_probability": round(fp.failure_probability, 4) if fp else 0.0,
                "risk_class": fp.risk_class if fp else "LOW",
                "rul_hours": round(rp.rul_hours, 2) if rp else c.rated_life_hours,
                "inspection_priority": rp.inspection_priority if rp else "ROUTINE",
            }
        )

    overall_health = round(sum(c["health_score"] for c in comp_payload) / max(1, len(comp_payload)), 1)
    open_incidents = SecurityIncident.query.filter_by(status="open").count()
    open_recs = MaintenanceRecommendation.query.filter_by(status="open").count()
    recent_anomalies = AnomalyRecord.query.order_by(AnomalyRecord.detected_at.desc()).limit(6).all()
    recent_incidents = SecurityIncident.query.order_by(SecurityIncident.detected_at.desc()).limit(5).all()

    active_warnings = [c for c in comp_payload if c["risk_class"] in ("HIGH", "CRITICAL") or c["status"] in ("warning", "critical")]

    return jsonify(
        {
            "is_simulated": True,
            "data_label": "SIMULATED TELEMETRY — NOT REAL F1 DATA",
            "vehicle": vehicle.to_dict(),
            "overall_health": overall_health,
            "active_session": active_session.to_dict() if active_session else None,
            "latest_telemetry": latest_telemetry.to_dict() if latest_telemetry else None,
            "recent_telemetry": [r.to_dict() for r in reversed(recent_telemetry)],
            "components": comp_payload,
            "active_warnings": active_warnings,
            "counts": {
                "telemetry_records": TelemetryRecord.query.filter_by(vehicle_id=vehicle.id).count(),
                "open_security_incidents": open_incidents,
                "open_recommendations": open_recs,
                "anomalies": AnomalyRecord.query.filter_by(vehicle_id=vehicle.id).count(),
            },
            "recent_anomalies": [a.to_dict() for a in recent_anomalies],
            "recent_incidents": [i.to_dict() for i in recent_incidents],
        }
    )


@dashboard_bp.get("/vehicles")
@require_auth
def list_vehicles():
    return jsonify({"vehicles": [v.to_dict() for v in Vehicle.query.all()], "is_simulated": True})


@dashboard_bp.get("/components")
@require_auth
def list_components():
    return jsonify({"components": [c.to_dict() for c in Component.query.order_by(Component.id.asc()).all()]})
