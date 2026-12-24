# RaceGuard — Demonstration Video Script (5–7 Minutes)

## Scene 1: Introduction & System Architecture (0:00 – 0:45)
- **Visual:** Open `docs/ARCHITECTURE.md` showing the system diagram and ER diagram, then show the RaceGuard Sign-In page.
- **Narration:**
  > "RaceGuard is an AI-powered motorsport reliability and cybersecurity intelligence platform built as an integrated engineering system. It monitors simulated racing vehicle telemetry, predicts mechanical risk and Remaining Useful Life across five subsystems, detects cyber tampering using HMAC-SHA256 and Isolation Forest anomaly detection, and grounds an engineering assistant in live database records. All telemetry is explicitly labeled as simulated synthetic data — never real F1 telemetry."

## Scene 2: Authentication, RBAC & Vehicle Overview (0:45 – 1:45)
- **Visual:** Sign in as `engineer` (`Engineer@2026!`) -> lands on **Vehicle Overview**.
- **Actions:** Point out the dark charcoal motorsport UI, `SIMULATED DATA` badge, WS status pill, live Plotly charts (Engine/Coolant temp, Oil/Vibration, Brake/Hydraulic, RPM/Voltage), and the 5-component health matrix.
- **Actions:** Switch simulator scenario to `cooling_fault`, set severity to `0.8`, click **Apply Config** -> **Start Live Stream**. Watch telemetry charts and component health respond in real time over WebSockets.

## Scene 3: Predictive Maintenance & RUL Engine (1:45 – 3:00)
- **Visual:** Navigate to **Predictive Maint.**
- **Narration & Actions:**
  - Show component failure probabilities and RUL estimates with ±90% uncertainty intervals.
  - Walk through the chronological **Classifier Benchmark** (`Random Forest`, `XGBoost`, `Gradient Boosting`) with Precision, Recall, F1, ROC-AUC, and Confusion Matrix heatmap.
  - Walk through the **RUL Regressor Benchmark** including the **PyTorch 2-layer LSTM** sequence model.
  - Point out the top contributing telemetry features and update a maintenance recommendation from `open` to `acknowledged`.
  - Emphasize the synthetic validation disclaimer.

## Scene 4: Cybersecurity Centre & Controlled Attack Simulator (3:00 – 4:15)
- **Visual:** Navigate to **Cybersecurity**.
- **Actions:**
  - Show the **Incidents by Attack Vector** bar chart and **Physical vs. Cyber Classification** donut chart.
  - Run safe local attacks one by one: **Invalid HMAC Signature**, **In-Transit Data Tampering**, **Replay Attack**, and **Physically Impossible Sensor Spoofing**.
  - Show how forged/replayed packets are rejected at the ingestion gate (`401` / `409`), while valid-HMAC spoofed readings are classified as `CYBER_SUSPECTED` rather than mechanical failure.
  - Mention RBAC: sign out or reference how `viewer` is blocked (`403 Forbidden`) from audit logs and attack simulation.

## Scene 5: Digital Twin Simulator (4:15 – 5:00)
- **Visual:** Navigate to **Digital Twin**.
- **Actions:** Click **Radiator Blockage (+18°C Engine)** and then **Gradual Component Degradation (90h)**. Show the side-by-side Plotly bar chart, radar comparison, and scenario matrix showing health delta, failure probability delta, and RUL shift. Note it is a simplified software model.

## Scene 6: Grounded AI Assistant & PDF Reports (5:00 – 6:15)
- **Visual:** Navigate to **AI Assistant**.
- **Actions:** Click *"Which component currently has the highest risk?"* and *"Is this a mechanical anomaly or a suspected cyber incident?"*. Point out the **Retrieved Evidence Citations** listing exact table names, record IDs, and timestamps. Mention external LLM API support with local deterministic RAG fallback.
- **Visual:** Navigate to **Reports** -> click **Export PDF Report** for Executive, Security, and ML reports and open one downloaded PDF.

## Scene 7: Automated Tests & Docker Deployment (6:15 – 6:45)
- **Visual:** VS Code terminal showing `pytest` passing security & functional tests and `docker-compose.yml` running MySQL 8.0, Eclipse Mosquitto MQTT, Flask backend, and React/Nginx frontend.
