"""Simplified software Digital Twin Simulator for RaceGuard.

Allows engineers to perturb operating conditions and evaluate coupled
thermal, pressure, vibration, and component health/RUL responses compared
against the live baseline.

DISCLAIMER: This is a simplified software model for demonstration ONLY.
It is NOT a physically validated Formula 1 vehicle simulation.
"""

from app.ml.inference import model_registry

DEFAULT_BASELINE = {
    "engine_temp": 95.5,
    "oil_pressure": 4.25,
    "coolant_temp": 84.5,
    "rpm": 11200.0,
    "vehicle_speed": 265.0,
    "vibration": 2.05,
    "brake_temp": 510.0,
    "hydraulic_pressure": 184.0,
    "battery_voltage": 13.52,
    "operating_hours": 36.0,
}

PRESET_SCENARIOS = [
    {
        "id": "nominal",
        "name": "Nominal Race Pace",
        "description": "Standard dry-track race equilibrium with no induced stress.",
        "deltas": {},
    },
    {
        "id": "thermal_spike",
        "name": "Radiator Blockage (+18°C Engine)",
        "description": "Simulates cooling duct debris elevating engine & coolant temperatures.",
        "deltas": {"engine_temp_delta": 18.0, "coolant_temp_delta": 14.0, "oil_pressure_delta": -0.6},
    },
    {
        "id": "oil_pressure_drop",
        "name": "Lubrication Pressure Drop",
        "description": "Simulates pump wear or oil aeration lowering oil pressure and increasing vibration.",
        "deltas": {"oil_pressure_delta": -1.75, "vibration_delta": 1.6, "engine_temp_delta": 8.5},
    },
    {
        "id": "severe_vibration",
        "name": "Power Unit Imbalance (Vibration)",
        "description": "Introduces abnormal harmonic vibration across engine mounts and sensors.",
        "deltas": {"vibration_delta": 3.4, "oil_pressure_delta": -0.75, "engine_temp_delta": 6.0},
    },
    {
        "id": "heavy_braking_fade",
        "name": "Heavy Braking & Hydraulic Load",
        "description": "Elevates brake disc temperature and drops hydraulic line pressure.",
        "deltas": {"brake_temp_delta": 310.0, "hydraulic_pressure_delta": -48.0, "vibration_delta": 0.9},
    },
    {
        "id": "end_of_life_wear",
        "name": "Gradual Component Degradation (90h)",
        "description": "Advances operating hours and simulates multi-subsystem wear.",
        "deltas": {
            "operating_hours_delta": 54.0,
            "engine_temp_delta": 10.0,
            "oil_pressure_delta": -0.9,
            "vibration_delta": 1.8,
            "brake_temp_delta": 140.0,
            "hydraulic_pressure_delta": -26.0,
            "battery_voltage_delta": -0.95,
        },
    },
]


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(v)))


def run_twin_simulation(baseline: dict | None, deltas: dict) -> dict:
    base = {**DEFAULT_BASELINE, **(baseline or {})}

    # Coupled software physics adjustments
    eng_d = float(deltas.get("engine_temp_delta", 0.0))
    cool_d = float(deltas.get("coolant_temp_delta", 0.0)) + eng_d * 0.42
    oil_d = float(deltas.get("oil_pressure_delta", 0.0)) - max(0.0, eng_d) * 0.025
    vib_d = float(deltas.get("vibration_delta", 0.0)) + max(0.0, -oil_d) * 0.35
    brake_d = float(deltas.get("brake_temp_delta", 0.0))
    hyd_d = float(deltas.get("hydraulic_pressure_delta", 0.0))
    volt_d = float(deltas.get("battery_voltage_delta", 0.0))
    hrs_d = float(deltas.get("operating_hours_delta", 0.0))
    rpm_d = float(deltas.get("rpm_delta", 0.0))

    simulated = {
        "engine_temp": round(_clamp(base["engine_temp"] + eng_d, 45.0, 140.0), 2),
        "coolant_temp": round(_clamp(base["coolant_temp"] + cool_d, 40.0, 126.0), 2),
        "oil_pressure": round(_clamp(base["oil_pressure"] + oil_d, 0.8, 7.2), 2),
        "rpm": round(_clamp(base["rpm"] + rpm_d, 3000.0, 15000.0), 1),
        "vehicle_speed": round(_clamp(base["vehicle_speed"] + (rpm_d / 14500.0) * 320.0, 50.0, 350.0), 2),
        "vibration": round(_clamp(base["vibration"] + vib_d, 0.2, 9.8), 3),
        "brake_temp": round(_clamp(base["brake_temp"] + brake_d, 120.0, 1140.0), 2),
        "hydraulic_pressure": round(_clamp(base["hydraulic_pressure"] + hyd_d, 78.0, 230.0), 2),
        "battery_voltage": round(_clamp(base["battery_voltage"] + volt_d, 9.8, 14.9), 3),
        "operating_hours": round(_clamp(base["operating_hours"] + hrs_d, 0.0, 125.0), 2),
    }

    base_preds = model_registry.predict_all_components(base, [base])
    sim_preds = model_registry.predict_all_components(simulated, [base, simulated])

    comparisons = []
    for sub in sorted(base_preds.keys()):
        b = base_preds[sub]
        s = sim_preds[sub]
        comparisons.append(
            {
                "subsystem": sub,
                "baseline_health": b["health_score"],
                "simulated_health": s["health_score"],
                "health_delta": round(s["health_score"] - b["health_score"], 2),
                "baseline_failure_prob": b["failure_probability"],
                "simulated_failure_prob": s["failure_probability"],
                "failure_prob_delta": round(s["failure_probability"] - b["failure_probability"], 4),
                "baseline_rul_hours": b["rul_hours"],
                "simulated_rul_hours": s["rul_hours"],
                "rul_delta_hours": round(s["rul_hours"] - b["rul_hours"], 2),
                "baseline_risk": b["risk_class"],
                "simulated_risk": s["risk_class"],
                "inspection_priority": s["inspection_priority"],
            }
        )

    base_overall = round(sum(c["baseline_health"] for c in comparisons) / max(1, len(comparisons)), 2)
    sim_overall = round(sum(c["simulated_health"] for c in comparisons) / max(1, len(comparisons)), 2)

    return {
        "disclaimer": "Simplified software digital twin model using synthetic ML estimators; NOT a physically validated F1 simulation.",
        "baseline_telemetry": base,
        "simulated_telemetry": simulated,
        "overall_health": {
            "baseline": base_overall,
            "simulated": sim_overall,
            "delta": round(sim_overall - base_overall, 2),
        },
        "subsystem_comparison": comparisons,
    }
