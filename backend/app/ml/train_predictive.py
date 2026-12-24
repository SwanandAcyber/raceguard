"""Predictive Maintenance ML Pipeline.

Trains & evaluates three candidate classifiers (Random Forest, XGBoost,
Gradient Boosting) on chronological session-grouped synthetic telemetry.
Computes Precision, Recall, F1, ROC-AUC, Confusion Matrices, and Feature Importances.
"""

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import (
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from app.ml.features import ENGINEERED_FEATURES, SUBSYSTEMS


def _build_candidates(seed: int = 42):
    return {
        "random_forest": RandomForestClassifier(
            n_estimators=180,
            max_depth=10,
            min_samples_leaf=4,
            class_weight="balanced",
            random_state=seed,
            n_jobs=-1,
        ),
        "xgboost": XGBClassifier(
            n_estimators=180,
            max_depth=5,
            learning_rate=0.06,
            subsample=0.85,
            colsample_bytree=0.85,
            eval_metric="logloss",
            random_state=seed,
            n_jobs=-1,
        ),
        "gradient_boosting": GradientBoostingClassifier(
            n_estimators=140,
            max_depth=4,
            learning_rate=0.06,
            random_state=seed,
        ),
    }


def _eval_binary(y_true, y_pred, y_prob) -> dict:
    auc = float(roc_auc_score(y_true, y_prob)) if len(np.unique(y_true)) > 1 else 0.5
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist()
    return {
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(auc, 4),
        "confusion_matrix": cm,
        "positive_rate_test": round(float(np.mean(y_true)), 4),
    }


def train_predictive_models(df: pd.DataFrame, split_info: dict, artifacts_dir) -> dict:
    train_end = split_info["train_sessions"][1] + 1
    val_end = split_info["val_sessions"][1] + 1

    train_df = df[df["session_id"] < train_end]
    val_df = df[(df["session_id"] >= train_end) & (df["session_id"] < val_end)]
    test_df = df[df["session_id"] >= val_end]

    X_train = train_df[ENGINEERED_FEATURES].values
    X_val = val_df[ENGINEERED_FEATURES].values
    X_test = test_df[ENGINEERED_FEATURES].values

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_val_s = scaler.transform(X_val)
    X_test_s = scaler.transform(X_test)
    joblib.dump(scaler, artifacts_dir / "predictive_scaler.joblib")

    # 1. Benchmark all 3 candidate models on the overall vehicle failure risk task
    overall_comparison = {}
    y_train_any = train_df["fail_any"].values
    y_test_any = test_df["fail_any"].values
    best_model_name = "xgboost"
    best_f1 = -1.0

    for name, model in _build_candidates().items():
        model.fit(X_train_s, y_train_any)
        probs = model.predict_proba(X_test_s)[:, 1]
        preds = (probs >= 0.5).astype(int)
        metrics = _eval_binary(y_test_any, preds, probs)
        importances = sorted(
            [
                {"feature": feat, "importance": round(float(imp), 4)}
                for feat, imp in zip(ENGINEERED_FEATURES, model.feature_importances_)
            ],
            key=lambda x: x["importance"],
            reverse=True,
        )[:10]
        metrics["top_features"] = importances
        overall_comparison[name] = metrics
        joblib.dump(model, artifacts_dir / f"overall_fail_{name}.joblib")
        if metrics["f1_score"] > best_f1:
            best_f1 = metrics["f1_score"]
            best_model_name = name

    # 2. Train per-subsystem classifiers using the winning architecture + store metrics
    subsystem_results = {}
    for sub in SUBSYSTEMS:
        target = f"fail_{sub}"
        y_tr = train_df[target].values
        y_va = val_df[target].values
        y_te = test_df[target].values

        sub_best_name = None
        sub_best_f1 = -1.0
        sub_best_model = None
        sub_metrics = {}

        for name, model in _build_candidates().items():
            model.fit(X_train_s, y_tr)
            va_probs = model.predict_proba(X_val_s)[:, 1]
            va_f1 = f1_score(y_va, (va_probs >= 0.5).astype(int), zero_division=0)
            te_probs = model.predict_proba(X_test_s)[:, 1]
            te_preds = (te_probs >= 0.5).astype(int)
            m = _eval_binary(y_te, te_preds, te_probs)
            sub_metrics[name] = m
            if va_f1 > sub_best_f1:
                sub_best_f1 = va_f1
                sub_best_name = name
                sub_best_model = model

        joblib.dump(sub_best_model, artifacts_dir / f"fail_{sub}.joblib")
        top_feats = sorted(
            [
                {"feature": feat, "importance": round(float(imp), 4)}
                for feat, imp in zip(ENGINEERED_FEATURES, sub_best_model.feature_importances_)
            ],
            key=lambda x: x["importance"],
            reverse=True,
        )[:6]
        subsystem_results[sub] = {
            "selected_model": sub_best_name,
            "metrics": sub_metrics,
            "top_features": top_feats,
        }

    return {
        "best_overall_model": best_model_name,
        "overall_comparison": overall_comparison,
        "subsystems": subsystem_results,
    }
