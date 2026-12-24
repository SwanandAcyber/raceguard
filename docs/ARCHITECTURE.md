# RaceGuard — System Architecture & Engineering Design

> **Disclaimer:** RaceGuard uses **synthetically generated, simulated telemetry data** for all demonstrations, ML models, Remaining Useful Life (RUL) estimates, and digital twin scenarios. It does not ingest real Formula 1 telemetry, and all ML predictions represent synthetic demonstration models rather than production-validated mechanical failure predictors.

## 1. High-Level System Architecture

```mermaid
flowchart LR
    subgraph Sim["Simulation Layer (Local Only)"]
        VS["Vehicle Telemetry Simulator<br/>(Normal / Degradation / Faults)"]
        AS["Controlled Attack Simulator<br/>(HMAC / Replay / Tamper / Spoof)"]
        MQTT_PUB["MQTT Publisher<br/>(Signed JSON Envelope)"]
    end

    subgraph Broker["Messaging & Transport"]
        MOSQ["Eclipse Mosquitto<br/>MQTT Broker (:1883)"]
        REST["REST Ingestion API<br/>(/api/telemetry/ingest)"]
    end

    subgraph SecGate["Secure Ingestion & Cyber Engine"]
        VAL["Schema & Type Validator"]
        AUTH["Source Auth & API Key Check"]
        HMAC["HMAC-SHA256 Verifier<br/>(Timestamp + Seq Replay Guard)"]
        IF["Isolation Forest Anomaly Detector"]
        CLS["Physics vs. Cyber Classifier"]
    end

    subgraph Core["Backend Core (Python Flask)"]
        ML["Predictive Maintenance Engine<br/>(RF / XGBoost / GBDT)"]
        RUL["RUL Estimation Engine<br/>(Ridge / RF / XGBoost / PyTorch LSTM)"]
        TWIN["Digital Twin Simulator<br/>(Coupled Software Model)"]
        RAG["AI Engineering Assistant<br/>(Hybrid RAG + LLM / Local Fallback)"]
        PDF["PDF Report Generator<br/>(ReportLab)"]
        WS["Flask-SocketIO<br/>Real-Time Stream"]
        AUDIT["RBAC + JWT + Rate Limiter + Audit Logger"]
    end

    subgraph Data["Persistence Layer"]
        DB[("MySQL 8.0 Database<br/>(14 Normalized Tables)")]
        ART["Model Artifacts<br/>(.joblib / .pt / JSON Reports)"]
    end

    subgraph UI["Frontend (React + Tailwind + Plotly)"]
        DASH["Motorsport Engineering<br/>Operations Dashboard"]
    end

    VS --> REST
    VS --> MQTT_PUB --> MOSQ --> VAL
    AS --> REST
    REST --> VAL --> AUTH --> HMAC --> IF --> CLS
    CLS --> DB
    CLS --> ML --> DB
    CLS --> RUL --> DB
    CLS --> WS --> DASH
    ART --> ML
    ART --> RUL
    ART --> IF
    TWIN --> ML
    TWIN --> RUL
    DB --> RAG --> DASH
    DB --> PDF --> DASH
    AUDIT --> DB
    DASH <-->|JWT + HTTPS/REST| Core
```

