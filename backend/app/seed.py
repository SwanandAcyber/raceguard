"""Idempotent database seeder for RaceGuard."""

from datetime import datetime, timedelta, timezone
from flask import current_app
from app.extensions import db
from app.models import (
    Component,
    Role,
    SimulationSession,
    TelemetrySource,
    User,
    Vehicle,
)
from app.security.auth import hash_password
from app.security.engine import record_security_incident
from app.security.audit import log_audit
from app.simulator.vehicle_sim import VehicleTelemetrySimulator


DEFAULT_ROLES = [
    ("admin", "Full platform administration, user management, and security triage", ["*"]),
    ("race_engineer", "Telemetry simulation, predictive maintenance, digital twin, and reports", ["read", "simulate", "maintain", "reports"]),
    ("security_analyst", "Cybersecurity centre, attack simulation, incident triage, and audit logs", ["read", "security", "audit", "reports"]),
    ("viewer", "Read-only engineering dashboard and AI assistant access", ["read", "reports"]),
]

DEFAULT_USERS = [
    ("admin", "admin@raceguard.local", "Admin@2026!", "Alex Rivera (Lead Admin)", "admin"),
    ("engineer", "engineer@raceguard.local", "Engineer@2026!", "Maya Chen (Race Engineer)", "race_engineer"),
    ("analyst", "analyst@raceguard.local", "Analyst@2026!", "Liam Patel (Cyber Analyst)", "security_analyst"),
    ("viewer", "viewer@raceguard.local", "Viewer@2026!", "Sara Novak (Observer)", "viewer"),
]

DEFAULT_COMPONENTS = [
    ("RG01-COOL", "Thermal Cooling Loop", "cooling_system", 120.0),
    ("RG01-BRK", "Carbon Braking Assembly", "braking_system", 95.0),
    ("RG01-ENG", "Power Unit Sensor Array", "engine_sensors", 110.0),
    ("RG01-HYD", "High-Pressure Hydraulic Circuit", "hydraulic_system", 105.0),
    ("RG01-ELC", "ERS & Low-Voltage Electrical Bus", "electrical_system", 130.0),
]


def seed_database(seed_history: bool = True):
    # 1. Roles
    role_map = {}
    for name, desc, perms in DEFAULT_ROLES:
        role = Role.query.filter_by(name=name).first()
        if not role:
            role = Role(name=name, description=desc, permissions=perms)
            db.session.add(role)
            db.session.flush()
        role_map[name] = role

    # 2. Users
    for username, email, pw, full_name, role_name in DEFAULT_USERS:
        if not User.query.filter_by(username=username).first():
            db.session.add(
                User(
                    username=username,
                    email=email,
                    password_hash=hash_password(pw),
                    full_name=full_name,
                    role_id=role_map[role_name].id,
                    is_active=True,
                )
            )
    db.session.commit()

    # 3. Vehicle RG-01
    vehicle = Vehicle.query.filter_by(code="RG-01").first()
    if not vehicle:
        vehicle = Vehicle(
            code="RG-01",
            name="RaceGuard Test Chassis 01",
            category="Simulated Open-Wheel Prototype",
            status="active",
            total_operating_hours=34.0,
            is_simulated=True,
        )
        db.session.add(vehicle)
        db.session.flush()

    # 4. Components
    for code, name, sub, life in DEFAULT_COMPONENTS:
        if not Component.query.filter_by(code=code).first():
            db.session.add(
                Component(
                    vehicle_id=vehicle.id,
                    code=code,
                    name=name,
                    subsystem=sub,
                    rated_life_hours=life,
                    operating_hours=34.0,
                    health_score=86.0,
                    status="nominal",
                )
            )

    # 5. Authenticated Telemetry Source
    source_id = current_app.config["DEFAULT_SOURCE_ID"]
    source = TelemetrySource.query.filter_by(source_id=source_id).first()
    if not source:
        source = TelemetrySource(
            vehicle_id=vehicle.id,
            source_id=source_id,
            description="Primary Simulated ECU Telemetry Gateway",
            api_key_hash=hash_password(current_app.config["DEFAULT_SOURCE_API_KEY"]),
            hmac_secret=current_app.config["DEFAULT_SOURCE_HMAC_SECRET"],
            is_authorized=True,
            last_sequence_number=0,
        )
        db.session.add(source)
    db.session.commit()

    # 6. Initial Simulation Session & Historical Telemetry
    if seed_history and SimulationSession.query.count() == 0:
        from app.services.ingestion import ingest_telemetry_envelope

        session = SimulationSession(
            vehicle_id=vehicle.id,
            session_code="SIM-BASELINE-001",
            scenario_type="gradual_degradation",
            track_condition="race_pace",
            is_active=True,
            is_simulated=True,
            config_json={"note": "Seeded synthetic baseline + emerging thermal wear"},
        )
        db.session.add(session)
        db.session.commit()

        sim = VehicleTelemetrySimulator(
            vehicle_code=vehicle.code,
            source_id=source.source_id,
            api_key=current_app.config["DEFAULT_SOURCE_API_KEY"],
            hmac_secret=source.hmac_secret,
            start_seq=1,
            start_hours=32.0,
            seed=2026,
        )
        sim.configure(scenario="normal", track_condition="race_pace", degradation_level=0.18)

        # Generate 36 realistic frames ending near "now" (so all pass timestamp check)
        now = datetime.now(timezone.utc)
        for i in range(36):
            if i == 24:
                sim.configure(scenario="cooling_fault", fault_severity=0.68, degradation_level=0.34)
            sample = sim.generate_sample(dt_hours=0.06)
            env = sim.build_signed_envelope(sample=sample, transport="REST")
            ts = now - timedelta(seconds=(36 - i) * 2)
            env["timestamp"] = ts.isoformat().replace("+00:00", "Z")
            # Re-sign with adjusted timestamp
            from app.security.hmac_verifier import sign_telemetry_envelope

            env["signature"] = sign_telemetry_envelope(env, source.hmac_secret)
            # Only run heavy inference on every 3rd row + final 4 rows for snappy boot
            ingest_telemetry_envelope(
                env,
                source_ip="127.0.0.1",
                transport_protocol="REST",
                run_inference=(i % 3 == 0 or i >= 32),
            )

        # Seed two representative cybersecurity incidents from local testing
        record_security_incident(
            incident_type="INVALID_HMAC_SIGNATURE",
            severity="CRITICAL",
            description="Seeded local verification event: HMAC-SHA256 mismatch detected on test frame.",
            source_identifier=source.source_id,
            vehicle_id=vehicle.id,
            source_id=source.id,
            source_ip="127.0.0.1",
            transport_protocol="REST",
            sequence_number=999,
            evidence={"demo_seeded": True, "expected_algo": "HMAC-SHA256"},
        )
        record_security_incident(
            incident_type="REPLAY_ATTACK",
            severity="HIGH",
            description="Seeded local verification event: Stale timestamp rejected by replay window guard.",
            source_identifier=source.source_id,
            vehicle_id=vehicle.id,
            source_id=source.id,
            source_ip="127.0.0.1",
            transport_protocol="REST",
            sequence_number=4,
            evidence={"demo_seeded": True, "skew_seconds": 900.0},
        )
        log_audit(
            action="system_bootstrap_seed",
            resource="raceguard_db",
            status="success",
            details={"seeded_telemetry_frames": 36, "vehicle": "RG-01"},
        )
