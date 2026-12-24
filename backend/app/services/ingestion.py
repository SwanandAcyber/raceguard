"""Unified Secure Telemetry Ingestion Service.

Used identically by BOTH:
  - REST API (/api/telemetry/ingest and /api/telemetry/ingest/batch)
  - MQTT Consumer (raceguard/telemetry/#)

Pipeline stages:
  1. Schema & numeric validation (rejects malformed payloads)
  2. Source authentication & authorization check (API key + active status)
  3. Timestamp freshness validation (defeats stale replay)
  4. Sequence monotonicity check (defeats duplicates & replays)
  5. Constant-time HMAC-SHA256 verification (defeats tampering/forgery)
  6. Persistence of accepted telemetry records
  7. Real-time Cybersecurity Engine (Isolation Forest + Physics vs Cyber triage)
  8. Real-time Predictive Maintenance & RUL inference + recommendation refresh
  9. WebSocket live broadcast to connected engineering dashboards
"""

import math
from datetime import datetime, timezone
from flask import current_app
from werkzeug.security import check_password_hash

from app.extensions import db, socketio
from app.models import (
    Component,
    ComponentHealthRecord,
    FailurePrediction,
    MaintenanceRecommendation,
    RulPrediction,
    SimulationSession,
    TelemetryRecord,
    TelemetrySource,
    Vehicle,
)
from app.security.hmac_verifier import (
    compute_payload_hash,
    validate_timestamp_window,
    verify_hmac_signature,
)
from app.security.engine import analyze_telemetry_sample, record_security_incident

REQUIRED_SENSORS = [
    "engine_temp",
    "oil_pressure",
    "coolant_temp",
    "rpm",
    "vehicle_speed",
    "vibration",
    "brake_temp",
    "hydraulic_pressure",
    "battery_voltage",
    "operating_hours",
]


def _validate_envelope_schema(envelope: dict) -> tuple[bool, str | None, dict | None]:
    if not isinstance(envelope, dict):
        return False, "Envelope must be a JSON object", None

    for key in ("vehicle_code", "source_id", "sequence_number", "timestamp", "telemetry"):
        if key not in envelope or envelope[key] is None:
            return False, f"Missing required envelope field: {key}", None

    seq = envelope.get("sequence_number")
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
        return False, "sequence_number must be a non-negative integer", None

    telemetry = envelope.get("telemetry")
    if not isinstance(telemetry, dict):
        return False, "telemetry field must be an object", None

    cleaned = {}
    for sensor in REQUIRED_SENSORS:
        val = telemetry.get(sensor)
        if val is None or isinstance(val, bool):
            return False, f"Missing or invalid sensor value: {sensor}", None
        try:
            fval = float(val)
        except (TypeError, ValueError):
            return False, f"Non-numeric sensor value for {sensor}", None
        if not math.isfinite(fval):
            return False, f"Non-finite sensor value for {sensor}", None
        cleaned[sensor] = fval

    return True, None, cleaned


def _emit_ws(event: str, payload: dict):
    try:
        socketio.emit(event, payload)
    except Exception:
        pass


def _upsert_maintenance_recommendation(
    vehicle: Vehicle,
    component: Component,
    fail_prob: float,
    rul_hours: float,
    risk_class: str,
    telemetry_id: int,
    top_features: list,
):
    if risk_class not in ("HIGH", "CRITICAL") and rul_hours > 25.0:
        return

    priority = "CRITICAL" if (risk_class == "CRITICAL" or rul_hours <= 12.0) else "HIGH"
    existing = MaintenanceRecommendation.query.filter_by(
        vehicle_id=vehicle.id,
        component_id=component.id,
        status="open",
    ).first()

    feat_summary = ", ".join(
        f"{f['feature']} ({f['value']})" for f in top_features[:3] if isinstance(f, dict)
    )
    title = f"Inspect {component.name} — {priority} synthetic risk"
    rationale = (
        f"Simulated predictive model estimates {fail_prob * 100:.1f}% failure risk "
        f"and {rul_hours:.1f}h estimated RUL. Key telemetry drivers: {feat_summary or 'degradation trend'}. "
        f"NOTE: Model prediction on synthetic data, not a confirmed mechanical failure."
    )
    refs = {
        "telemetry_record_id": telemetry_id,
        "failure_probability": round(fail_prob, 4),
        "rul_hours": round(rul_hours, 2),
        "is_synthetic_demo": True,
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }

    if existing:
        existing.priority = priority
        existing.title = title
        existing.rationale = rationale
        existing.evidence_refs_json = refs
    else:
        db.session.add(
            MaintenanceRecommendation(
                vehicle_id=vehicle.id,
                component_id=component.id,
                priority=priority,
                title=title,
                rationale=rationale,
                evidence_refs_json=refs,
                status="open",
            )
        )


