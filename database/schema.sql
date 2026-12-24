-- RaceGuard — Normalized MySQL 8.0 Database Schema
-- Target Engine: MySQL 8.0+ (InnoDB, utf8mb4)
-- NOTE: All telemetry stored by the simulator is synthetically generated.

CREATE DATABASE IF NOT EXISTS raceguard
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE raceguard;

-- 1. Roles
CREATE TABLE IF NOT EXISTS roles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    description VARCHAR(255) NOT NULL DEFAULT '',
    permissions JSON NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. Users
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE,
    email VARCHAR(160) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(120) NOT NULL DEFAULT '',
    role_id INT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_login_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_users_role FOREIGN KEY (role_id) REFERENCES roles(id),
    INDEX idx_users_role (role_id)
) ENGINE=InnoDB;

-- 3. Vehicles
CREATE TABLE IF NOT EXISTS vehicles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL,
    category VARCHAR(80) NOT NULL DEFAULT 'Formula Prototype (Simulated)',
    status VARCHAR(32) NOT NULL DEFAULT 'active',
    total_operating_hours FLOAT NOT NULL DEFAULT 0.0,
    is_simulated BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 4. Components
CREATE TABLE IF NOT EXISTS components (
    id INT AUTO_INCREMENT PRIMARY KEY,
    vehicle_id INT NOT NULL,
    code VARCHAR(60) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL,
    subsystem VARCHAR(60) NOT NULL,
    rated_life_hours FLOAT NOT NULL DEFAULT 120.0,
    operating_hours FLOAT NOT NULL DEFAULT 0.0,
    health_score FLOAT NOT NULL DEFAULT 100.0,
    status VARCHAR(32) NOT NULL DEFAULT 'nominal',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_components_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE,
    INDEX idx_components_vehicle_sub (vehicle_id, subsystem)
) ENGINE=InnoDB;

-- 5. Telemetry Sources (Authenticated ECU/Logger Gateways)
CREATE TABLE IF NOT EXISTS telemetry_sources (
    id INT AUTO_INCREMENT PRIMARY KEY,
    vehicle_id INT NOT NULL,
    source_id VARCHAR(80) NOT NULL UNIQUE,
    description VARCHAR(200) NOT NULL DEFAULT '',
    api_key_hash VARCHAR(255) NOT NULL,
    hmac_secret VARCHAR(255) NOT NULL,
    is_authorized BOOLEAN NOT NULL DEFAULT TRUE,
    last_sequence_number BIGINT NOT NULL DEFAULT 0,
    last_seen_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_sources_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE,
    INDEX idx_sources_vehicle (vehicle_id)
) ENGINE=InnoDB;

-- 6. Simulation Sessions
CREATE TABLE IF NOT EXISTS simulation_sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    vehicle_id INT NOT NULL,
    session_code VARCHAR(80) NOT NULL UNIQUE,
    scenario_type VARCHAR(60) NOT NULL DEFAULT 'normal',
    track_condition VARCHAR(60) NOT NULL DEFAULT 'race_pace',
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    is_simulated BOOLEAN NOT NULL DEFAULT TRUE,
    config_json JSON NULL,
    started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ended_at DATETIME NULL,
    CONSTRAINT fk_sessions_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE,
    INDEX idx_sessions_active (vehicle_id, is_active, started_at)
) ENGINE=InnoDB;

