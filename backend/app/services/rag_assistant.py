"""Grounded AI Engineering Assistant using Hybrid RAG.

Retrieves live evidence from RaceGuard's stored records:
  - Latest verified telemetry records
  - Component health & status
  - Predictive maintenance failure predictions
  - RUL estimates & uncertainty bounds
  - Anomaly records (Physical vs Cyber)
  - Security incidents
  - Maintenance recommendations
  - Simulation sessions

If LLM_API_KEY is configured, calls the OpenAI-compatible chat endpoint with
strict grounding instructions. Otherwise, uses a deterministic evidence-grounded
local synthesis engine that cites exact record IDs & timestamps and never
invents sensor readings.
"""

import re
import requests
from flask import current_app
from app.models import (
    AnomalyRecord,
    Component,
    FailurePrediction,
    MaintenanceRecommendation,
    RulPrediction,
    SecurityIncident,
    SimulationSession,
    TelemetryRecord,
)


def _tokenize(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9_]+", text.lower()) if len(w) >= 2}


def retrieve_evidence(question: str) -> dict:
    """Gather structured live database records relevant to the engineer's question."""
    q_tokens = _tokenize(question)

    components = Component.query.order_by(Component.health_score.asc()).all()
    latest_telemetry = (
        TelemetryRecord.query.order_by(TelemetryRecord.recorded_at.desc(), TelemetryRecord.id.desc())
        .limit(8)
        .all()
    )
    sessions = SimulationSession.query.order_by(SimulationSession.started_at.desc()).limit(5).all()
    anomalies = AnomalyRecord.query.order_by(AnomalyRecord.detected_at.desc()).limit(10).all()
    incidents = SecurityIncident.query.order_by(SecurityIncident.detected_at.desc()).limit(10).all()
    recommendations = MaintenanceRecommendation.query.order_by(MaintenanceRecommendation.id.desc()).limit(10).all()

    latest_fail_preds = []
    latest_rul_preds = []
    for c in components:
        fp = (
            FailurePrediction.query.filter_by(component_id=c.id)
            .order_by(FailurePrediction.predicted_at.desc(), FailurePrediction.id.desc())
            .first()
        )
        rp = (
            RulPrediction.query.filter_by(component_id=c.id)
            .order_by(RulPrediction.predicted_at.desc(), RulPrediction.id.desc())
            .first()
        )
        if fp:
            latest_fail_preds.append(fp.to_dict())
        if rp:
            latest_rul_preds.append(rp.to_dict())

    latest_fail_preds.sort(key=lambda x: x["failure_probability"], reverse=True)
    latest_rul_preds.sort(key=lambda x: x["rul_hours"])

    # Score citations to surface the most relevant record references
    citations = []
    if latest_telemetry:
        t = latest_telemetry[0]
        citations.append(
            {
                "source_table": "telemetry_records",
                "record_id": t.id,
                "timestamp": t.recorded_at.isoformat() + "Z",
                "summary": (
                    f"Seq #{t.sequence_number} | Eng {t.engine_temp:.1f}°C, Oil {t.oil_pressure:.2f} bar, "
                    f"Cool {t.coolant_temp:.1f}°C, Vib {t.vibration:.2f} g, Brake {t.brake_temp:.0f}°C, "
                    f"Hyd {t.hydraulic_pressure:.1f} bar, Batt {t.battery_voltage:.2f}V (HMAC verified)"
                ),
            }
        )

    for fp in latest_fail_preds[:3]:
        citations.append(
            {
                "source_table": "failure_predictions",
                "record_id": fp["id"],
                "timestamp": fp["predicted_at"],
                "summary": f"{fp['component_name']}: {fp['failure_probability']*100:.1f}% risk ({fp['risk_class']}, {fp['model_name']}, synthetic demo)",
            }
        )

    for rp in latest_rul_preds[:2]:
        citations.append(
            {
                "source_table": "rul_predictions",
                "record_id": rp["id"],
                "timestamp": rp["predicted_at"],
                "summary": f"{rp['component_name']}: RUL {rp['rul_hours']:.1f}h [{rp['lower_bound_hours']:.1f}–{rp['upper_bound_hours']:.1f}h], priority={rp['inspection_priority']}",
            }
        )

    for a in anomalies[:3]:
        if not q_tokens or _tokenize(a.description + " " + a.anomaly_type + " " + a.classification) & q_tokens or len(citations) < 6:
            citations.append(
                {
                    "source_table": "anomaly_records",
                    "record_id": a.id,
                    "timestamp": a.detected_at.isoformat() + "Z",
                    "summary": f"[{a.classification}] {a.anomaly_type} (score={a.anomaly_score:.3f}, sev={a.severity})",
                }
            )

    for inc in incidents[:3]:
        if not q_tokens or _tokenize(inc.description + " " + inc.incident_type) & q_tokens or len(citations) < 8:
            citations.append(
                {
                    "source_table": "security_incidents",
                    "record_id": inc.id,
                    "timestamp": inc.detected_at.isoformat() + "Z",
                    "summary": f"[{inc.severity}] {inc.incident_type} from {inc.source_identifier} ({inc.status})",
                }
            )

    return {
        "components": [c.to_dict() for c in components],
        "latest_telemetry": [t.to_dict() for t in latest_telemetry],
        "sessions": [s.to_dict() for s in sessions],
        "failure_predictions": latest_fail_preds,
        "rul_predictions": latest_rul_preds,
        "anomalies": [a.to_dict() for a in anomalies],
        "security_incidents": [i.to_dict() for i in incidents],
        "recommendations": [r.to_dict() for r in recommendations],
        "citations": citations[:10],
    }


