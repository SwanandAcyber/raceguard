from datetime import datetime, timezone
from app.extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Role(db.Model):
    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(255), nullable=False, default="")
    permissions = db.Column(db.JSON, nullable=False, default=list)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    users = db.relationship("User", back_populates="role")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "permissions": self.permissions or [],
        }


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=False, default="")
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False, index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    last_login_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    role = db.relationship("Role", back_populates="users")

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role.name if self.role else "viewer",
            "permissions": self.role.permissions if self.role else [],
            "is_active": self.is_active,
            "last_login_at": self.last_login_at.isoformat() + "Z" if self.last_login_at else None,
        }


class Vehicle(db.Model):
    __tablename__ = "vehicles"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    code = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(80), nullable=False, default="Formula Prototype (Simulated)")
    status = db.Column(db.String(32), nullable=False, default="active")
    total_operating_hours = db.Column(db.Float, nullable=False, default=0.0)
    is_simulated = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    components = db.relationship("Component", back_populates="vehicle", cascade="all, delete-orphan")
    telemetry_sources = db.relationship("TelemetrySource", back_populates="vehicle", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "category": self.category,
            "status": self.status,
            "total_operating_hours": round(self.total_operating_hours, 2),
            "is_simulated": self.is_simulated,
        }


class Component(db.Model):
    __tablename__ = "components"
    __table_args__ = (db.Index("idx_components_vehicle_sub", "vehicle_id", "subsystem"),)

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    code = db.Column(db.String(60), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    subsystem = db.Column(db.String(60), nullable=False)
    rated_life_hours = db.Column(db.Float, nullable=False, default=120.0)
    operating_hours = db.Column(db.Float, nullable=False, default=0.0)
    health_score = db.Column(db.Float, nullable=False, default=100.0)
    status = db.Column(db.String(32), nullable=False, default="nominal")
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    vehicle = db.relationship("Vehicle", back_populates="components")

    def to_dict(self):
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "code": self.code,
            "name": self.name,
            "subsystem": self.subsystem,
            "rated_life_hours": round(self.rated_life_hours, 2),
            "operating_hours": round(self.operating_hours, 2),
            "health_score": round(self.health_score, 2),
            "status": self.status,
            "updated_at": self.updated_at.isoformat() + "Z" if self.updated_at else None,
        }


class TelemetrySource(db.Model):
    __tablename__ = "telemetry_sources"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(200), nullable=False, default="")
    api_key_hash = db.Column(db.String(255), nullable=False)
    hmac_secret = db.Column(db.String(255), nullable=False)
    is_authorized = db.Column(db.Boolean, nullable=False, default=True)
    last_sequence_number = db.Column(db.BigInteger, nullable=False, default=0)
    last_seen_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    vehicle = db.relationship("Vehicle", back_populates="telemetry_sources")

    def to_dict(self):
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "source_id": self.source_id,
            "description": self.description,
            "is_authorized": self.is_authorized,
            "last_sequence_number": self.last_sequence_number,
            "last_seen_at": self.last_seen_at.isoformat() + "Z" if self.last_seen_at else None,
        }


class SimulationSession(db.Model):
    __tablename__ = "simulation_sessions"
    __table_args__ = (db.Index("idx_sessions_active", "vehicle_id", "is_active", "started_at"),)

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    session_code = db.Column(db.String(80), unique=True, nullable=False)
    scenario_type = db.Column(db.String(60), nullable=False, default="normal")
    track_condition = db.Column(db.String(60), nullable=False, default="race_pace")
    is_active = db.Column(db.Boolean, nullable=False, default=False)
    is_simulated = db.Column(db.Boolean, nullable=False, default=True)
    config_json = db.Column(db.JSON, nullable=True)
    started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    ended_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "session_code": self.session_code,
            "scenario_type": self.scenario_type,
            "track_condition": self.track_condition,
            "is_active": self.is_active,
            "is_simulated": self.is_simulated,
            "config": self.config_json or {},
            "started_at": self.started_at.isoformat() + "Z" if self.started_at else None,
            "ended_at": self.ended_at.isoformat() + "Z" if self.ended_at else None,
        }