-- 7. Telemetry Records (Indexed for time-series queries & batch ingestion)
CREATE TABLE IF NOT EXISTS telemetry_records (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    vehicle_id INT NOT NULL,
    session_id INT NULL,
    source_id INT NULL,
    sequence_number BIGINT NOT NULL,
    recorded_at DATETIME NOT NULL,
    ingested_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    engine_temp FLOAT NOT NULL,
    oil_pressure FLOAT NOT NULL,
    coolant_temp FLOAT NOT NULL,
    rpm FLOAT NOT NULL,
    vehicle_speed FLOAT NOT NULL,
    vibration FLOAT NOT NULL,
    brake_temp FLOAT NOT NULL,
    hydraulic_pressure FLOAT NOT NULL,
    battery_voltage FLOAT NOT NULL,
    operating_hours FLOAT NOT NULL,
    hmac_verified BOOLEAN NOT NULL DEFAULT FALSE,
    transport_protocol VARCHAR(16) NOT NULL DEFAULT 'REST',
    is_simulated BOOLEAN NOT NULL DEFAULT TRUE,
    payload_hash VARCHAR(64) NOT NULL,
    CONSTRAINT fk_telemetry_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE,
    CONSTRAINT fk_telemetry_session FOREIGN KEY (session_id) REFERENCES simulation_sessions(id) ON DELETE SET NULL,
    CONSTRAINT fk_telemetry_source FOREIGN KEY (source_id) REFERENCES telemetry_sources(id) ON DELETE SET NULL,
    INDEX idx_telemetry_vehicle_time (vehicle_id, recorded_at DESC),
    INDEX idx_telemetry_session_time (session_id, recorded_at DESC),
    INDEX idx_telemetry_source_seq (source_id, sequence_number)
) ENGINE=InnoDB;

-- 8. Component Health Records
CREATE TABLE IF NOT EXISTS component_health_records (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    component_id INT NOT NULL,
    session_id INT NULL,
    health_score FLOAT NOT NULL,
    degradation_rate FLOAT NOT NULL DEFAULT 0.0,
    risk_level VARCHAR(24) NOT NULL DEFAULT 'LOW',
    recorded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_health_component FOREIGN KEY (component_id) REFERENCES components(id) ON DELETE CASCADE,
    CONSTRAINT fk_health_session FOREIGN KEY (session_id) REFERENCES simulation_sessions(id) ON DELETE SET NULL,
    INDEX idx_health_comp_time (component_id, recorded_at DESC)
) ENGINE=InnoDB;

-- 9. Failure Predictions
CREATE TABLE IF NOT EXISTS failure_predictions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    vehicle_id INT NOT NULL,
    component_id INT NOT NULL,
    session_id INT NULL,
    telemetry_record_id BIGINT NULL,
    model_name VARCHAR(60) NOT NULL,
    failure_probability FLOAT NOT NULL,
    risk_class VARCHAR(24) NOT NULL,
    top_features_json JSON NULL,
    is_synthetic_demo BOOLEAN NOT NULL DEFAULT TRUE,
    predicted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_failpred_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE,
    CONSTRAINT fk_failpred_component FOREIGN KEY (component_id) REFERENCES components(id) ON DELETE CASCADE,
    CONSTRAINT fk_failpred_session FOREIGN KEY (session_id) REFERENCES simulation_sessions(id) ON DELETE SET NULL,
    CONSTRAINT fk_failpred_telemetry FOREIGN KEY (telemetry_record_id) REFERENCES telemetry_records(id) ON DELETE SET NULL,
    INDEX idx_failpred_comp_time (component_id, predicted_at DESC),
    INDEX idx_failpred_vehicle_time (vehicle_id, predicted_at DESC)
) ENGINE=InnoDB;

-- 10. RUL Predictions
CREATE TABLE IF NOT EXISTS rul_predictions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    vehicle_id INT NOT NULL,
    component_id INT NOT NULL,
    session_id INT NULL,
    model_name VARCHAR(60) NOT NULL,
    rul_hours FLOAT NOT NULL,
    uncertainty_std_hours FLOAT NOT NULL DEFAULT 0.0,
    lower_bound_hours FLOAT NOT NULL,
    upper_bound_hours FLOAT NOT NULL,
    degradation_rate_per_hour FLOAT NOT NULL DEFAULT 0.0,
    inspection_priority VARCHAR(24) NOT NULL DEFAULT 'ROUTINE',
    is_synthetic_demo BOOLEAN NOT NULL DEFAULT TRUE,
    predicted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_rul_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE,
    CONSTRAINT fk_rul_component FOREIGN KEY (component_id) REFERENCES components(id) ON DELETE CASCADE,
    CONSTRAINT fk_rul_session FOREIGN KEY (session_id) REFERENCES simulation_sessions(id) ON DELETE SET NULL,
    INDEX idx_rul_comp_time (component_id, predicted_at DESC)
) ENGINE=InnoDB;

