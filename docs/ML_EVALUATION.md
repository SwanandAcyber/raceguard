# RaceGuard — ML & RUL Model Evaluation Report

> **Generated:** 2026-12-19T16:04:54.147062Z
> **Validation Disclaimer:** All models were trained and evaluated exclusively on **synthetically generated telemetry** using chronological session-grouped splits. These are demonstration models and are **not** validated predictors of real-world mechanical failure.

## 1. Dataset & Leakage Prevention

- **Total Synthetic Sessions:** 75 (90 timesteps/session = 6750 rows)
- **Chronological Train Sessions:** 0–51 (4680 rows)
- **Validation Sessions:** 52–62 (990 rows)
- **Held-Out Test Sessions:** 63–74 (1080 rows)
- **Leakage Controls:** Session-grouped chronological split; `StandardScaler` fit strictly on training split; rolling windows computed per session.

## 2. Predictive Maintenance — Classifier Comparison (Overall Failure Risk)

| Model | Precision | Recall | F1-Score | ROC-AUC | Confusion Matrix `[[TN,FP],[FN,TP]]` |
|---|---:|---:|---:|---:|---|
| `random_forest` **(best)** | 0.9819 | 0.9368 | 0.9588 | 0.9987 | `[[903, 3], [11, 163]]` |
| `xgboost` | 0.9745 | 0.8793 | 0.9245 | 0.9979 | `[[902, 4], [21, 153]]` |
| `gradient_boosting` | 0.9867 | 0.8506 | 0.9136 | 0.9977 | `[[904, 2], [26, 148]]` |

### Per-Subsystem Selected Models (Test Set)

| Subsystem | Selected Model | Precision | Recall | F1-Score | ROC-AUC |
|---|---|---:|---:|---:|---:|
| `cooling_system` | `random_forest` | 1.0000 | 0.7708 | 0.8706 | 0.9999 |
| `braking_system` | `xgboost` | 0.9200 | 1.0000 | 0.9583 | 0.9998 |
| `engine_sensors` | `xgboost` | 1.0000 | 0.9231 | 0.9600 | 1.0000 |
| `hydraulic_system` | `xgboost` | 1.0000 | 0.6000 | 0.7500 | 0.9993 |
| `electrical_system` | `gradient_boosting` | 1.0000 | 0.9574 | 0.9783 | 0.9894 |

## 3. Remaining Useful Life (RUL) — Model Comparison (Min Vehicle RUL)

| Model | MAE (hours) | RMSE (hours) | R² Score |
|---|---:|---:|---:|
| `ridge_regression` | 3.871 | 5.101 | 0.8956 |
| `random_forest` | 2.530 | 3.310 | 0.9560 |
| `xgboost` **(best)** | 2.456 | 3.091 | 0.9617 |
| `pytorch_lstm` | 2.305 | 2.788 | 0.9688 |

### Per-Subsystem RUL Ensemble (RF + XGBoost)

| Subsystem | MAE (hours) | RMSE (hours) | R² | Residual Std (hours) |
|---|---:|---:|---:|---:|
| `cooling_system` | 3.264 | 4.560 | 0.9133 | 4.509 |
| `braking_system` | 2.186 | 2.719 | 0.9329 | 2.695 |
| `engine_sensors` | 2.364 | 2.865 | 0.9475 | 2.864 |
| `hydraulic_system` | 2.202 | 2.675 | 0.9534 | 2.671 |
| `electrical_system` | 2.754 | 3.326 | 0.9629 | 3.326 |

## 4. Isolation Forest Anomaly Detection

- **Normal Baseline Training Rows:** 810
- **Test Normal False Positive Rate:** 0.0867
- **Test Fault Detection Rate:** 0.7874
- **Mean Score (Normal vs Fault):** -0.0742 vs 0.0389

## 5. Known Limitations

1. Synthetic degradation curves follow smooth parametric formulas; real motorsport components exhibit stochastic thermal shock, fatigue cracks, and driver-induced transients.
2. Absolute failure probabilities and RUL hour figures must be recalibrated against real bench/track teardown data before operational use.
3. The PyTorch LSTM demonstrates sequence modeling over 12-step windows; longer telemetry histories improve trend sensitivity.
