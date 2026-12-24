"""Domain-specific feature engineering for RaceGuard ML & RUL pipelines.

Designed identically for batch training DataFrames and real-time inference
so there is zero training/serving skew and zero data leakage.
"""

import numpy as np
import pandas as pd

RAW_SENSORS = [
    "engine_temp",
    "oil_pressure",
    "coolant_temp",
    "rpm",
    "vehicle_speed",
    "vibration",
    "brake_temp",
    "hydraulic_pressure",
    "battery_voltage",
    "operating_hours",
]

ENGINEERED_FEATURES = [
    *RAW_SENSORS,
    "thermal_delta",
    "temp_per_rpm",
    "oil_pressure_per_rpm",
    "vibration_per_rpm",
    "brake_thermal_load",
    "hydraulic_margin",
    "voltage_sag",
    "operating_hours_ratio",
    "eng_temp_roll_mean",
    "eng_temp_roll_std",
    "oil_press_roll_mean",
    "vibration_roll_mean",
    "brake_temp_roll_mean",
    "hyd_press_roll_mean",
    "batt_volt_roll_mean",
    "eng_temp_trend",
    "oil_press_trend",
    "vibration_trend",
]

SUBSYSTEMS = [
    "cooling_system",
    "braking_system",
    "engine_sensors",
    "hydraulic_system",
    "electrical_system",
]

RATED_LIFE_HOURS = {
    "cooling_system": 120.0,
    "braking_system": 95.0,
    "engine_sensors": 110.0,
    "hydraulic_system": 105.0,
    "electrical_system": 130.0,
}


def engineer_dataframe_features(df: pd.DataFrame, group_col: str | None = "session_id", window: int = 8) -> pd.DataFrame:
    """Add physics-informed & rolling temporal features without cross-session leakage."""
    out = df.copy()
    rpm_safe = np.maximum(out["rpm"].astype(float), 1000.0) / 1000.0

    out["thermal_delta"] = out["engine_temp"] - out["coolant_temp"]
    out["temp_per_rpm"] = out["engine_temp"] / rpm_safe
    out["oil_pressure_per_rpm"] = out["oil_pressure"] / rpm_safe
    out["vibration_per_rpm"] = out["vibration"] / rpm_safe
    out["brake_thermal_load"] = out["brake_temp"] * np.maximum(out["vehicle_speed"], 1.0) / 10000.0
    out["hydraulic_margin"] = out["hydraulic_pressure"] - 140.0
    out["voltage_sag"] = 13.8 - out["battery_voltage"]
    out["operating_hours_ratio"] = np.clip(out["operating_hours"] / 120.0, 0.0, 1.5)

    def _compute_group(g: pd.DataFrame) -> pd.DataFrame:
        g = g.copy()
        g["eng_temp_roll_mean"] = g["engine_temp"].rolling(window, min_periods=1).mean()
        g["eng_temp_roll_std"] = g["engine_temp"].rolling(window, min_periods=1).std().fillna(0.0)
        g["oil_press_roll_mean"] = g["oil_pressure"].rolling(window, min_periods=1).mean()
        g["vibration_roll_mean"] = g["vibration"].rolling(window, min_periods=1).mean()
        g["brake_temp_roll_mean"] = g["brake_temp"].rolling(window, min_periods=1).mean()
        g["hyd_press_roll_mean"] = g["hydraulic_pressure"].rolling(window, min_periods=1).mean()
        g["batt_volt_roll_mean"] = g["battery_voltage"].rolling(window, min_periods=1).mean()
        g["eng_temp_trend"] = g["engine_temp"].diff(periods=min(5, max(1, len(g) - 1))).fillna(0.0)
        g["oil_press_trend"] = g["oil_pressure"].diff(periods=min(5, max(1, len(g) - 1))).fillna(0.0)
        g["vibration_trend"] = g["vibration"].diff(periods=min(5, max(1, len(g) - 1))).fillna(0.0)
        return g

    if group_col and group_col in out.columns:
        parts = [_compute_group(grp) for _, grp in out.groupby(group_col, sort=False)]
        out = pd.concat(parts, axis=0).loc[out.index]
    else:
        out = _compute_group(out)

    return out


def engineer_single_sample(current: dict, history: list[dict] | None = None, window: int = 8) -> pd.DataFrame:
    """Build a single-row engineered feature DataFrame matching training schema."""
    rows = []
    if history:
        rows.extend([{k: float(h.get(k, current.get(k, 0.0))) for k in RAW_SENSORS} for h in history[-(window - 1) :]])
    rows.append({k: float(current.get(k, 0.0)) for k in RAW_SENSORS})
    df = pd.DataFrame(rows)
    engineered = engineer_dataframe_features(df, group_col=None, window=window)
    return engineered.iloc[[-1]][ENGINEERED_FEATURES]
