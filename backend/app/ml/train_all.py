"""Complete ML & RUL training entrypoint + Markdown evaluation report builder.

Run from backend/:
    python -m app.ml.train_all
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from app.ml.dataset import generate_synthetic_dataset
from app.ml.train_predictive import train_predictive_models
from app.ml.train_rul import train_rul_models
from app.ml.train_anomaly import train_anomaly_detector


def _write_ml_eval_markdown(report: dict, out_path: Path):
    lines = [
        "# RaceGuard — ML & RUL Model Evaluation Report",
        "",
        f"> **Generated:** {report['generated_at']}",
        "> **Validation Disclaimer:** All models were trained and evaluated exclusively on **synthetically generated telemetry** using chronological session-grouped splits. These are demonstration models and are **not** validated predictors of real-world mechanical failure.",
        "",
        "## 1. Dataset & Leakage Prevention",
        "",
        f"- **Total Synthetic Sessions:** {report['dataset']['n_sessions']} ({report['dataset']['steps_per_session']} timesteps/session = {report['dataset']['total_rows']} rows)",
        f"- **Chronological Train Sessions:** {report['dataset']['train_sessions'][0]}–{report['dataset']['train_sessions'][1]} ({report['dataset']['train_rows']} rows)",
        f"- **Validation Sessions:** {report['dataset']['val_sessions'][0]}–{report['dataset']['val_sessions'][1]} ({report['dataset']['val_rows']} rows)",
        f"- **Held-Out Test Sessions:** {report['dataset']['test_sessions'][0]}–{report['dataset']['test_sessions'][1]} ({report['dataset']['test_rows']} rows)",
        "- **Leakage Controls:** Session-grouped chronological split; `StandardScaler` fit strictly on training split; rolling windows computed per session.",
        "",
        "## 2. Predictive Maintenance — Classifier Comparison (Overall Failure Risk)",
        "",
        "| Model | Precision | Recall | F1-Score | ROC-AUC | Confusion Matrix `[[TN,FP],[FN,TP]]` |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for name, m in report["predictive"]["overall_comparison"].items():
        badge = " **(best)**" if name == report["predictive"]["best_overall_model"] else ""
        lines.append(
            f"| `{name}`{badge} | {m['precision']:.4f} | {m['recall']:.4f} | {m['f1_score']:.4f} | {m['roc_auc']:.4f} | `{m['confusion_matrix']}` |"
        )

    lines.extend([
        "",
        "### Per-Subsystem Selected Models (Test Set)",
        "",
        "| Subsystem | Selected Model | Precision | Recall | F1-Score | ROC-AUC |",
        "|---|---|---:|---:|---:|---:|",
    ])
    for sub, info in report["predictive"]["subsystems"].items():
        sel = info["selected_model"]
        m = info["metrics"][sel]
        lines.append(f"| `{sub}` | `{sel}` | {m['precision']:.4f} | {m['recall']:.4f} | {m['f1_score']:.4f} | {m['roc_auc']:.4f} |")

    lines.extend([
        "",
        "## 3. Remaining Useful Life (RUL) — Model Comparison (Min Vehicle RUL)",
        "",
        "| Model | MAE (hours) | RMSE (hours) | R² Score |",
        "|---|---:|---:|---:|",
    ])
    for name, m in report["rul"]["overall_comparison"].items():
        badge = " **(best)**" if name == report["rul"]["best_overall_model"] else ""
        lines.append(f"| `{name}`{badge} | {m['mae_hours']:.3f} | {m['rmse_hours']:.3f} | {m['r2_score']:.4f} |")

    lines.extend([
        "",
        "### Per-Subsystem RUL Ensemble (RF + XGBoost)",
        "",
        "| Subsystem | MAE (hours) | RMSE (hours) | R² | Residual Std (hours) |",
        "|---|---:|---:|---:|---:|",
    ])
    for sub, info in report["rul"]["subsystems"].items():
        m = info["ensemble"]
        lines.append(f"| `{sub}` | {m['mae_hours']:.3f} | {m['rmse_hours']:.3f} | {m['r2_score']:.4f} | {info['residual_std_hours']:.3f} |")

    anom = report["anomaly_detection"]
    lines.extend([
        "",
        "## 4. Isolation Forest Anomaly Detection",
        "",
        f"- **Normal Baseline Training Rows:** {anom['training_normal_rows']}",
        f"- **Test Normal False Positive Rate:** {anom['test_normal_false_positive_rate']:.4f}",
        f"- **Test Fault Detection Rate:** {anom['test_fault_detection_rate']:.4f}",
        f"- **Mean Score (Normal vs Fault):** {anom['score_mean_normal']:.4f} vs {anom['score_mean_fault']:.4f}",
        "",
        "## 5. Known Limitations",
        "",
        "1. Synthetic degradation curves follow smooth parametric formulas; real motorsport components exhibit stochastic thermal shock, fatigue cracks, and driver-induced transients.",
        "2. Absolute failure probabilities and RUL hour figures must be recalibrated against real bench/track teardown data before operational use.",
        "3. The PyTorch LSTM demonstrates sequence modeling over 12-step windows; longer telemetry histories improve trend sensitivity.",
    ])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    backend_dir = Path(__file__).resolve().parents[2]
    artifacts_dir = backend_dir / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    docs_dir = backend_dir.parent / "docs"

    print("[RaceGuard ML] Generating chronological synthetic dataset...")
    df, split_info = generate_synthetic_dataset(n_sessions=75, steps_per_session=90, seed=42)

    print("[RaceGuard ML] Training Predictive Maintenance classifiers (RF / XGBoost / GBDT)...")
    pred_report = train_predictive_models(df, split_info, artifacts_dir)

    print("[RaceGuard ML] Training RUL models (Ridge / RF / XGBoost / PyTorch LSTM)...")
    rul_report = train_rul_models(df, split_info, artifacts_dir)

    print("[RaceGuard ML] Training Isolation Forest anomaly detector...")
    anom_report = train_anomaly_detector(df, split_info, artifacts_dir)

    full_report = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "validation_status": "SYNTHETIC_DEMONSTRATION",
        "disclaimer": "Metrics reflect performance on synthetically generated run-to-failure telemetry only.",
        "dataset": split_info,
        "predictive": pred_report,
        "rul": rul_report,
        "anomaly_detection": anom_report,
    }

    (artifacts_dir / "model_report.json").write_text(json.dumps(full_report, indent=2), encoding="utf-8")
    _write_ml_eval_markdown(full_report, docs_dir / "ML_EVALUATION.md")
    print("[RaceGuard ML] Done! Artifacts saved to:", artifacts_dir)
    print(f"  Best overall classifier : {pred_report['best_overall_model']}")
    print(f"  Best overall RUL model  : {rul_report['best_overall_model']}")
    print(f"  PyTorch LSTM RMSE       : {rul_report['overall_comparison']['pytorch_lstm']['rmse_hours']} hrs")


if __name__ == "__main__":
    main()