## 2. Database Entity-Relationship Diagram (MySQL 8.0)

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    VEHICLES ||--o{ COMPONENTS : contains
    VEHICLES ||--o{ TELEMETRY_SOURCES : authenticates
    VEHICLES ||--o{ SIMULATION_SESSIONS : runs
    SIMULATION_SESSIONS ||--o{ TELEMETRY_RECORDS : groups
    VEHICLES ||--o{ TELEMETRY_RECORDS : emits
    TELEMETRY_SOURCES ||--o{ TELEMETRY_RECORDS : signs
    COMPONENTS ||--o{ COMPONENT_HEALTH_RECORDS : tracks
    COMPONENTS ||--o{ FAILURE_PREDICTIONS : predicts
    COMPONENTS ||--o{ RUL_PREDICTIONS : estimates
    COMPONENTS ||--o{ MAINTENANCE_RECOMMENDATIONS : receives
    TELEMETRY_RECORDS ||--o{ ANOMALY_RECORDS : flags
    TELEMETRY_SOURCES ||--o{ SECURITY_INCIDENTS : triggers
    USERS ||--o{ AUDIT_LOGS : performs
    SIMULATION_SESSIONS ||--o{ FAILURE_PREDICTIONS : evaluates
    SIMULATION_SESSIONS ||--o{ RUL_PREDICTIONS : evaluates

    ROLES {
        int id PK
        varchar name UK
        varchar description
        json permissions
    }
    USERS {
        int id PK
        varchar username UK
        varchar email UK
        varchar password_hash
        int role_id FK
        boolean is_active
        datetime last_login_at
    }
    VEHICLES {
        int id PK
        varchar code UK
        varchar name
        varchar category
        varchar status
        float total_operating_hours
    }
    COMPONENTS {
        int id PK
        int vehicle_id FK
        varchar code UK
        varchar name
        varchar subsystem
        float rated_life_hours
        float operating_hours
        float health_score
        varchar status
    }
    TELEMETRY_SOURCES {
        int id PK
        int vehicle_id FK
        varchar source_id UK
        varchar api_key_hash
        varchar hmac_secret_enc
        boolean is_authorized
        bigint last_sequence_number
        datetime last_seen_at
    }
    SIMULATION_SESSIONS {
        int id PK
        int vehicle_id FK
        varchar session_code UK
        varchar scenario_type
        varchar track_condition
        boolean is_active
        boolean is_simulated
        json config_json
        datetime started_at
        datetime ended_at
    }
    TELEMETRY_RECORDS {
        bigint id PK
        int vehicle_id FK
        int session_id FK
        int source_id FK
        bigint sequence_number
        datetime recorded_at
        datetime ingested_at
        float engine_temp
        float oil_pressure
        float coolant_temp
        float rpm
        float vehicle_speed
        float vibration
        float brake_temp
        float hydraulic_pressure
        float battery_voltage
        float operating_hours
        boolean hmac_verified
        boolean is_simulated
        varchar payload_hash
    }
    COMPONENT_HEALTH_RECORDS {
        bigint id PK
        int component_id FK
        int session_id FK
        float health_score
        float degradation_rate
        varchar risk_level
        datetime recorded_at
    }
    FAILURE_PREDICTIONS {
        bigint id PK
        int vehicle_id FK
        int component_id FK
        int session_id FK
        varchar model_name
        float failure_probability
        varchar risk_class
        json top_features_json
        boolean is_synthetic_demo
        datetime predicted_at
    }
    RUL_PREDICTIONS {
        bigint id PK
        int vehicle_id FK
        int component_id FK
        int session_id FK
        varchar model_name
        float rul_hours
        float uncertainty_std_hours
        float lower_bound_hours
        float upper_bound_hours
        float degradation_rate_per_hour
        varchar inspection_priority
        boolean is_synthetic_demo
        datetime predicted_at
    }
    ANOMALY_RECORDS {
        bigint id PK
        int vehicle_id FK
        bigint telemetry_record_id FK
        varchar classification
        varchar anomaly_type
        float anomaly_score
        float confidence
        json evidence_json
        datetime detected_at
    }
    SECURITY_INCIDENTS {
        bigint id PK
        int vehicle_id FK
        int source_id FK
        varchar incident_type
        varchar severity
        varchar classification
        varchar status
        varchar source_ip
        varchar payload_digest
        text description
        json evidence_json
        datetime detected_at
    }
    AUDIT_LOGS {
        bigint id PK
        int user_id FK
        varchar username
        varchar role_name
        varchar action
        varchar resource
        varchar method
        varchar status
        varchar ip_address
        json details_json
        datetime created_at
    }
    MAINTENANCE_RECOMMENDATIONS {
        bigint id PK
        int vehicle_id FK
        int component_id FK
        varchar priority
        varchar title
        text rationale
        json evidence_refs_json
        varchar status
        datetime created_at
        datetime updated_at
    }
```

## 3. Project Directory Structure

```text
raceguard/
├── backend/
│   ├── app/
│   │   ├── __init__.py              # Flask app factory, blueprints, error handlers, startup
│   │   ├── config.py                # Env-based settings (MySQL, JWT, HMAC, MQTT, LLM)
│   │   ├── extensions.py            # SQLAlchemy, SocketIO, CORS
│   │   ├── models/
│   │   │   ├── __init__.py          # Exports all 14 SQLAlchemy ORM models
│   │   │   └── entities.py          # Normalized MySQL-compatible schema models
│   │   ├── security/
│   │   │   ├── auth.py              # Password hashing, JWT encode/decode, RBAC decorators
│   │   │   ├── hmac_verifier.py     # Canonical JSON HMAC-SHA256, replay & timestamp guards
│   │   │   ├── rate_limiter.py      # Sliding-window rate limiter + security logging
│   │   │   ├── audit.py             # Structured audit log recorder
│   │   │   └── engine.py            # Cybersecurity Intelligence Engine + Physics-vs-Cyber classifier
│   │   ├── simulator/
│   │   │   ├── vehicle_sim.py       # Configurable racing vehicle telemetry generator
│   │   │   ├── attack_sim.py        # Safe local cyber attack payload generator
│   │   │   ├── runner.py            # Background live simulation thread manager
│   │   │   └── mqtt_publisher.py    # Signed MQTT telemetry publisher
│   │   ├── ml/
│   │   │   ├── features.py          # Domain feature engineering (zero data leakage)
│   │   │   ├── dataset.py           # Chronological synthetic run-to-failure dataset builder
│   │   │   ├── train_predictive.py  # RF, XGBoost, Gradient Boosting failure classifiers
│   │   │   ├── train_rul.py         # Ridge, RF, XGBoost, PyTorch LSTM RUL regressors
│   │   │   ├── train_anomaly.py     # Isolation Forest anomaly detector
│   │   │   ├── train_all.py         # Full ML pipeline runner + Markdown report generator
│   │   │   └── inference.py         # Thread-safe model registry & live inference service
│   │   ├── services/
│   │   │   ├── ingestion.py         # Unified REST + MQTT secure telemetry ingestion service
│   │   │   ├── mqtt_consumer.py     # Eclipse Mosquitto subscriber feeding ingestion service
│   │   │   ├── digital_twin.py      # Coupled component degradation & scenario comparator
│   │   │   ├── rag_assistant.py     # Hybrid RAG retrieval + LLM / local grounded fallback
│   │   │   └── reporting.py         # ReportLab PDF engineering & security report builder
│   │   ├── routes/
│   │   │   ├── auth.py              # /api/auth/*
│   │   │   ├── dashboard.py         # /api/overview, /api/vehicles, /api/components
│   │   │   ├── telemetry.py         # /api/telemetry/*, /api/simulator/*
│   │   │   ├── maintenance.py       # /api/maintenance/*, /api/ml/*, /api/rul/*
│   │   │   ├── security.py          # /api/security/*, /api/audit-logs
│   │   │   ├── digital_twin.py      # /api/digital-twin/*
│   │   │   ├── assistant.py         # /api/assistant/*
│   │   │   └── reports.py           # /api/reports/*
│   │   └── seed.py                  # Idempotent demo data seeder
│   ├── artifacts/                   # Saved models, metrics JSON, confusion matrices
│   ├── tests/                       # Automated pytest suite (security, ML, API, RAG, PDF)
│   ├── Dockerfile
│   ├── requirements.txt
│   └── run.py                       # Entrypoint for Flask-SocketIO server
├── frontend/
│   ├── src/
│   │   ├── api/client.ts            # Axios/Fetch wrapper with JWT header & error handling
│   │   ├── context/AuthContext.tsx  # JWT session state & RBAC role helpers
│   │   ├── components/
│   │   │   ├── Layout.tsx           # Motorsport dark carbon sidebar & telemetry status bar
│   │   │   ├── PlotlyChart.tsx      # Memoized dark-theme Plotly wrapper
│   │   │   ├── Badges.tsx           # Risk, severity, simulated, and classification badges
│   │   │   └── MetricCard.tsx       # Compact monospace KPI telemetry panel
│   │   ├── pages/
│   │   │   ├── LoginPage.tsx
│   │   │   ├── OverviewPage.tsx
│   │   │   ├── MaintenancePage.tsx
│   │   │   ├── CybersecurityPage.tsx
│   │   │   ├── DigitalTwinPage.tsx
│   │   │   ├── AssistantPage.tsx
│   │   │   └── ReportsPage.tsx
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   └── index.css
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.ts
├── database/
│   └── schema.sql                   # Full normalized MySQL 8.0 DDL schema
├── mosquitto/
│   └── mosquitto.conf               # Local MQTT broker configuration
├── docs/
│   ├── ARCHITECTURE.md
│   ├── ML_EVALUATION.md
│   ├── SECURITY_TESTING_REPORT.md
│   └── DEMO_VIDEO_SCRIPT.md
├── .env.example
├── docker-compose.yml
└── README.md
```

## 4. API Endpoint Specification

| Group | Method | Endpoint | Roles Allowed | Purpose |
|---|---|---|---|---|
| Health | GET | `/api/health` | Public | Service, DB, ML, MQTT status |
| Auth | POST | `/api/auth/login` | Public | Issue JWT access & refresh tokens |
| Auth | POST | `/api/auth/register` | Admin | Create new user with assigned role |
| Auth | GET | `/api/auth/me` | Authenticated | Return current user & RBAC permissions |
| Overview | GET | `/api/overview` | All | Overall health, live telemetry snapshot, active warnings |
| Overview | GET | `/api/vehicles` | All | List vehicles and subsystems |
| Overview | GET | `/api/components` | All | Component health, status, operating hours |
| Telemetry | POST | `/api/telemetry/ingest` | Source Auth + HMAC | Secure single-record ingestion (also used by MQTT) |
| Telemetry | POST | `/api/telemetry/ingest/batch` | Source Auth + HMAC | High-throughput batch ingestion |
| Telemetry | GET | `/api/telemetry/history` | All | Time-series telemetry records with session filters |
| Telemetry | GET | `/api/telemetry/sessions` | All | Simulation sessions list |
| Simulator | GET | `/api/simulator/status` | All | Live simulator state and active parameters |
| Simulator | POST | `/api/simulator/start` | Admin, Engineer | Start background telemetry stream |
| Simulator | POST | `/api/simulator/stop` | Admin, Engineer | Stop background telemetry stream |
| Simulator | POST | `/api/simulator/configure` | Admin, Engineer | Change scenario, fault injection, track condition |
| Simulator | POST | `/api/simulator/step` | Admin, Engineer | Emit a single signed simulated sample immediately |
| Maintenance | GET | `/api/maintenance/summary` | All | Failure probabilities, health trends, recommendations |
| Maintenance | GET | `/api/maintenance/recommendations` | All | Actionable evidence-based maintenance queue |
| Maintenance | PATCH | `/api/maintenance/recommendations/:id` | Admin, Engineer | Update status (`open`, `acknowledged`, `resolved`) |
| ML | GET | `/api/ml/metrics` | All | Model comparisons, confusion matrices, feature importances |
| RUL | GET | `/api/rul/predictions` | All | Latest RUL estimates, uncertainty bands, priorities |
| Security | GET | `/api/security/overview` | All | Posture KPIs, classification split, incident stats |
| Security | GET | `/api/security/incidents` | All | Security incident log with severity & type filters |
| Security | PATCH | `/api/security/incidents/:id` | Admin, Analyst | Update incident triage status |
| Security | GET | `/api/security/anomalies` | All | Physical vs. cyber anomaly classification feed |
| Security | POST | `/api/security/simulate-attack` | Admin, Analyst, Engineer | Run safe local attack scenario against ingestion gate |
| Audit | GET | `/api/audit-logs` | Admin, Analyst | Paginated audit trail |
| Digital Twin | GET | `/api/digital-twin/baseline` | All | Current baseline vehicle telemetry & health state |
| Digital Twin | POST | `/api/digital-twin/simulate` | All | Run scenario deltas & compare vs. baseline |
| Assistant | POST | `/api/assistant/ask` | All | Grounded RAG Q&A with evidence citations |
| Assistant | GET | `/api/assistant/status` | All | LLM / local fallback mode & indexed table counts |
| Reports | GET | `/api/reports/summary` | All | Report metadata & JSON previews |
| Reports | GET | `/api/reports/pdf/:type` | All | Download PDF (`executive`, `security`, `ml`) |

## 5. Data Flow Pipeline

1. **Generation:** The Vehicle Telemetry Simulator generates a telemetry reading with physical coupling (RPM drives heat/pressure/vibration; faults introduce gradual drift or mechanical transients) and tags `is_simulated = true`.
2. **Envelope Signing:** The sender wraps the payload with `source_id`, `sequence_number`, `timestamp` (UTC ISO-8601), `vehicle_code`, and computes `signature = HMAC-SHA256(secret, canonical_json(envelope_without_signature))`.
3. **Transport:** Envelope travels over REST (`POST /api/telemetry/ingest`) or MQTT (`raceguard/telemetry/<vehicle_code>` -> Eclipse Mosquitto -> `mqtt_consumer.py`).
4. **Security Gate:**
   - Schema validation checks required fields, numeric types, and finite values.
   - Source authorization verifies `source_id` exists, `is_authorized=true`, and optional API key hash matches.
   - Timestamp validation rejects stale/future-dated frames beyond `±HMAC_MAX_SKEW_SECONDS` (default 60s).
   - Sequence tracking detects exact duplicates (`seq == last_seq`) and replays (`seq < last_seq`).
   - Constant-time HMAC verification (`hmac.compare_digest`) rejects altered or forged payloads.
   - Rejected packets are **never stored as trusted telemetry**; they are persisted immediately in `security_incidents` and broadcast via WebSocket.
5. **Intelligence & Classification:**
   - Accepted packets pass through the **Isolation Forest** anomaly detector and **Physics-vs-Cyber Classifier** (distinguishing gradual correlated physical degradation from sudden uncorrelated sensor spoofing/impossible step changes).
   - **Predictive Maintenance** models (RF, XGBoost, GBDT) compute failure probability per subsystem.
   - **RUL Models** (Ridge, RF, XGBoost, PyTorch LSTM) estimate remaining useful life hours, uncertainty bounds, degradation rate, and inspection priority.
   - Rule-assisted evidence generator inserts/updates `maintenance_recommendations` referencing exact telemetry and prediction IDs.
6. **Broadcast & Presentation:** Updates persist to MySQL in indexed tables and emit to connected dashboards via Flask-SocketIO (`telemetry_update`, `security_alert`, `prediction_update`).

## 6. ML Pipeline Design (Zero Data Leakage)

- **Dataset Generation (`dataset.py`):** Simulates 60 independent multi-hour run-to-failure sessions covering all 5 subsystems under varied track conditions (qualifying, race pace, safety car, wet track, high ambient).
- **Split Strategy:** **Chronological session-grouped split** (first 70% of sessions for training, next 15% for validation, final 15% held out for testing). No window from a test session ever appears in training or scaling.
- **Feature Engineering (`features.py`):** Fit scalers strictly on training data. Engineers rolling mean/std, deltas, operating-hours ratio, `engine_temp / rpm`, `oil_pressure / rpm`, `brake_thermal_load`, `hydraulic_stability`, and `voltage_sag`.
- **Classification Models:** Random Forest, XGBoost, Gradient Boosting evaluated on **Precision, Recall, F1-score, ROC-AUC, and Confusion Matrices**.
- **RUL Regression Models:** Ridge baseline, Random Forest Regressor, XGBoost Regressor, and **PyTorch 2-layer LSTM** sequence regressor (window length = 20 timesteps) evaluated on **MAE, RMSE, R²**, plus ensemble std uncertainty estimates.
- **Anomaly Detection:** **Isolation Forest** trained strictly on normal baseline operating telemetry to quantify statistical deviation for physical vs. cyber triage.

## 7. Security Architecture

- **Authentication:** JWT (`HS256`) access tokens with configurable TTL and secure password hashing (`scrypt` / `pbkdf2:sha256` via Werkzeug).
- **Authorization (RBAC):** Four roles — `admin`, `race_engineer`, `security_analyst`, `viewer` — enforced by server-side route decorators (`@require_roles`).
- **Telemetry Integrity:** Canonical JSON serialization + HMAC-SHA256 + `hmac.compare_digest` + timestamp skew window + monotonic sequence numbers.
- **Rate Limiting:** Thread-safe sliding-window limiter with `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `429 Too Many Requests` logging to `security_incidents` and `audit_logs`.
- **Secure API Design:** Input validation, parameterized SQLAlchemy queries (SQL injection protection), strict CORS allowlist, security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), and no stack-trace leakage in responses.
- **Auditability:** Security-sensitive operations, logins, failures, attack simulations, configuration edits, and triage actions are written to `audit_logs`.
