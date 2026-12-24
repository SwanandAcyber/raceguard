"""Thread-safe ML & RUL inference registry for live ingestion and digital twin."""

import json
import threading
from pathlib import Path
import joblib
import numpy as np
import torch

from app.ml.features import engineer_single_sample, ENGINEERED_FEATURES, RAW_SENSORS, SUBSYSTEMS, RATED_LIFE_HOURS


class ModelRegistry:
    def __init__(self):
        self._lock = threading.Lock()
        self._loaded = False
        self._artifacts_dir: Path | None = None
        self.report: dict = {}
        self.pred_scaler = None
        self.rul_scaler = None
        self.fail_models: dict = {}
        self.rul_models: dict = {}
        self.iso_bundle: dict | None = None
        self.lstm_model = None
        self.lstm_scaler = None
        self.lstm_meta: dict = {}

    def load(self, artifacts_dir: Path):
        with self._lock:
            self._artifacts_dir = Path(artifacts_dir)
            report_path = self._artifacts_dir / "model_report.json"
            if not report_path.exists():
                self._loaded = False
                return False

            try:
                self.report = json.loads(report_path.read_text(encoding="utf-8"))
            except Exception:
                self.report = {}
                self._loaded = False
                return False

            try:
                self.pred_scaler = joblib.load(self._artifacts_dir / "predictive_scaler.joblib")
            except Exception:
                self.pred_scaler = None

            try:
                self.rul_scaler = joblib.load(self._artifacts_dir / "rul_scaler.joblib")
            except Exception:
                self.rul_scaler = None

            self.fail_models: dict = {}
            for sub in SUBSYSTEMS:
                f_path = self._artifacts_dir / f"fail_{sub}.joblib"
                if f_path.exists():
                    try:
                        self.fail_models[sub] = joblib.load(f_path)
                    except Exception:
                        pass

            self.rul_models: dict = {}
            for sub in SUBSYSTEMS:
                r_path = self._artifacts_dir / f"rul_{sub}.joblib"
                if r_path.exists():
                    try:
                        self.rul_models[sub] = joblib.load(r_path)
                    except Exception:
                        pass

            try:
                iso_path = self._artifacts_dir / "isolation_forest.joblib"
                if iso_path.exists():
                    self.iso_bundle = joblib.load(iso_path)
            except Exception:
                self.iso_bundle = None

            try:
                lstm_path = self._artifacts_dir / "rul_lstm.pt"
                lstm_scaler_path = self._artifacts_dir / "rul_lstm_scaler.joblib"
                if lstm_path.exists() and lstm_scaler_path.exists():
                    from app.ml.train_rul import RulLSTM

                    ckpt = torch.load(lstm_path, map_location="cpu", weights_only=True)
                    net = RulLSTM(input_size=ckpt["input_size"])
                    net.load_state_dict(ckpt["state_dict"])
                    net.eval()
                    self.lstm_model = net
                    self.lstm_scaler = joblib.load(lstm_scaler_path)
                    self.lstm_meta = {"seq_len": ckpt["seq_len"], "y_scale": ckpt["y_scale"]}
            except Exception:
                self.lstm_model = None
                self.lstm_scaler = None
                self.lstm_meta = {}

            self._loaded = True
            return True

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def get_report(self) -> dict:
        if not self._loaded:
            return {"loaded": False, "validation_status": "NOT_TRAINED"}
        return {"loaded": True, **self.report}

    def score_anomaly(self, sample: dict) -> tuple[float, bool]:
        """Return (normalized_score_0_to_1+, is_anomaly)."""
        if self._loaded and self.iso_bundle:
            vec = np.array([[float(sample.get(s, 0.0)) for s in self.iso_bundle["sensors"]]])
            scaled = self.iso_bundle["scaler"].transform(vec)
            raw_pred = int(self.iso_bundle["model"].predict(scaled)[0])
            raw_score = float(-self.iso_bundle["model"].decision_function(scaled)[0])
            # Shift into intuitive positive range around 0..1
            norm_score = float(np.clip((raw_score + 0.15) * 2.1, 0.0, 1.0))
            return norm_score, raw_pred == -1

        # Fallback heuristic only if artifacts aren't trained yet
        risk = 0.0
        if float(sample.get("engine_temp", 95)) > 112:
            risk += 0.35
        if float(sample.get("oil_pressure", 4)) < 2.4:
            risk += 0.35
        if float(sample.get("vibration", 2)) > 4.6:
            risk += 0.35
        return min(1.0, risk), risk >= 0.65

    def predict_lstm_min_rul(self, history: list[dict]) -> float | None:
        if not (self._loaded and self.lstm_model and self.lstm_scaler and history):
            return None
        seq_len = self.lstm_meta.get("seq_len", 12)
        rows = [[float(h.get(s, 0.0)) for s in RAW_SENSORS] for h in history[-seq_len:]]
        scaled = self.lstm_scaler.transform(np.asarray(rows, dtype=np.float32))
        if len(scaled) < seq_len:
            pad = np.repeat(scaled[0:1], seq_len - len(scaled), axis=0)
            scaled = np.vstack([pad, scaled])
        tensor = torch.from_numpy(scaled.astype(np.float32)).unsqueeze(0)
        with torch.no_grad():
            pred = float(self.lstm_model(tensor).item()) * self.lstm_meta.get("y_scale", 120.0)
        return float(np.clip(pred, 0.5, 130.0))

    @staticmethod
    def _risk_class(prob: float) -> str:
        if prob >= 0.78:
            return "CRITICAL"
        if prob >= 0.52:
            return "HIGH"
        if prob >= 0.28:
            return "MEDIUM"
        return "LOW"

    @staticmethod
    def _component_status(health: float) -> str:
        if health < 45.0:
            return "critical"
        if health < 68.0:
            return "warning"
        if health < 82.0:
            return "watch"
        return "nominal"

    @staticmethod
    def _inspection_priority(rul_hours: float, prob: float) -> str:
        if rul_hours <= 15.0 or prob >= 0.78:
            return "IMMEDIATE"
        if rul_hours <= 32.0 or prob >= 0.52:
            return "NEXT_STOP"
        if rul_hours <= 58.0 or prob >= 0.28:
            return "MONITOR"
        return "ROUTINE"

    def predict_all_components(self, current: dict, history: list[dict] | None = None) -> dict:
        eng_df = engineer_single_sample(current, history)
        feat_vals = eng_df.values
        feat_map = {col: round(float(eng_df.iloc[0][col]), 3) for col in ENGINEERED_FEATURES}

        lstm_min_rul = self.predict_lstm_min_rul(history or [current])
        results = {}

        for sub in SUBSYSTEMS:
            rated = RATED_LIFE_HOURS[sub]
            if self._loaded and sub in self.fail_models and sub in self.rul_models:
                X_p = self.pred_scaler.transform(feat_vals)
                X_r = self.rul_scaler.transform(feat_vals)

                clf = self.fail_models[sub]
                fail_prob = float(clf.predict_proba(X_p)[0][1])

                rb = self.rul_models[sub]
                p_rf = float(rb["rf"].predict(X_r)[0])
                p_xgb = float(rb["xgb"].predict(X_r)[0])
                rul_hours = float(np.clip(0.45 * p_rf + 0.55 * p_xgb, 0.5, rated))
                spread = abs(p_rf - p_xgb) * 0.65
                uncertainty = float(max(rb.get("residual_std", 2.5), spread, 1.5))

                sub_report = self.report.get("predictive", {}).get("subsystems", {}).get(sub, {})
                fail_model_name = sub_report.get("selected_model", "xgboost")
                top_feats_meta = sub_report.get("top_features", [])
                top_features = [
                    {
                        "feature": f["feature"],
                        "importance": f["importance"],
                        "value": feat_map.get(f["feature"], 0.0),
                    }
                    for f in top_feats_meta[:5]
                ]
                rul_model_name = "rf_xgb_ensemble"
            else:
                # Physics-based fallback when models haven't been trained yet
                op_ratio = min(1.0, float(current.get("operating_hours", 20.0)) / rated)
                stress = op_ratio * 0.5
                if sub == "cooling_system":
                    stress += max(0.0, (float(current.get("engine_temp", 95)) - 100) / 35.0)
                elif sub == "braking_system":
                    stress += max(0.0, (float(current.get("brake_temp", 520)) - 620) / 420.0)
                elif sub == "engine_sensors":
                    stress += max(0.0, (float(current.get("vibration", 2.0)) - 2.6) / 5.0)
                elif sub == "hydraulic_system":
                    stress += max(0.0, (178.0 - float(current.get("hydraulic_pressure", 180))) / 80.0)
                elif sub == "electrical_system":
                    stress += max(0.0, (13.3 - float(current.get("battery_voltage", 13.5))) / 3.0)
                fail_prob = float(np.clip(stress * 0.85, 0.02, 0.98))
                rul_hours = float(np.clip(rated * (1.0 - stress * 0.85), 1.0, rated))
                uncertainty = 5.5
                fail_model_name = "physics_fallback"
                rul_model_name = "physics_fallback"
                top_features = []

            health_score = float(np.clip((rul_hours / rated) * 100.0 * (1.0 - fail_prob * 0.25), 2.0, 100.0))
            deg_rate = float(np.clip((100.0 - health_score) / max(1.0, float(current.get("operating_hours", 1.0))), 0.05, 8.0))
            risk_class = self._risk_class(fail_prob)
            results[sub] = {
                "failure_probability": round(fail_prob, 4),
                "risk_class": risk_class,
                "health_score": round(health_score, 2),
                "component_status": self._component_status(health_score),
                "rul_hours": round(rul_hours, 2),
                "lstm_vehicle_min_rul_hours": round(lstm_min_rul, 2) if lstm_min_rul is not None else None,
                "uncertainty_std_hours": round(uncertainty, 2),
                "lower_bound_hours": round(max(0.0, rul_hours - 1.64 * uncertainty), 2),
                "upper_bound_hours": round(min(rated, rul_hours + 1.64 * uncertainty), 2),
                "degradation_rate": round(deg_rate, 3),
                "inspection_priority": self._inspection_priority(rul_hours, fail_prob),
                "failure_model": fail_model_name,
                "rul_model": rul_model_name,
                "top_features": top_features,
                "is_synthetic_demo": True,
            }

        return results


model_registry = ModelRegistry()
