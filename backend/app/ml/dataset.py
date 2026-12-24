"""Chronological synthetic run-to-failure dataset generator.

Generates realistic multi-session trajectories across all 5 racing vehicle
subsystems with explicit session IDs so train/val/test splits are strictly
chronological and session-grouped (zero data leakage).

DISCLAIMER: Synthetic demonstration data ONLY. Not real F1 vehicle telemetry.
"""

import math
import numpy as np
import pandas as pd
from app.ml.features import engineer_dataframe_features, SUBSYSTEMS, RATED_LIFE_HOURS


def generate_synthetic_dataset(n_sessions: int = 75, steps_per_session: int = 90, seed: int = 42) -> tuple[pd.DataFrame, dict]:
    rng = np.random.default_rng(seed)
    rows = []
    conditions = [
        ("qualifying", 1.07, 4.0, 1.15),
        ("race_pace", 1.0, 0.0, 1.0),
        ("safety_car", 0.62, -7.5, 0.55),
        ("wet_track", 0.89, -4.5, 0.78),
        ("high_ambient", 1.02, 8.5, 1.12),
    ]

    for s_idx in range(n_sessions):
        cond_name, rpm_m, temp_off, brake_m = conditions[s_idx % len(conditions)]
        # Assign a dominant fault mode for ~65% of sessions, normal aging for ~35%
        if s_idx % 3 == 0:
            fault_mode = "healthy_aging"
        else:
            fault_mode = SUBSYSTEMS[s_idx % len(SUBSYSTEMS)]

        # Each session represents a vehicle progressing across operating life
        base_hours = float(rng.uniform(4.0, 92.0))
        life_span = float(rng.uniform(22.0, 48.0))
        ambient = float(rng.uniform(18.0, 39.0))
        amb_bias = (ambient - 26.0) * 0.35

        # Session-level failure progression offset
        fault_onset = float(rng.uniform(0.32, 0.62))
        fault_intensity = float(rng.uniform(0.7, 1.25))

        for t in range(steps_per_session):
            frac = t / max(1, steps_per_session - 1)
            op_hours = min(125.0, base_hours + frac * life_span)
            life_ratio = min(1.0, op_hours / 120.0)

            phase = t * 0.43 + s_idx * 0.7
            throttle = 0.5 + 0.5 * math.sin(phase)
            braking = max(0.0, -math.cos(phase))

            deg_common = max(0.0, (life_ratio * 0.65) + frac * 0.25)
            fault_prog = max(0.0, (frac - fault_onset) / max(0.08, 1.0 - fault_onset)) if fault_mode != "healthy_aging" else 0.0
            fault_prog = min(1.3, fault_prog * fault_intensity)

            rpm = np.clip((8200.0 + 4600.0 * throttle) * rpm_m + rng.normal(0, 150), 3000.0, 14800.0)
            speed = np.clip((rpm / 14500.0) * 325.0 + rng.normal(0, 3.2), 50.0, 345.0)

            engine_temp = 90.0 + (rpm / 14500.0) * 11.0 + deg_common * 10.5 + temp_off + amb_bias + rng.normal(0, 0.9)
            coolant_temp = engine_temp - 11.0 + deg_common * 4.0 + rng.normal(0, 0.6)
            oil_pressure = 4.65 - (rpm / 14500.0) * 0.45 - deg_common * 1.1 + rng.normal(0, 0.09)
            vibration = 1.4 + (rpm / 14500.0) * 1.05 + deg_common * 1.7 + rng.normal(0, 0.11)
            brake_temp = (405.0 + 265.0 * braking) * brake_m + deg_common * 110.0 + amb_bias * 2.0 + rng.normal(0, 14.0)
            hydraulic_pressure = 188.0 - deg_common * 22.0 + rng.normal(0, 2.5)
            battery_voltage = 13.68 - deg_common * 0.72 + rng.normal(0, 0.08)

            # Subsystem-specific degradation & failure signatures
            sub_health = {}
            for sub in SUBSYSTEMS:
                stress = deg_common * 0.52 + (0.48 * fault_prog if fault_mode == sub else 0.0)
                sub_health[sub] = float(np.clip(100.0 * (1.0 - stress * 0.92), 2.0, 100.0))

            if fault_mode == "cooling_system":
                coolant_temp += 19.0 * fault_prog
                engine_temp += 21.0 * fault_prog
                oil_pressure -= 0.45 * fault_prog
            elif fault_mode == "braking_system":
                brake_temp += 300.0 * fault_prog
                vibration += 1.0 * fault_prog
            elif fault_mode == "engine_sensors":
                vibration += 3.2 * fault_prog
                oil_pressure -= 1.05 * fault_prog
                engine_temp += 9.0 * fault_prog
            elif fault_mode == "hydraulic_system":
                hydraulic_pressure -= 62.0 * fault_prog
                brake_temp += 50.0 * fault_prog
            elif fault_mode == "electrical_system":
                battery_voltage -= 2.35 * fault_prog
                rpm -= 350.0 * fault_prog

            engine_temp = float(np.clip(engine_temp, 45.0, 140.0))
            coolant_temp = float(np.clip(coolant_temp, 40.0, 126.0))
            oil_pressure = float(np.clip(oil_pressure, 0.8, 7.2))
            vibration = float(np.clip(vibration, 0.2, 9.8))
            brake_temp = float(np.clip(brake_temp, 120.0, 1140.0))
            hydraulic_pressure = float(np.clip(hydraulic_pressure, 78.0, 230.0))
            battery_voltage = float(np.clip(battery_voltage, 9.8, 14.9))

            row = {
                "session_id": s_idx,
                "step": t,
                "condition": cond_name,
                "fault_mode": fault_mode,
                "engine_temp": engine_temp,
                "oil_pressure": oil_pressure,
                "coolant_temp": coolant_temp,
                "rpm": float(rpm),
                "vehicle_speed": float(speed),
                "vibration": vibration,
                "brake_temp": brake_temp,
                "hydraulic_pressure": hydraulic_pressure,
                "battery_voltage": battery_voltage,
                "operating_hours": float(op_hours),
            }

            # Binary failure-risk labels & continuous RUL targets per subsystem
            for sub in SUBSYSTEMS:
                h = sub_health[sub]
                rated = RATED_LIFE_HOURS[sub]
                # Failure risk label: imminent risk if health < 48%
                row[f"fail_{sub}"] = int(h < 48.0)
                # Remaining useful life scales with component health and rated life
                rul = np.clip((h / 100.0) * rated * float(rng.uniform(0.95, 1.05)), 0.5, rated)
                row[f"rul_{sub}"] = float(rul)
                row[f"health_{sub}"] = h

            # Overall vehicle imminent failure label (any subsystem at risk)
            row["fail_any"] = int(any(row[f"fail_{sub}"] == 1 for sub in SUBSYSTEMS))
            row["min_rul"] = min(row[f"rul_{sub}"] for sub in SUBSYSTEMS)
            row["is_normal_baseline"] = int(fault_mode == "healthy_aging" and life_ratio < 0.55)
            rows.append(row)

    df = pd.DataFrame(rows)
    df = engineer_dataframe_features(df, group_col="session_id", window=8)

    # Strict chronological session-grouped split (70% train / 15% val / 15% test)
    train_end = int(n_sessions * 0.70)
    val_end = int(n_sessions * 0.85)
    split_info = {
        "n_sessions": n_sessions,
        "steps_per_session": steps_per_session,
        "total_rows": len(df),
        "train_sessions": [0, train_end - 1],
        "val_sessions": [train_end, val_end - 1],
        "test_sessions": [val_end, n_sessions - 1],
        "train_rows": int((df["session_id"] < train_end).sum()),
        "val_rows": int(((df["session_id"] >= train_end) & (df["session_id"] < val_end)).sum()),
        "test_rows": int((df["session_id"] >= val_end).sum()),
    }
    return df, split_info
