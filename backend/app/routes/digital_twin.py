from flask import Blueprint, jsonify, request
from app.models import TelemetryRecord
from app.security.auth import require_auth
from app.services.digital_twin import DEFAULT_BASELINE, PRESET_SCENARIOS, run_twin_simulation

twin_bp = Blueprint("digital_twin", __name__, url_prefix="/api/digital-twin")


def _latest_baseline() -> dict:
    rec = TelemetryRecord.query.order_by(TelemetryRecord.recorded_at.desc(), TelemetryRecord.id.desc()).first()
    if not rec:
        return dict(DEFAULT_BASELINE)
    d = rec.to_dict()
    return {k: d[k] for k in DEFAULT_BASELINE.keys()}


@twin_bp.get("/baseline")
@require_auth
def get_baseline():
    return jsonify(
        {
            "baseline": _latest_baseline(),
            "presets": PRESET_SCENARIOS,
            "disclaimer": "Simplified software digital twin model — NOT a physically validated Formula 1 vehicle simulation.",
        }
    )


@twin_bp.post("/simulate")
@require_auth
def simulate_twin():
    data = request.get_json(silent=True) or {}
    deltas = data.get("deltas") if isinstance(data.get("deltas"), dict) else data
    baseline = data.get("baseline") if isinstance(data.get("baseline"), dict) else _latest_baseline()
    result = run_twin_simulation(baseline=baseline, deltas=deltas)
    return jsonify(result)