class TelemetryRecord(db.Model):
    __tablename__ = "telemetry_records"
    __table_args__ = (
        db.Index("idx_telemetry_vehicle_time", "vehicle_id", "recorded_at"),
        db.Index("idx_telemetry_session_time", "session_id", "recorded_at"),
        db.Index("idx_telemetry_source_seq", "source_id", "sequence_number"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    session_id = db.Column(db.Integer, db.ForeignKey("simulation_sessions.id", ondelete="SET NULL"), nullable=True)
    source_id = db.Column(db.Integer, db.ForeignKey("telemetry_sources.id", ondelete="SET NULL"), nullable=True)
    sequence_number = db.Column(db.BigInteger, nullable=False)
    recorded_at = db.Column(db.DateTime, nullable=False)
    ingested_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    engine_temp = db.Column(db.Float, nullable=False)
    oil_pressure = db.Column(db.Float, nullable=False)
    coolant_temp = db.Column(db.Float, nullable=False)
    rpm = db.Column(db.Float, nullable=False)
    vehicle_speed = db.Column(db.Float, nullable=False)
    vibration = db.Column(db.Float, nullable=False)
    brake_temp = db.Column(db.Float, nullable=False)
    hydraulic_pressure = db.Column(db.Float, nullable=False)
    battery_voltage = db.Column(db.Float, nullable=False)
    operating_hours = db.Column(db.Float, nullable=False)

    hmac_verified = db.Column(db.Boolean, nullable=False, default=False)
    transport_protocol = db.Column(db.String(16), nullable=False, default="REST")
    is_simulated = db.Column(db.Boolean, nullable=False, default=True)
    payload_hash = db.Column(db.String(64), nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "session_id": self.session_id,
            "source_id": self.source_id,
            "sequence_number": self.sequence_number,
            "recorded_at": self.recorded_at.isoformat() + "Z" if self.recorded_at else None,
            "ingested_at": self.ingested_at.isoformat() + "Z" if self.ingested_at else None,
            "engine_temp": round(self.engine_temp, 2),
            "oil_pressure": round(self.oil_pressure, 2),
            "coolant_temp": round(self.coolant_temp, 2),
            "rpm": round(self.rpm, 1),
            "vehicle_speed": round(self.vehicle_speed, 2),
            "vibration": round(self.vibration, 3),
            "brake_temp": round(self.brake_temp, 2),
            "hydraulic_pressure": round(self.hydraulic_pressure, 2),
            "battery_voltage": round(self.battery_voltage, 3),
            "operating_hours": round(self.operating_hours, 2),
            "hmac_verified": self.hmac_verified,
            "transport_protocol": self.transport_protocol,
            "is_simulated": self.is_simulated,
            "payload_hash": self.payload_hash,
        }


class ComponentHealthRecord(db.Model):
    __tablename__ = "component_health_records"
    __table_args__ = (db.Index("idx_health_comp_time", "component_id", "recorded_at"),)

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    component_id = db.Column(db.Integer, db.ForeignKey("components.id", ondelete="CASCADE"), nullable=False)
    session_id = db.Column(db.Integer, db.ForeignKey("simulation_sessions.id", ondelete="SET NULL"), nullable=True)
    health_score = db.Column(db.Float, nullable=False)
    degradation_rate = db.Column(db.Float, nullable=False, default=0.0)
    risk_level = db.Column(db.String(24), nullable=False, default="LOW")
    recorded_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "component_id": self.component_id,
            "session_id": self.session_id,
            "health_score": round(self.health_score, 2),
            "degradation_rate": round(self.degradation_rate, 4),
            "risk_level": self.risk_level,
            "recorded_at": self.recorded_at.isoformat() + "Z" if self.recorded_at else None,
        }


class FailurePrediction(db.Model):
    __tablename__ = "failure_predictions"
    __table_args__ = (
        db.Index("idx_failpred_comp_time", "component_id", "predicted_at"),
        db.Index("idx_failpred_vehicle_time", "vehicle_id", "predicted_at"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    component_id = db.Column(db.Integer, db.ForeignKey("components.id", ondelete="CASCADE"), nullable=False)
    session_id = db.Column(db.Integer, db.ForeignKey("simulation_sessions.id", ondelete="SET NULL"), nullable=True)
    telemetry_record_id = db.Column(db.Integer, db.ForeignKey("telemetry_records.id", ondelete="SET NULL"), nullable=True)
    model_name = db.Column(db.String(60), nullable=False)
    failure_probability = db.Column(db.Float, nullable=False)
    risk_class = db.Column(db.String(24), nullable=False)
    top_features_json = db.Column(db.JSON, nullable=True)
    is_synthetic_demo = db.Column(db.Boolean, nullable=False, default=True)
    predicted_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    component = db.relationship("Component")

    def to_dict(self):
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "component_id": self.component_id,
            "component_name": self.component.name if self.component else None,
            "subsystem": self.component.subsystem if self.component else None,
            "session_id": self.session_id,
            "telemetry_record_id": self.telemetry_record_id,
            "model_name": self.model_name,
            "failure_probability": round(self.failure_probability, 4),
            "risk_class": self.risk_class,
            "top_features": self.top_features_json or [],
            "is_synthetic_demo": self.is_synthetic_demo,
            "predicted_at": self.predicted_at.isoformat() + "Z" if self.predicted_at else None,
        }


class RulPrediction(db.Model):
    __tablename__ = "rul_predictions"
    __table_args__ = (db.Index("idx_rul_comp_time", "component_id", "predicted_at"),)

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    component_id = db.Column(db.Integer, db.ForeignKey("components.id", ondelete="CASCADE"), nullable=False)
    session_id = db.Column(db.Integer, db.ForeignKey("simulation_sessions.id", ondelete="SET NULL"), nullable=True)
    model_name = db.Column(db.String(60), nullable=False)
    rul_hours = db.Column(db.Float, nullable=False)
    uncertainty_std_hours = db.Column(db.Float, nullable=False, default=0.0)
    lower_bound_hours = db.Column(db.Float, nullable=False)
    upper_bound_hours = db.Column(db.Float, nullable=False)
    degradation_rate_per_hour = db.Column(db.Float, nullable=False, default=0.0)
    inspection_priority = db.Column(db.String(24), nullable=False, default="ROUTINE")
    is_synthetic_demo = db.Column(db.Boolean, nullable=False, default=True)
    predicted_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    component = db.relationship("Component")

    def to_dict(self):
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "component_id": self.component_id,
            "component_name": self.component.name if self.component else None,
            "subsystem": self.component.subsystem if self.component else None,
            "session_id": self.session_id,
            "model_name": self.model_name,
            "rul_hours": round(self.rul_hours, 2),
            "uncertainty_std_hours": round(self.uncertainty_std_hours, 2),
            "lower_bound_hours": round(self.lower_bound_hours, 2),
            "upper_bound_hours": round(self.upper_bound_hours, 2),
            "degradation_rate_per_hour": round(self.degradation_rate_per_hour, 4),
            "inspection_priority": self.inspection_priority,
            "is_synthetic_demo": self.is_synthetic_demo,
            "predicted_at": self.predicted_at.isoformat() + "Z" if self.predicted_at else None,
        }


class AnomalyRecord(db.Model):
    __tablename__ = "anomaly_records"
    __table_args__ = (db.Index("idx_anomaly_time_class", "detected_at", "classification"),)

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    telemetry_record_id = db.Column(db.Integer, db.ForeignKey("telemetry_records.id", ondelete="SET NULL"), nullable=True)
    classification = db.Column(db.String(32), nullable=False)
    anomaly_type = db.Column(db.String(60), nullable=False)
    anomaly_score = db.Column(db.Float, nullable=False)
    confidence = db.Column(db.Float, nullable=False, default=0.0)
    severity = db.Column(db.String(24), nullable=False, default="MEDIUM")
    description = db.Column(db.Text, nullable=False)
    evidence_json = db.Column(db.JSON, nullable=True)
    detected_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "telemetry_record_id": self.telemetry_record_id,
            "classification": self.classification,
            "anomaly_type": self.anomaly_type,
            "anomaly_score": round(self.anomaly_score, 4),
            "confidence": round(self.confidence, 3),
            "severity": self.severity,
            "description": self.description,
            "evidence": self.evidence_json or {},
            "detected_at": self.detected_at.isoformat() + "Z" if self.detected_at else None,
        }