-- 11. Anomaly Records (Distinguishes Physical vs Cyber)
CREATE TABLE IF NOT EXISTS anomaly_records (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    vehicle_id INT NOT NULL,
    telemetry_record_id BIGINT NULL,
    classification VARCHAR(32) NOT NULL, -- PHYSICAL_ANOMALY | CYBER_SUSPECTED | SENSOR_FAULT
    anomaly_type VARCHAR(60) NOT NULL,
    anomaly_score FLOAT NOT NULL,
    confidence FLOAT NOT NULL DEFAULT 0.0,
    severity VARCHAR(24) NOT NULL DEFAULT 'MEDIUM',
    description TEXT NOT NULL,
    evidence_json JSON NULL,
    detected_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_anomaly_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE,
    CONSTRAINT fk_anomaly_telemetry FOREIGN KEY (telemetry_record_id) REFERENCES telemetry_records(id) ON DELETE SET NULL,
    INDEX idx_anomaly_time_class (detected_at DESC, classification)
) ENGINE=InnoDB;

-- 12. Security Incidents
CREATE TABLE IF NOT EXISTS security_incidents (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    vehicle_id INT NULL,
    source_id INT NULL,
    source_identifier VARCHAR(80) NOT NULL DEFAULT 'unknown',
    incident_type VARCHAR(60) NOT NULL,
    severity VARCHAR(24) NOT NULL,
    classification VARCHAR(32) NOT NULL DEFAULT 'CYBER_INCIDENT',
    status VARCHAR(24) NOT NULL DEFAULT 'open',
    source_ip VARCHAR(64) NOT NULL DEFAULT '',
    transport_protocol VARCHAR(16) NOT NULL DEFAULT 'REST',
    sequence_number BIGINT NULL,
    payload_digest VARCHAR(64) NOT NULL DEFAULT '',
    description TEXT NOT NULL,
    evidence_json JSON NULL,
    detected_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_sec_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE SET NULL,
    CONSTRAINT fk_sec_source FOREIGN KEY (source_id) REFERENCES telemetry_sources(id) ON DELETE SET NULL,
    INDEX idx_sec_time_sev (detected_at DESC, severity),
    INDEX idx_sec_type_status (incident_type, status)
) ENGINE=InnoDB;

-- 13. Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    username VARCHAR(80) NOT NULL DEFAULT 'system',
    role_name VARCHAR(50) NOT NULL DEFAULT 'system',
    action VARCHAR(80) NOT NULL,
    resource VARCHAR(120) NOT NULL,
    method VARCHAR(16) NOT NULL DEFAULT 'INTERNAL',
    status VARCHAR(24) NOT NULL,
    ip_address VARCHAR(64) NOT NULL DEFAULT '',
    details_json JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_audit_time (created_at DESC),
    INDEX idx_audit_action (action)
) ENGINE=InnoDB;

-- 14. Maintenance Recommendations
CREATE TABLE IF NOT EXISTS maintenance_recommendations (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    vehicle_id INT NOT NULL,
    component_id INT NOT NULL,
    priority VARCHAR(24) NOT NULL, -- CRITICAL | HIGH | MEDIUM | LOW
    title VARCHAR(180) NOT NULL,
    rationale TEXT NOT NULL,
    evidence_refs_json JSON NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'open', -- open | acknowledged | resolved
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_maint_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE,
    CONSTRAINT fk_maint_component FOREIGN KEY (component_id) REFERENCES components(id) ON DELETE CASCADE,
    INDEX idx_maint_status_prio (status, priority)
) ENGINE=InnoDB;
