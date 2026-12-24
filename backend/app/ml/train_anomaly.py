"""Isolation Forest anomaly detection training on normal baseline telemetry."""

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from app.ml.features import RAW_SENSORS


def train_anomaly_detector(df: pd.DataFrame, split_info: dict, artifacts_dir) -> dict:
    train_end = split_info["train_sessions"][1] + 1
    test_start = split_info["test_sessions"][0]

    train_normal = df[(df["session_id"] < train_end) & (df["is_normal_baseline"] == 1)]
    if len(train_normal) < 200:
        train_normal = df[df["session_id"] < train_end]

    scaler = StandardScaler()
    X_norm = scaler.fit_transform(train_normal[RAW_SENSORS].values)

    iso = IsolationForest(
        n_estimators=200,
        contamination=0.04,
        max_samples="auto",
        random_state=42,
        n_jobs=-1,
    )
    iso.fit(X_norm)

    # Evaluate on held-out test split (normal vs faulted rows)
    test_df = df[df["session_id"] >= test_start]
    X_test = scaler.transform(test_df[RAW_SENSORS].values)
    preds = iso.predict(X_test)  # -1 = anomaly, 1 = normal
    scores = -iso.decision_function(X_test)  # higher = more anomalous

    normal_mask = test_df["is_normal_baseline"].values == 1
    fault_mask = test_df["fail_any"].values == 1
    normal_fpr = float(np.mean(preds[normal_mask] == -1)) if normal_mask.any() else 0.0
    fault_tpr = float(np.mean(preds[fault_mask] == -1)) if fault_mask.any() else 0.0

    joblib.dump({"model": iso, "scaler": scaler, "sensors": RAW_SENSORS}, artifacts_dir / "isolation_forest.joblib")

    return {
        "model": "IsolationForest",
        "training_normal_rows": int(len(train_normal)),
        "contamination": 0.04,
        "test_normal_false_positive_rate": round(normal_fpr, 4),
        "test_fault_detection_rate": round(fault_tpr, 4),
        "score_mean_normal": round(float(np.mean(scores[normal_mask])), 4) if normal_mask.any() else 0.0,
        "score_mean_fault": round(float(np.mean(scores[fault_mask])), 4) if fault_mask.any() else 0.0,
    }
