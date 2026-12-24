"""Cybersecurity Intelligence Engine.

Distinguishes gradual / correlated physical anomalies from suspicious or
manipulated telemetry (cyber incidents) by combining:
  - Cryptographic & protocol integrity signals (HMAC, replay, duplicate seq, source auth)
  - Statistical outlier detection (Isolation Forest)
  - Physical plausibility & sensor correlation rules (step-change spikes, cross-sensor mismatch)
"""

from datetime import datetime, timezone
from app.extensions import db
from app.models import AnomalyRecord, SecurityIncident, TelemetryRecord

# Physical envelopes for the simulated racing vehicle (for plausibility triage)
SENSOR_BOUNDS = {
    "engine_temp": (35.0, 145.0),
    "oil_pressure": (0.2, 8.5),
    "coolant_temp": (30.0, 130.0),
    "rpm": (0.0, 15500.0),
    "vehicle_speed": (0.0, 370.0),
    "vibration": (0.0, 12.0),
    "brake_temp": (40.0, 1200.0),
    "hydraulic_pressure": (50.0, 260.0),
    "battery_voltage": (9.0, 15.5),
}

# Maximum realistic single-step delta (~1 second telemetry tick)
MAX_STEP_DELTA = {
    "engine_temp": 18.0,
    "oil_pressure": 2.4,
    "coolant_temp": 12.0,
    "rpm": 5200.0,
    "vehicle_speed": 95.0,
    "vibration": 3.5,
    "brake_temp": 280.0,
    "hydraulic_pressure": 65.0,
    "battery_voltage": 2.2,
}


