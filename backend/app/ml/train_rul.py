"""Remaining Useful Life (RUL) Estimation Pipeline.

Investigates and benchmarks 4 regression architectures on chronological
session-grouped synthetic telemetry:
  1. Ridge Regression (linear baseline)
  2. Random Forest Regressor
  3. XGBoost Regressor
  4. PyTorch 2-layer LSTM Sequence Regressor (sliding window = 12 timesteps)

Reports MAE, RMSE, R², and residual-based uncertainty intervals.
"""

import joblib
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler
from torch.utils.data import DataLoader, TensorDataset
from xgboost import XGBRegressor

from app.ml.features import ENGINEERED_FEATURES, SUBSYSTEMS, RAW_SENSORS

LSTM_SEQ_LEN = 12


class RulLSTM(nn.Module):
    def __init__(self, input_size: int, hidden_size: int = 48, num_layers: int = 2, dropout: float = 0.15):
        super().__init__()
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout,
        )
        self.head = nn.Sequential(
            nn.Linear(hidden_size, 24),
            nn.ReLU(),
            nn.Linear(24, 1),
        )

    def forward(self, x):
        out, _ = self.lstm(x)
        return self.head(out[:, -1, :]).squeeze(-1)


def _eval_reg(y_true, y_pred) -> dict:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred))
    return {
        "mae_hours": round(mae, 3),
        "rmse_hours": round(rmse, 3),
        "r2_score": round(r2, 4),
    }


def _build_sequences(df: pd.DataFrame, scaler: StandardScaler, target_col: str, seq_len: int = LSTM_SEQ_LEN):
    xs, ys = [], []
    for _, grp in df.groupby("session_id", sort=False):
        feats = scaler.transform(grp[RAW_SENSORS].values)
        targets = grp[target_col].values
        for i in range(len(grp)):
            if i + 1 < seq_len:
                pad = np.repeat(feats[0:1], seq_len - (i + 1), axis=0)
                seq = np.vstack([pad, feats[: i + 1]])
            else:
                seq = feats[i + 1 - seq_len : i + 1]
            xs.append(seq)
            ys.append(targets[i])
    return np.asarray(xs, dtype=np.float32), np.asarray(ys, dtype=np.float32)


def _train_lstm(train_df: pd.DataFrame, val_df: pd.DataFrame, test_df: pd.DataFrame, artifacts_dir) -> tuple[dict, float]:
    torch.manual_seed(42)
    seq_scaler = StandardScaler()
    seq_scaler.fit(train_df[RAW_SENSORS].values)
    joblib.dump(seq_scaler, artifacts_dir / "rul_lstm_scaler.joblib")

    X_tr, y_tr = _build_sequences(train_df, seq_scaler, "min_rul")
    X_va, y_va = _build_sequences(val_df, seq_scaler, "min_rul")
    X_te, y_te = _build_sequences(test_df, seq_scaler, "min_rul")

    # Scale targets lightly for stable convergence
    y_scale = 120.0
    train_loader = DataLoader(TensorDataset(torch.from_numpy(X_tr), torch.from_numpy(y_tr / y_scale)), batch_size=64, shuffle=True)

    device = torch.device("cpu")
    model = RulLSTM(input_size=len(RAW_SENSORS)).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=3e-3, weight_decay=1e-4)
    loss_fn = nn.MSELoss()

    best_val = float("inf")
    best_state = None
    for _epoch in range(14):
        model.train()
        for bx, by in train_loader:
            optimizer.zero_grad()
            pred = model(bx)
            loss = loss_fn(pred, by)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()

        model.eval()
        with torch.no_grad():
            va_pred = model(torch.from_numpy(X_va)).numpy() * y_scale
            va_rmse = float(np.sqrt(mean_squared_error(y_va, va_pred)))
            if va_rmse < best_val:
                best_val = va_rmse
                best_state = {k: v.clone() for k, v in model.state_dict().items()}

    if best_state:
        model.load_state_dict(best_state)
    torch.save(
        {"state_dict": model.state_dict(), "input_size": len(RAW_SENSORS), "seq_len": LSTM_SEQ_LEN, "y_scale": y_scale},
        artifacts_dir / "rul_lstm.pt",
    )

    model.eval()
    with torch.no_grad():
        te_pred = np.clip(model(torch.from_numpy(X_te)).numpy() * y_scale, 0.0, 130.0)
    return _eval_reg(y_te, te_pred), float(np.std(y_te - te_pred))


