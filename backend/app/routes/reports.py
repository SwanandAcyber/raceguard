from flask import Blueprint, jsonify, send_file
from app.ml.inference import model_registry
from app.models import (
    AnomalyRecord,
    Component,
    MaintenanceRecommendation,
    SecurityIncident,
    TelemetryRecord,
)
from app.security.auth import get_current_user, require_auth
from app.security.audit import log_audit
from app.services.reporting import generate_pdf_report

reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@reports_bp.get("/summary")
@require_auth
def reports_summary():
    return jsonify(
        {
            "available_reports": [
                {
                    "type": "executive",
                    "title": "Executive Vehicle Reliability Report",
                    "description": "Overall component health, telemetry snapshot, failure risk, RUL, recommendations, security posture, and ML benchmarks.",
                },
                {
                    "type": "security",
                    "title": "Cybersecurity Incident & Anomaly Report",
                    "description": "HMAC failures, replay/duplicate rejections, physical vs. cyber classification summary, and local testing evidence.",
                },
                {
                    "type": "ml",
                    "title": "ML & RUL Model Evaluation Report",
                    "description": "Classifier benchmarks (RF, XGBoost, GBDT), RUL comparison (Ridge, RF, XGBoost, PyTorch LSTM), and synthetic data disclaimers.",
                },
            ],
            "metrics_snapshot": {
                "telemetry_records": TelemetryRecord.query.count(),
                "components": Component.query.count(),
                "open_recommendations": MaintenanceRecommendation.query.filter_by(status="open").count(),
                "security_incidents": SecurityIncident.query.count(),
                "anomaly_records": AnomalyRecord.query.count(),
                "ml_models_loaded": model_registry.is_loaded,
            },
        }
    )


@reports_bp.get("/pdf/<string:report_type>")
@require_auth
def download_pdf(report_type: str):
    if report_type not in ("executive", "security", "ml"):
        return jsonify({"error": "Invalid report type. Choose executive, security, or ml."}), 400
    pdf_buffer, filename = generate_pdf_report(report_type)
    log_audit(
        "pdf_report_exported",
        f"/api/reports/pdf/{report_type}",
        "success",
        user=get_current_user(),
        details={"filename": filename},
    )
    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )
