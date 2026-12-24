# RaceGuard — AI Motorsport Reliability & Cybersecurity Intelligence Platform

> **Important Disclaimer:** RaceGuard operates exclusively on **synthetically generated racing vehicle telemetry**. It does **not** use real Formula 1 vehicle telemetry, and all ML failure probabilities, RUL predictions, and digital twin scenarios are **synthetic demonstration models** rather than physically validated or production-certified failure predictors.

RaceGuard is an end-to-end motorsport engineering operations platform combining:
- **Configurable Vehicle Telemetry Simulator** (normal aging, gradual degradation, mechanical faults, track conditions)
- **Secure Telemetry Ingestion Pipeline** (REST + Eclipse Mosquitto MQTT, schema validation, source API key auth, constant-time HMAC-SHA256 verification, timestamp window, monotonic sequence replay/duplicate detection)
- **Predictive Maintenance ML Engine** (Random Forest, XGBoost, Gradient Boosting with Precision, Recall, F1, ROC-AUC, confusion matrices & feature importances)
- **Remaining Useful Life (RUL) Engine** (Ridge baseline, Random Forest, XGBoost, **PyTorch 2-layer LSTM** sequence model with uncertainty intervals & inspection priority)
- **Cybersecurity Intelligence Engine** (Isolation Forest anomaly detection, Physics vs. Cyber classification, JWT + RBAC, sliding-window rate limiting, audit logging, and a **safe local Controlled Attack Simulator**)
- **Interactive Digital Twin Simulator** (simplified coupled software model comparing baseline vs. perturbed scenarios)
- **Grounded AI Engineering Assistant** (Hybrid RAG over live stored DB records with external LLM API support and deterministic local fallback citing exact IDs & timestamps)
- **PDF Engineering Reports** (ReportLab exports for Executive, Security, and ML Evaluation reports)
- **Dark Motorsport Operations Dashboard** (React + TypeScript + Tailwind CSS + Plotly + Socket.IO)

---

## Documentation Index

- [System Architecture, ER Diagram, Data Flow & API Spec](docs/ARCHITECTURE.md)
- [ML & RUL Model Evaluation Report](docs/ML_EVALUATION.md)
- [Cybersecurity Testing Report](docs/SECURITY_TESTING_REPORT.md)
- [Demonstration Video Script](docs/DEMO_VIDEO_SCRIPT.md)
- [MySQL 8.0 Normalized Schema](database/schema.sql)

---

## Demo User Accounts (Local Development)

| Role | Username | Password | Permissions |
|---|---|---|---|
| Admin | `admin` | `Admin@2026!` | Full platform access, user management, triage, audit |
| Race Engineer | `engineer` | `Engineer@2026!` | Simulator, maintenance, digital twin, attack sim |
| Security Analyst | `analyst` | `Analyst@2026!` | Cybersecurity centre, attack sim, triage, audit logs |
| Viewer | `viewer` | `Viewer@2026!` | Read-only dashboard, AI assistant, PDF reports |

> Change all demo passwords, `SECRET_KEY`, `JWT_SECRET_KEY`, and HMAC secrets in `.env` before any non-local deployment.

---

## Option 1 — Quick Start on Windows (VS Code, Local Python + Node)

> Note: When `DATABASE_URL` is not set, the backend automatically uses a local SQLite database (`backend/raceguard.db`) for zero-friction development while using the exact same SQLAlchemy models as MySQL 8.0. Use **Option 2 (Docker Compose)** to run against live **MySQL 8.0 + Eclipse Mosquitto MQTT**.

### 1. Open the project in VS Code
```powershell
cd "C:\Users\Swanand Anarth\OneDrive\Desktop\projects\raceguard"
code .
```

### 2. Backend Setup (PowerShell)
```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt

# Train all ML, RUL, PyTorch LSTM & Isolation Forest models
python -m app.ml.train_all

# Run automated security & functional test suite
pytest -v

# Start Flask-SocketIO backend (http://localhost:5000)
python run.py
```

*(If PowerShell blocks `Activate.ps1`, run commands directly with `.\.venv\Scripts\python.exe` and `.\.venv\Scripts\pytest.exe`, or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.)*

### 3. Frontend Setup (New VS Code Terminal)
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open **http://localhost:5173** and sign in with any demo role account above!

---

## Option 2 — Full Stack with Docker Compose (MySQL 8.0 + MQTT + Backend + Frontend)

```powershell
cd "C:\Users\Swanand Anarth\OneDrive\Desktop\projects\raceguard"
Copy-Item .env.example .env
docker compose up --build
```

Services started:
- **Frontend Dashboard:** http://localhost:3000
- **Backend API & Socket.IO:** http://localhost:5000/api/health
- **MySQL 8.0 Database:** `localhost:3306` (`raceguard` / `raceguard_pass`)
- **Eclipse Mosquitto MQTT:** `localhost:1883` (`raceguard/telemetry/#`)

To stop and remove containers:
```powershell
docker compose down
```

---

## Enabling External LLM API for the RAG Assistant (Optional)

By default, RaceGuard uses its deterministic **Local Grounded RAG** engine so it works completely offline with zero API keys. To enable an OpenAI-compatible LLM backend, set these values in `.env`:

```env
LLM_API_KEY=your-api-key
LLM_API_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

---

## Sending Signed MQTT Telemetry Manually

With Docker Compose running, you can publish a signed telemetry frame to `raceguard/telemetry/RG-01` using `app.simulator.mqtt_publisher.MqttTelemetryPublisher` and watch it traverse Eclipse Mosquitto -> `mqtt_consumer.py` -> HMAC/Replay Gate -> Isolation Forest -> MySQL -> WebSocket Dashboard.