def train_rul_models(df: pd.DataFrame, split_info: dict, artifacts_dir) -> dict:
    train_end = split_info["train_sessions"][1] + 1
    val_end = split_info["val_sessions"][1] + 1

    train_df = df[df["session_id"] < train_end]
    val_df = df[(df["session_id"] >= train_end) & (df["session_id"] < val_end)]
    test_df = df[df["session_id"] >= val_end]

    X_tr = train_df[ENGINEERED_FEATURES].values
    X_te = test_df[ENGINEERED_FEATURES].values

    scaler = StandardScaler()
    X_tr_s = scaler.fit_transform(X_tr)
    X_te_s = scaler.transform(X_te)
    joblib.dump(scaler, artifacts_dir / "rul_scaler.joblib")

    y_tr_min = train_df["min_rul"].values
    y_te_min = test_df["min_rul"].values

    # 1. Benchmark all 4 models on vehicle minimum RUL
    comparison = {}
    tabular_candidates = {
        "ridge_regression": Ridge(alpha=2.0),
        "random_forest": RandomForestRegressor(n_estimators=160, max_depth=12, min_samples_leaf=3, random_state=42, n_jobs=-1),
        "xgboost": XGBRegressor(n_estimators=180, max_depth=5, learning_rate=0.05, subsample=0.85, colsample_bytree=0.85, random_state=42, n_jobs=-1),
    }

    best_name = "xgboost"
    best_rmse = float("inf")
    for name, reg in tabular_candidates.items():
        reg.fit(X_tr_s, y_tr_min)
        preds = np.clip(reg.predict(X_te_s), 0.0, 130.0)
        m = _eval_reg(y_te_min, preds)
        comparison[name] = m
        joblib.dump(reg, artifacts_dir / f"rul_min_{name}.joblib")
        if m["rmse_hours"] < best_rmse:
            best_rmse = m["rmse_hours"]
            best_name = name

    # 2. PyTorch LSTM sequence regressor
    lstm_metrics, lstm_std = _train_lstm(train_df, val_df, test_df, artifacts_dir)
    comparison["pytorch_lstm"] = lstm_metrics

    # 3. Per-subsystem ensemble (RF + XGBoost for fast spread-based uncertainty)
    subsystem_results = {}
    for sub in SUBSYSTEMS:
        target = f"rul_{sub}"
        y_tr = train_df[target].values
        y_te = test_df[target].values

        rf = RandomForestRegressor(n_estimators=120, max_depth=11, min_samples_leaf=3, random_state=42, n_jobs=-1)
        xgb = XGBRegressor(n_estimators=140, max_depth=4, learning_rate=0.06, subsample=0.85, random_state=42, n_jobs=-1)
        rf.fit(X_tr_s, y_tr)
        xgb.fit(X_tr_s, y_tr)

        p_rf = np.clip(rf.predict(X_te_s), 0.0, 135.0)
        p_xgb = np.clip(xgb.predict(X_te_s), 0.0, 135.0)
        p_ens = 0.45 * p_rf + 0.55 * p_xgb
        residual_std = float(np.std(y_te - p_ens))

        joblib.dump({"rf": rf, "xgb": xgb, "residual_std": residual_std}, artifacts_dir / f"rul_{sub}.joblib")
        subsystem_results[sub] = {
            "ensemble": _eval_reg(y_te, p_ens),
            "random_forest": _eval_reg(y_te, p_rf),
            "xgboost": _eval_reg(y_te, p_xgb),
            "residual_std_hours": round(residual_std, 3),
        }

    return {
        "best_overall_model": best_name,
        "overall_comparison": comparison,
        "lstm_seq_len": LSTM_SEQ_LEN,
        "lstm_residual_std_hours": round(lstm_std, 3),
        "subsystems": subsystem_results,
    }
