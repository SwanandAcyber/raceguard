"""Safe local attack simulator for testing RaceGuard's cybersecurity engine.

All payloads are directed ONLY at the local RaceGuard ingestion endpoint inside
this development environment. Never targets external infrastructure.
"""

from datetime import datetime, timedelta, timezone
from copy import deepcopy
from app.security.hmac_verifier import sign_telemetry_envelope

ATTACK_TYPES = [
    {
        "id": "invalid_signature",
        "name": "Invalid HMAC Signature",
        "description": "Sends telemetry signed with an attacker-guessed HMAC secret.",
    },
    {
        "id": "tampered_payload",
        "name": "In-Transit Data Tampering",
        "description": "Signs a valid frame, then silently modifies engine_temp and oil_pressure.",
    },
    {
        "id": "replay_attack",
        "name": "Replay Attack (Stale Timestamp & Seq)",
        "description": "Replays a legitimately signed frame from 15 minutes ago with a reused sequence number.",
    },
    {
        "id": "duplicate_sequence",
        "name": "Duplicate Sequence Number",
        "description": "Reuses the most recent sequence number to test idempotency/anti-replay guards.",
    },
    {
        "id": "unauthorized_source",
        "name": "Unauthorized Telemetry Source",
        "description": "Attempts to inject telemetry from an unregistered rogue ECU identifier.",
    },
    {
        "id": "sensor_spoofing",
        "name": "Physically Impossible Sensor Spoofing",
        "description": "Valid HMAC signature with injected spoofed values (impossible physics & out-of-bounds).",
    },
    {
        "id": "malformed_payload",
        "name": "Malformed Schema Injection",
        "description": "Sends missing fields and invalid string types to test input validation.",
    },
]


def _base_telemetry() -> dict:
    return {
        "engine_temp": 96.4,
        "oil_pressure": 4.2,
        "coolant_temp": 85.1,
        "rpm": 11400.0,
        "vehicle_speed": 268.5,
        "vibration": 2.1,
        "brake_temp": 520.0,
        "hydraulic_pressure": 182.0,
        "battery_voltage": 13.45,
        "operating_hours": 32.5,
    }


def build_attack_envelope(
    attack_type: str,
    vehicle_code: str,
    source_id: str,
    api_key: str,
    hmac_secret: str,
    last_sequence: int,
) -> dict:
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    next_seq = last_sequence + 1

    base = {
        "vehicle_code": vehicle_code,
        "source_id": source_id,
        "api_key": api_key,
        "sequence_number": next_seq,
        "timestamp": now_iso,
        "transport_protocol": "REST",
        "is_simulated": True,
        "data_source": "ATTACK_SIMULATOR_LOCAL",
        "telemetry": _base_telemetry(),
    }

    if attack_type == "invalid_signature":
        env = deepcopy(base)
        env["signature"] = sign_telemetry_envelope(env, "attacker-wrong-hmac-secret-0000")
        return env

    if attack_type == "tampered_payload":
        env = deepcopy(base)
        env["signature"] = sign_telemetry_envelope(env, hmac_secret)
        # Mutate payload after signing (MITM simulation)
        env["telemetry"]["engine_temp"] = 138.9
        env["telemetry"]["oil_pressure"] = 0.7
        return env

    if attack_type == "replay_attack":
        env = deepcopy(base)
        stale_ts = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat().replace("+00:00", "Z")
        env["timestamp"] = stale_ts
        env["sequence_number"] = max(1, last_sequence - 5)
        env["signature"] = sign_telemetry_envelope(env, hmac_secret)
        return env

    if attack_type == "duplicate_sequence":
        env = deepcopy(base)
        env["sequence_number"] = max(1, last_sequence)
        env["signature"] = sign_telemetry_envelope(env, hmac_secret)
        return env

    if attack_type == "unauthorized_source":
        env = deepcopy(base)
        env["source_id"] = "rogue-ecu-injected-99"
        env["api_key"] = "invalid-rogue-key"
        env["signature"] = sign_telemetry_envelope(env, "rogue-secret")
        return env

    if attack_type == "sensor_spoofing":
        env = deepcopy(base)
        # Valid credentials & signature, physically impossible spoofed telemetry
        env["telemetry"]["engine_temp"] = 198.4
        env["telemetry"]["coolant_temp"] = 36.2
        env["telemetry"]["vehicle_speed"] = 342.0
        env["telemetry"]["rpm"] = 1200.0
        env["signature"] = sign_telemetry_envelope(env, hmac_secret)
        return env

    if attack_type == "malformed_payload":
        return {
            "vehicle_code": vehicle_code,
            "source_id": source_id,
            "api_key": api_key,
            "sequence_number": next_seq,
            "timestamp": now_iso,
            "telemetry": {
                "engine_temp": "HOT; DROP TABLE telemetry_records;--",
                "rpm": None,
            },
            "signature": "bad-sig",
        }

    raise ValueError(f"Unknown attack_type: {attack_type}")