def _local_grounded_answer(question: str, ev: dict) -> str:
    q = question.lower()
    fps = ev["failure_predictions"]
    ruls = ev["rul_predictions"]
    comps = ev["components"]
    anoms = ev["anomalies"]
    incs = ev["security_incidents"]
    recs = ev["recommendations"]
    tel = ev["latest_telemetry"][0] if ev["latest_telemetry"] else None
    sessions = ev["sessions"]

    parts = []

    if any(k in q for k in ("highest risk", "worst", "inspect first", "priority", "which component")):
        if fps:
            top = fps[0]
            rul_match = next((r for r in ruls if r["component_id"] == top["component_id"]), None)
            parts.append(
                f"**Highest Current Predicted Risk:** `{top['component_name']}` ({top['subsystem']}) "
                f"with **{top['failure_probability']*100:.1f}%** predicted failure probability "
                f"(risk class: **{top['risk_class']}**, model: `{top['model_name']}`, record `failure_predictions#{top['id']}` at `{top['predicted_at']}`)."
            )
            if rul_match:
                parts.append(
                    f"**Estimated RUL:** **{rul_match['rul_hours']:.1f}h** "
                    f"(90% interval: `{rul_match['lower_bound_hours']:.1f}–{rul_match['upper_bound_hours']:.1f}h`, "
                    f"priority: **{rul_match['inspection_priority']}**, `rul_predictions#{rul_match['id']}`)."
                )
            feats = top.get("top_features") or []
            if feats:
                f_str = ", ".join(f"`{f['feature']}={f['value']}`" for f in feats[:3])
                parts.append(f"**Top Contributing Features:** {f_str}.")
        if comps:
            ranking = ", ".join(f"{c['name']} ({c['health_score']:.1f}%)" for c in comps[:5])
            parts.append(f"**Component Health Ranking (lowest first):** {ranking}.")

    if any(k in q for k in ("cooling", "coolant", "engine temp", "overheat", "thermal")):
        fp = next((f for f in fps if f["subsystem"] == "cooling_system"), None)
        if fp and tel:
            parts.append(
                f"**Cooling System Evidence:** Latest verified telemetry `telemetry_records#{tel['id']}` (`{tel['recorded_at']}`) "
                f"shows `engine_temp={tel['engine_temp']}°C` and `coolant_temp={tel['coolant_temp']}°C` "
                f"(delta `{tel['engine_temp'] - tel['coolant_temp']:.1f}°C`). "
                f"Latest model prediction `failure_predictions#{fp['id']}` assigns **{fp['failure_probability']*100:.1f}%** risk (**{fp['risk_class']}**)."
            )

    if any(k in q for k in ("vibration", "vib", "shake", "bearing")):
        vib_anoms = [a for a in anoms if "vib" in a["anomaly_type"] or "vib" in a["description"].lower()]
        if tel:
            parts.append(
                f"**Vibration Reading:** Latest verified `telemetry_records#{tel['id']}` (`{tel['recorded_at']}`) "
                f"records `vibration={tel['vibration']} g` at `rpm={tel['rpm']}` and `oil_pressure={tel['oil_pressure']} bar`."
            )
        if vib_anoms:
            va = vib_anoms[0]
            parts.append(
                f"**Latest Vibration Anomaly (`anomaly_records#{va['id']}`):** Classified as **{va['classification']}** "
                f"(severity: **{va['severity']}**, Isolation Forest score: `{va['anomaly_score']:.3f}`). {va['description']}"
            )
        else:
            parts.append("No dedicated vibration anomaly record is currently logged in the latest 10 anomaly entries.")

    if any(k in q for k in ("cyber", "security", "attack", "spoof", "replay", "hmac", "signature", "mechanical")):
        phys = [a for a in anoms if a["classification"] == "PHYSICAL_ANOMALY"]
        cyber = [a for a in anoms if a["classification"] == "CYBER_SUSPECTED"]
        parts.append(
            f"**Physical vs. Cyber Triage Summary:** Recent logs contain **{len(phys)}** `PHYSICAL_ANOMALY` event(s), "
            f"**{len(cyber)}** `CYBER_SUSPECTED` telemetry anomaly event(s), and **{len(incs)}** rejected/logged `security_incidents`."
        )
        if incs:
            top_inc = incs[0]
            parts.append(
                f"**Most Recent Security Incident (`security_incidents#{top_inc['id']}` at `{top_inc['detected_at']}`):** "
                f"`{top_inc['incident_type']}` — Severity **{top_inc['severity']}**, Source `{top_inc['source_identifier']}`, "
                f"Status `{top_inc['status']}`. {top_inc['description']}"
            )
        if phys and not incs:
            parts.append("Evidence currently favors a gradual mechanical/physical anomaly rather than a cyber tampering incident.")
        elif incs or cyber:
            parts.append(
                "Evidence shows active or recent cybersecurity integrity events (`HMAC`/replay/spoofing). "
                "Do **not** treat spoofed/unverified packets as mechanical faults."
            )

    if any(k in q for k in ("session", "history", "change", "trend", "over recent")):
        if sessions:
            sess_str = "; ".join(f"`{s['session_code']}` ({s['scenario_type']}, {s['track_condition']})" for s in sessions[:4])
            parts.append(f"**Recent Simulated Sessions:** {sess_str}.")
        if len(ev["latest_telemetry"]) >= 2:
            newest = ev["latest_telemetry"][0]
            oldest = ev["latest_telemetry"][-1]
            parts.append(
                f"**Short-Window Telemetry Delta** (`#{oldest['id']}` -> `#{newest['id']}`): "
                f"Engine temp `{oldest['engine_temp']}°C -> {newest['engine_temp']}°C`, "
                f"Oil press `{oldest['oil_pressure']} -> {newest['oil_pressure']} bar`, "
                f"Vibration `{oldest['vibration']} -> {newest['vibration']} g`, "
                f"Op hours `{oldest['operating_hours']} -> {newest['operating_hours']} h`."
            )

    if not parts:
        # General evidence-based status overview
        if fps and tel:
            top = fps[0]
            parts.append(
                f"**RaceGuard Live Snapshot** (as of `telemetry_records#{tel['id']}` at `{tel['recorded_at']}`): "
                f"Engine `{tel['engine_temp']}°C`, Coolant `{tel['coolant_temp']}°C`, Oil `{tel['oil_pressure']} bar`, "
                f"Vibration `{tel['vibration']} g`, Brake `{tel['brake_temp']}°C`, Hydraulic `{tel['hydraulic_pressure']} bar`, "
                f"Battery `{tel['battery_voltage']} V`."
            )
            parts.append(
                f"**Top Predicted Risk:** `{top['component_name']}` at **{top['failure_probability']*100:.1f}%** (**{top['risk_class']}**). "
                f"**Open Security Incidents:** {sum(1 for i in incs if i['status']=='open')}."
            )
        if recs:
            r0 = recs[0]
            parts.append(f"**Top Maintenance Recommendation (`#{r0['id']}`):** [{r0['priority']}] {r0['title']}.")

    parts.append(
        "\n> *Evidence Note: All readings above are retrieved directly from stored **simulated telemetry** records. "
        "ML failure probabilities and RUL estimates are **predictions on synthetic data**, not confirmed mechanical failures.*"
    )
    return "\n\n".join(parts)