def ingest_telemetry_envelope(
    envelope: dict,
    source_ip: str = "127.0.0.1",
    transport_protocol: str | None = None,
    run_inference: bool = True,
) -> tuple[bool, int, dict]:
    """Validate, authenticate, verify, persist, and analyze one telemetry envelope."""
    proto = (transport_protocol or str(envelope.get("transport_protocol", "REST"))).upper()[:16]
    digest = compute_payload_hash(envelope if isinstance(envelope, dict) else {"raw": str(envelope)})
    src_identifier = str(envelope.get("source_id", "unknown")) if isinstance(envelope, dict) else "unknown"
    seq_num = envelope.get("sequence_number") if isinstance(envelope, dict) and isinstance(envelope.get("sequence_number"), int) else None

    # 1. Schema validation
    ok, err_msg, cleaned_telemetry = _validate_envelope_schema(envelope)
    if not ok:
        inc = record_security_incident(
            incident_type="MALFORMED_PAYLOAD",
            severity="MEDIUM",
            description=f"Rejected malformed telemetry payload: {err_msg}",
            source_identifier=src_identifier,
            source_ip=source_ip,
            transport_protocol=proto,
            sequence_number=seq_num,
            payload_digest=digest,
            evidence={"validation_error": err_msg},
        )
        _emit_ws("security_alert", inc.to_dict())
        return False, 400, {"error": err_msg, "code": "MALFORMED_PAYLOAD", "incident_id": inc.id}

    vehicle_code = str(envelope["vehicle_code"]).strip()
    vehicle = Vehicle.query.filter_by(code=vehicle_code).first()
    if not vehicle:
        inc = record_security_incident(
            incident_type="UNKNOWN_VEHICLE",
            severity="HIGH",
            description=f"Rejected telemetry targeting unknown vehicle code '{vehicle_code}'.",
            source_identifier=src_identifier,
            source_ip=source_ip,
            transport_protocol=proto,
            sequence_number=seq_num,
            payload_digest=digest,
        )
        _emit_ws("security_alert", inc.to_dict())
        return False, 404, {"error": "Unknown vehicle code", "code": "UNKNOWN_VEHICLE", "incident_id": inc.id}

    # 2. Source authentication & authorization
    source = TelemetrySource.query.filter_by(source_id=src_identifier).first()
    if not source or not source.is_authorized or source.vehicle_id != vehicle.id:
        inc = record_security_incident(
            incident_type="UNAUTHORIZED_SOURCE",
            severity="CRITICAL",
            description=f"Unauthorized or unknown telemetry source '{src_identifier}' attempted ingestion for {vehicle_code}.",
            source_identifier=src_identifier,
            vehicle_id=vehicle.id,
            source_ip=source_ip,
            transport_protocol=proto,
            sequence_number=seq_num,
            payload_digest=digest,
        )
        _emit_ws("security_alert", inc.to_dict())
        return False, 401, {"error": "Unauthorized telemetry source", "code": "UNAUTHORIZED_SOURCE", "incident_id": inc.id}

    provided_api_key = envelope.get("api_key")
    if provided_api_key and not check_password_hash(source.api_key_hash, str(provided_api_key)):
        inc = record_security_incident(
            incident_type="INVALID_SOURCE_API_KEY",
            severity="CRITICAL",
            description=f"Source '{src_identifier}' supplied an invalid API key.",
            source_identifier=src_identifier,
            vehicle_id=vehicle.id,
            source_id=source.id,
            source_ip=source_ip,
            transport_protocol=proto,
            sequence_number=seq_num,
            payload_digest=digest,
        )
        _emit_ws("security_alert", inc.to_dict())
        return False, 401, {"error": "Invalid source API key", "code": "INVALID_SOURCE_API_KEY", "incident_id": inc.id}

    # 3. Timestamp freshness validation
    max_skew = current_app.config.get("HMAC_MAX_SKEW_SECONDS", 120)
    ts_ok, parsed_ts, skew_s = validate_timestamp_window(str(envelope["timestamp"]), max_skew_seconds=max_skew)
    if not ts_ok or parsed_ts is None:
        inc = record_security_incident(
            incident_type="REPLAY_ATTACK" if parsed_ts else "INVALID_TIMESTAMP",
            severity="HIGH",
            description=(
                f"Rejected stale/future telemetry timestamp from '{src_identifier}' "
                f"(skew={skew_s:.1f}s > limit={max_skew}s)."
                if parsed_ts
                else f"Rejected unparseable timestamp '{envelope['timestamp']}'."
            ),
            source_identifier=src_identifier,
            vehicle_id=vehicle.id,
            source_id=source.id,
            source_ip=source_ip,
            transport_protocol=proto,
            sequence_number=seq_num,
            payload_digest=digest,
            evidence={"timestamp": envelope["timestamp"], "skew_seconds": round(skew_s, 2), "max_skew": max_skew},
        )
        _emit_ws("security_alert", inc.to_dict())
        return False, 409, {"error": "Timestamp outside replay protection window", "code": "REPLAY_TIMESTAMP", "incident_id": inc.id}

    # 4. Duplicate & replay sequence number check
    if seq_num == source.last_sequence_number and source.last_sequence_number > 0:
        inc = record_security_incident(
            incident_type="DUPLICATE_SEQUENCE",
            severity="MEDIUM",
            description=f"Duplicate sequence number {seq_num} received from '{src_identifier}'.",
            source_identifier=src_identifier,
            vehicle_id=vehicle.id,
            source_id=source.id,
            source_ip=source_ip,
            transport_protocol=proto,
            sequence_number=seq_num,
            payload_digest=digest,
            evidence={"sequence_number": seq_num, "last_sequence_number": source.last_sequence_number},
        )
        _emit_ws("security_alert", inc.to_dict())
        return False, 409, {"error": "Duplicate sequence number detected", "code": "DUPLICATE_SEQUENCE", "incident_id": inc.id}

    if seq_num < source.last_sequence_number:
        inc = record_security_incident(
            incident_type="REPLAY_ATTACK",
            severity="HIGH",
            description=f"Out-of-order replayed sequence {seq_num} < last accepted {source.last_sequence_number} from '{src_identifier}'.",
            source_identifier=src_identifier,
            vehicle_id=vehicle.id,
            source_id=source.id,
            source_ip=source_ip,
            transport_protocol=proto,
            sequence_number=seq_num,
            payload_digest=digest,
            evidence={"sequence_number": seq_num, "last_sequence_number": source.last_sequence_number},
        )
        _emit_ws("security_alert", inc.to_dict())
        return False, 409, {"error": "Replayed sequence number detected", "code": "REPLAY_SEQUENCE", "incident_id": inc.id}

    # 5. Constant-time HMAC-SHA256 verification
    signature = str(envelope.get("signature", ""))
    if not verify_hmac_signature(envelope, source.hmac_secret, signature):
        inc = record_security_incident(
            incident_type="INVALID_HMAC_SIGNATURE",
            severity="CRITICAL",
            description=f"HMAC-SHA256 verification failed for '{src_identifier}' seq={seq_num}. Possible packet tampering or spoofing.",
            source_identifier=src_identifier,
            vehicle_id=vehicle.id,
            source_id=source.id,
            source_ip=source_ip,
            transport_protocol=proto,
            sequence_number=seq_num,
            payload_digest=digest,
            evidence={"provided_signature_prefix": signature[:16], "sequence_number": seq_num},
        )
        _emit_ws("security_alert", inc.to_dict())
        return False, 401, {"error": "HMAC signature verification failed", "code": "INVALID_HMAC", "incident_id": inc.id}

    # Fetch previous trusted sample for physics step-change checks
    prev_record = (
        TelemetryRecord.query.filter_by(vehicle_id=vehicle.id)
        .order_by(TelemetryRecord.recorded_at.desc(), TelemetryRecord.id.desc())
        .first()
    )
    prev_dict = prev_record.to_dict() if prev_record else None

    active_session = (
        SimulationSession.query.filter_by(vehicle_id=vehicle.id, is_active=True)
        .order_by(SimulationSession.started_at.desc())
        .first()
    )

    # 6. Persist verified telemetry
    recorded_naive = parsed_ts.replace(tzinfo=None)
    record = TelemetryRecord(
        vehicle_id=vehicle.id,
        session_id=active_session.id if active_session else None,
        source_id=source.id,
        sequence_number=seq_num,
        recorded_at=recorded_naive,
        engine_temp=cleaned_telemetry["engine_temp"],
        oil_pressure=cleaned_telemetry["oil_pressure"],
        coolant_temp=cleaned_telemetry["coolant_temp"],
        rpm=cleaned_telemetry["rpm"],
        vehicle_speed=cleaned_telemetry["vehicle_speed"],
        vibration=cleaned_telemetry["vibration"],
        brake_temp=cleaned_telemetry["brake_temp"],
        hydraulic_pressure=cleaned_telemetry["hydraulic_pressure"],
        battery_voltage=cleaned_telemetry["battery_voltage"],
        operating_hours=cleaned_telemetry["operating_hours"],
        hmac_verified=True,
        transport_protocol=proto,
        is_simulated=True,
        payload_hash=digest,
    )
    db.session.add(record)
    source.last_sequence_number = seq_num
    source.last_seen_at = datetime.now(timezone.utc).replace(tzinfo=None)
    vehicle.total_operating_hours = max(vehicle.total_operating_hours, cleaned_telemetry["operating_hours"])
    db.session.flush()

    anomaly_dict = None
    predictions_summary = []

    # 7 & 8. Real-time ML, RUL & Cybersecurity Anomaly Detection
    if run_inference:
        from app.ml.inference import model_registry

        iso_score, is_iso_anomaly = model_registry.score_anomaly(cleaned_telemetry)
        anomaly_dict = analyze_telemetry_sample(
            vehicle_id=vehicle.id,
            current=cleaned_telemetry,
            previous=prev_dict,
            isolation_score=iso_score,
            is_iso_anomaly=is_iso_anomaly,
            telemetry_record=record,
            source_identifier=src_identifier,
            source_id=source.id,
            source_ip=source_ip,
            transport_protocol=proto,
            payload_digest=digest,
        )

        # Predict component health/risk/RUL only if NOT rejected as obvious spoofed values
        is_spoofed = anomaly_dict and anomaly_dict.get("classification") == "CYBER_SUSPECTED"
        if not is_spoofed:
            history_rows = (
                TelemetryRecord.query.filter_by(vehicle_id=vehicle.id)
                .order_by(TelemetryRecord.recorded_at.desc(), TelemetryRecord.id.desc())
                .limit(20)
                .all()
            )
            history_dicts = [r.to_dict() for r in reversed(history_rows)]
            pred_bundle = model_registry.predict_all_components(cleaned_telemetry, history_dicts)

            components = {c.subsystem: c for c in Component.query.filter_by(vehicle_id=vehicle.id).all()}
            for subsystem, res in pred_bundle.items():
                comp = components.get(subsystem)
                if not comp:
                    continue

                comp.operating_hours = cleaned_telemetry["operating_hours"]
                comp.health_score = res["health_score"]
                comp.status = res["component_status"]

                db.session.add(
                    ComponentHealthRecord(
                        component_id=comp.id,
                        session_id=active_session.id if active_session else None,
                        health_score=res["health_score"],
                        degradation_rate=res["degradation_rate"],
                        risk_level=res["risk_class"],
                        recorded_at=recorded_naive,
                    )
                )
                db.session.add(
                    FailurePrediction(
                        vehicle_id=vehicle.id,
                        component_id=comp.id,
                        session_id=active_session.id if active_session else None,
                        telemetry_record_id=record.id,
                        model_name=res["failure_model"],
                        failure_probability=res["failure_probability"],
                        risk_class=res["risk_class"],
                        top_features_json=res["top_features"],
                        is_synthetic_demo=True,
                        predicted_at=recorded_naive,
                    )
                )
                db.session.add(
                    RulPrediction(
                        vehicle_id=vehicle.id,
                        component_id=comp.id,
                        session_id=active_session.id if active_session else None,
                        model_name=res["rul_model"],
                        rul_hours=res["rul_hours"],
                        uncertainty_std_hours=res["uncertainty_std_hours"],
                        lower_bound_hours=res["lower_bound_hours"],
                        upper_bound_hours=res["upper_bound_hours"],
                        degradation_rate_per_hour=res["degradation_rate"],
                        inspection_priority=res["inspection_priority"],
                        is_synthetic_demo=True,
                        predicted_at=recorded_naive,
                    )
                )
                _upsert_maintenance_recommendation(
                    vehicle=vehicle,
                    component=comp,
                    fail_prob=res["failure_probability"],
                    rul_hours=res["rul_hours"],
                    risk_class=res["risk_class"],
                    telemetry_id=record.id,
                    top_features=res["top_features"],
                )
                predictions_summary.append({"subsystem": subsystem, "component": comp.name, **res})

    db.session.commit()

    payload = {
        "status": "accepted",
        "telemetry": record.to_dict(),
        "anomaly": anomaly_dict,
        "predictions": predictions_summary,
    }
    _emit_ws("telemetry_update", payload)
    if anomaly_dict:
        _emit_ws("anomaly_alert", anomaly_dict)
    return True, 201, payload