class SecurityIncident(db.Model):
    __tablename__ = "security_incidents"
    __table_args__ = (
        db.Index("idx_sec_time_sev", "detected_at", "severity"),
        db.Index("idx_sec_type_status", "incident_type", "status"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True)
    source_id = db.Column(db.Integer, db.ForeignKey("telemetry_sources.id", ondelete="SET NULL"), nullable=True)
    source_identifier = db.Column(db.String(80), nullable=False, default="unknown")
    incident_type = db.Column(db.String(60), nullable=False)
    severity = db.Column(db.String(24), nullable=False)
    classification = db.Column(db.String(32), nullable=False, default="CYBER_INCIDENT")
    status = db.Column(db.String(24), nullable=False, default="open")
    source_ip = db.Column(db.String(64), nullable=False, default="")
    transport_protocol = db.Column(db.String(16), nullable=False, default="REST")
    sequence_number = db.Column(db.BigInteger, nullable=True)
    payload_digest = db.Column(db.String(64), nullable=False, default="")
    description = db.Column(db.Text, nullable=False)
    evidence_json = db.Column(db.JSON, nullable=True)
    detected_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "source_id": self.source_id,
            "source_identifier": self.source_identifier,
            "incident_type": self.incident_type,
            "severity": self.severity,
            "classification": self.classification,
            "status": self.status,
            "source_ip": self.source_ip,
            "transport_protocol": self.transport_protocol,
            "sequence_number": self.sequence_number,
            "payload_digest": self.payload_digest,
            "description": self.description,
            "evidence": self.evidence_json or {},
            "detected_at": self.detected_at.isoformat() + "Z" if self.detected_at else None,
        }


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    __table_args__ = (
        db.Index("idx_audit_time", "created_at"),
        db.Index("idx_audit_action", "action"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    username = db.Column(db.String(80), nullable=False, default="system")
    role_name = db.Column(db.String(50), nullable=False, default="system")
    action = db.Column(db.String(80), nullable=False)
    resource = db.Column(db.String(120), nullable=False)
    method = db.Column(db.String(16), nullable=False, default="INTERNAL")
    status = db.Column(db.String(24), nullable=False)
    ip_address = db.Column(db.String(64), nullable=False, default="")
    details_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.username,
            "role_name": self.role_name,
            "action": self.action,
            "resource": self.resource,
            "method": self.method,
            "status": self.status,
            "ip_address": self.ip_address,
            "details": self.details_json or {},
            "created_at": self.created_at.isoformat() + "Z" if self.created_at else None,
        }


class MaintenanceRecommendation(db.Model):
    __tablename__ = "maintenance_recommendations"
    __table_args__ = (db.Index("idx_maint_status_prio", "status", "priority"),)

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    component_id = db.Column(db.Integer, db.ForeignKey("components.id", ondelete="CASCADE"), nullable=False)
    priority = db.Column(db.String(24), nullable=False)
    title = db.Column(db.String(180), nullable=False)
    rationale = db.Column(db.Text, nullable=False)
    evidence_refs_json = db.Column(db.JSON, nullable=True)
    status = db.Column(db.String(24), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    component = db.relationship("Component")

    def to_dict(self):
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "component_id": self.component_id,
            "component_name": self.component.name if self.component else None,
            "subsystem": self.component.subsystem if self.component else None,
            "priority": self.priority,
            "title": self.title,
            "rationale": self.rationale,
            "evidence_refs": self.evidence_refs_json or {},
            "status": self.status,
            "created_at": self.created_at.isoformat() + "Z" if self.created_at else None,
            "updated_at": self.updated_at.isoformat() + "Z" if self.updated_at else None,
        }