def answer_engineering_question(question: str) -> dict:
    evidence = retrieve_evidence(question)
    api_key = current_app.config.get("LLM_API_KEY", "")
    base_url = current_app.config.get("LLM_API_BASE_URL", "https://api.openai.com/v1")
    model = current_app.config.get("LLM_MODEL", "gpt-4o-mini")

    if api_key:
        system_prompt = (
            "You are RaceGuard AI, a senior motorsport reliability and cybersecurity engineer. "
            "Answer ONLY using the provided JSON evidence from the database. "
            "Cite exact record IDs and timestamps. Never invent sensor readings. "
            "Clearly distinguish synthetic ML predictions from confirmed mechanical failures, "
            "and distinguish physical anomalies from cybersecurity incidents."
        )
        context_blob = {
            "components": evidence["components"],
            "latest_telemetry": evidence["latest_telemetry"][:3],
            "failure_predictions": evidence["failure_predictions"],
            "rul_predictions": evidence["rul_predictions"],
            "anomalies": evidence["anomalies"][:5],
            "security_incidents": evidence["security_incidents"][:5],
            "recommendations": evidence["recommendations"][:4],
        }
        try:
            resp = requests.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "temperature": 0.2,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"Question: {question}\n\nStored Evidence:\n{context_blob}"},
                    ],
                },
                timeout=20,
            )
            if resp.status_code == 200:
                answer = resp.json()["choices"][0]["message"]["content"]
                return {
                    "answer": answer,
                    "mode": "external_llm_rag",
                    "model": model,
                    "citations": evidence["citations"],
                }
        except Exception:
            pass

    return {
        "answer": _local_grounded_answer(question, evidence),
        "mode": "local_grounded_rag",
        "model": "raceguard-deterministic-rag-v1",
        "citations": evidence["citations"],
    }


def get_assistant_status() -> dict:
    api_key = bool(current_app.config.get("LLM_API_KEY", ""))
    return {
        "mode": "external_llm_rag" if api_key else "local_grounded_rag",
        "llm_configured": api_key,
        "llm_model": current_app.config.get("LLM_MODEL") if api_key else "raceguard-deterministic-rag-v1",
        "indexed_records": {
            "telemetry_records": TelemetryRecord.query.count(),
            "failure_predictions": FailurePrediction.query.count(),
            "rul_predictions": RulPrediction.query.count(),
            "anomaly_records": AnomalyRecord.query.count(),
            "security_incidents": SecurityIncident.query.count(),
            "maintenance_recommendations": MaintenanceRecommendation.query.count(),
        },
    }