def record_security_incident(
    incident_type: str,
    severity: str,
    description: str,
    source_identifier: str = "unknown",
    vehicle_id: int | None = None,
    source_id: int | None = None,
    source_ip: str = "",
    transport_protocol: str = "REST",
    sequence_number: int | None = None,
    payload_digest: str = "",
    evidence: dict | None = None,
    classification: str = "CYBER_INCIDENT",
    commit: bool = True,
) -> SecurityIncident:
    incident = SecurityIncident(
        vehicle_id=vehicle_id,
        source_id=source_id,
        source_identifier=source_identifier[:80],
        incident_type=incident_type,
        severity=severity,
        classification=classification,
        status="open",
        source_ip=source_ip[:64],
        transport_protocol=transport_protocol[:16],
        sequence_number=sequence_number,
        payload_digest=payload_digest[:64],
        description=description,
        evidence_json=evidence or {},
        detected_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    db.session.add(incident)
    if commit:
        db.session.commit()
    return incident


def analyze_telemetry_sample(
    vehicle_id: int,
    current: dict,
    previous: dict | None,
    isolation_score: float,
    is_iso_anomaly: bool,
    telemetry_record: TelemetryRecord | None = None,
    source_identifier: str = "unknown",
    source_id: int | None = None,
    source_ip: str = "",
    transport_protocol: str = "REST",
    payload_digest: str = "",
) -> dict | None:
    """Classify whether an abnormal reading is a PHYSICAL_ANOMALY, SENSOR_FAULT, or CYBER_SUSPECTED."""
    out_of_bounds = []
    impossible_steps = []
    correlation_flags = []

    for sensor, (low, high) in SENSOR_BOUNDS.items():
        val = float(current.get(sensor, 0.0))
        if val < low or val > high:
            out_of_bounds.append({"sensor": sensor, "value": round(val, 2), "bounds": [low, high]})

    if previous:
        for sensor, max_delta in MAX_STEP_DELTA.items():
            cur_v = float(current.get(sensor, 0.0))
            prev_v = float(previous.get(sensor, cur_v))
            delta = abs(cur_v - prev_v)
            if delta > max_delta:
                impossible_steps.append(
                    {"sensor": sensor, "delta": round(delta, 2), "max_expected": max_delta, "prev": round(prev_v, 2), "curr": round(cur_v, 2)}
                )

    # Cross-sensor physics checks
    rpm = float(current.get("rpm", 0.0))
    speed = float(current.get("vehicle_speed", 0.0))
    eng_t = float(current.get("engine_temp", 0.0))
    cool_t = float(current.get("coolant_temp", 0.0))
    oil_p = float(current.get("oil_pressure", 0.0))

    if speed > 220 and rpm < 2500:
        correlation_flags.append("high_speed_low_rpm_mismatch")
    if eng_t > 125 and cool_t < 55:
        correlation_flags.append("engine_coolant_thermal_decoupling")
    if rpm > 10000 and oil_p < 1.2:
        correlation_flags.append("high_rpm_critical_oil_pressure")

    # Classify
    anomaly_result = None
    if out_of_bounds or impossible_steps or (correlation_flags and "high_speed_low_rpm_mismatch" in correlation_flags):
        # Uncorrelated spikes / out-of-bounds values indicate likely spoofing or sensor tampering
        classification = "CYBER_SUSPECTED" if (len(impossible_steps) >= 1 or out_of_bounds or "high_speed_low_rpm_mismatch" in correlation_flags) else "SENSOR_FAULT"
        severity = "CRITICAL" if (out_of_bounds or len(impossible_steps) >= 2) else "HIGH"
        atype = "sensor_spoofing_pattern" if classification == "CYBER_SUSPECTED" else "sensor_decoupling"
        desc = (
            f"Telemetry failed physical plausibility checks "
            f"(oob={len(out_of_bounds)}, step_spikes={len(impossible_steps)}, corr_flags={correlation_flags}). "
            f"Possible spoofed/injected sensor payload."
        )
        evidence = {
            "out_of_bounds": out_of_bounds,
            "impossible_steps": impossible_steps,
            "correlation_flags": correlation_flags,
            "isolation_forest_score": round(isolation_score, 4),
            "is_simulated": True,
        }
        anomaly_result = {
            "classification": classification,
            "anomaly_type": atype,
            "severity": severity,
            "confidence": min(0.98, 0.72 + 0.08 * (len(out_of_bounds) + len(impossible_steps))),
            "description": desc,
            "evidence": evidence,
        }
    elif is_iso_anomaly or "engine_coolant_thermal_decoupling" in correlation_flags or "high_rpm_critical_oil_pressure" in correlation_flags:
        # Statistically abnormal yet physically continuous -> Physical anomaly / emerging fault
        dominant = []
        if float(current.get("engine_temp", 0)) > 108 or float(current.get("coolant_temp", 0)) > 98:
            dominant.append("thermal_elevation")
        if float(current.get("oil_pressure", 5)) < 2.6:
            dominant.append("oil_pressure_drop")
        if float(current.get("vibration", 0)) > 4.2:
            dominant.append("excessive_vibration")
        if float(current.get("brake_temp", 0)) > 780:
            dominant.append("brake_overheating")
        if float(current.get("hydraulic_pressure", 180)) < 145:
            dominant.append("hydraulic_pressure_drop")
        if float(current.get("battery_voltage", 13.5)) < 12.1:
            dominant.append("electrical_voltage_sag")

        severity = "HIGH" if (isolation_score > 0.65 or len(dominant) >= 2) else "MEDIUM"
        desc = (
            f"Physically continuous anomaly detected by Isolation Forest "
            f"(score={isolation_score:.3f}, indicators={dominant or ['multivariate_drift']}). "
            f"Consistent with mechanical wear or component stress rather than packet tampering."
        )
        anomaly_result = {
            "classification": "PHYSICAL_ANOMALY",
            "anomaly_type": dominant[0] if dominant else "multivariate_degradation",
            "severity": severity,
            "confidence": min(0.95, 0.58 + isolation_score * 0.35),
            "description": desc,
            "evidence": {
                "indicators": dominant,
                "correlation_flags": correlation_flags,
                "isolation_forest_score": round(isolation_score, 4),
                "is_simulated": True,
            },
        }

    if not anomaly_result:
        return None

    record = AnomalyRecord(
        vehicle_id=vehicle_id,
        telemetry_record_id=telemetry_record.id if telemetry_record else None,
        classification=anomaly_result["classification"],
        anomaly_type=anomaly_result["anomaly_type"],
        anomaly_score=round(isolation_score, 4),
        confidence=round(anomaly_result["confidence"], 3),
        severity=anomaly_result["severity"],
        description=anomaly_result["description"],
        evidence_json=anomaly_result["evidence"],
    )
    db.session.add(record)

    # Also escalate cyber-suspected readings to SecurityIncident log
    if anomaly_result["classification"] == "CYBER_SUSPECTED":
        record_security_incident(
            incident_type="SENSOR_SPOOFING",
            severity=anomaly_result["severity"],
            description=anomaly_result["description"],
            source_identifier=source_identifier,
            vehicle_id=vehicle_id,
            source_id=source_id,
            source_ip=source_ip,
            transport_protocol=transport_protocol,
            sequence_number=telemetry_record.sequence_number if telemetry_record else None,
            payload_digest=payload_digest,
            evidence=anomaly_result["evidence"],
            classification="CYBER_SUSPECTED",
            commit=False,
        )

    db.session.flush()
    return record.to_dict()
