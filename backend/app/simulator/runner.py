"""Background live telemetry simulator runner for RaceGuard."""

import threading
import time
from datetime import datetime, timezone

from app.extensions import db
from app.models import SimulationSession, TelemetrySource, Vehicle
from app.simulator.vehicle_sim import VehicleTelemetrySimulator


class SimulatorRunner:
    def __init__(self):
        self._lock = threading.Lock()
        self._running = False
        self._thread: threading.Thread | None = None
        self._interval = 1.5
        self._sim: VehicleTelemetrySimulator | None = None
        self._last_error: str | None = None
        self._emitted_count = 0
        self._app = None

    def _ensure_sim(self, app):
        if self._sim is not None:
            return self._sim
        with app.app_context():
            vehicle = Vehicle.query.filter_by(code="RG-01").first()
            source = TelemetrySource.query.filter_by(source_id=app.config["DEFAULT_SOURCE_ID"]).first()
            start_seq = (source.last_sequence_number + 1) if source else 1
            start_hrs = vehicle.total_operating_hours if vehicle else 28.5
            self._sim = VehicleTelemetrySimulator(
                vehicle_code=vehicle.code if vehicle else "RG-01",
                source_id=source.source_id if source else app.config["DEFAULT_SOURCE_ID"],
                api_key=app.config["DEFAULT_SOURCE_API_KEY"],
                hmac_secret=source.hmac_secret if source else app.config["DEFAULT_SOURCE_HMAC_SECRET"],
                start_seq=start_seq,
                start_hours=start_hrs,
            )
        return self._sim

    def sync_sequence(self, app):
        sim = self._ensure_sim(app)
        with app.app_context():
            source = TelemetrySource.query.filter_by(source_id=sim.source_id).first()
            if source and sim.sequence_number <= source.last_sequence_number:
                sim.sequence_number = source.last_sequence_number + 1

    def get_status(self, app) -> dict:
        sim = self._ensure_sim(app)
        with self._lock:
            return {
                "running": self._running,
                "interval_seconds": self._interval,
                "emitted_count": self._emitted_count,
                "last_error": self._last_error,
                **sim.get_config(),
            }

    def configure(self, app, params: dict) -> dict:
        sim = self._ensure_sim(app)
        sim.configure(
            scenario=params.get("scenario"),
            track_condition=params.get("track_condition"),
            degradation_level=params.get("degradation_level"),
            ambient_temp_c=params.get("ambient_temp_c"),
            fault_severity=params.get("fault_severity"),
        )
        if "interval_seconds" in params and params["interval_seconds"] is not None:
            self._interval = max(0.5, min(10.0, float(params["interval_seconds"])))

        # Record updated config on active simulation session
        with app.app_context():
            sess = SimulationSession.query.filter_by(is_active=True).order_by(SimulationSession.started_at.desc()).first()
            if sess:
                sess.scenario_type = sim.scenario
                sess.track_condition = sim.track_condition
                sess.config_json = sim.get_config()
                db.session.commit()
        return self.get_status(app)

    def emit_one(self, app) -> dict:
        self.sync_sequence(app)
        sim = self._ensure_sim(app)
        envelope = sim.build_signed_envelope(transport="REST")
        with app.app_context():
            from app.services.ingestion import ingest_telemetry_envelope

            ok, status_code, res = ingest_telemetry_envelope(
                envelope, source_ip="127.0.0.1", transport_protocol="REST", run_inference=True
            )
            if ok:
                with self._lock:
                    self._emitted_count += 1
                    self._last_error = None
            else:
                with self._lock:
                    self._last_error = res.get("error")
            return {"ok": ok, "status_code": status_code, "result": res}

    def start(self, app) -> dict:
        self._app = app
        self._ensure_sim(app)
        with self._lock:
            if self._running:
                return self.get_status(app)
            self._running = True

            # Ensure an active simulation session exists
            with app.app_context():
                active = SimulationSession.query.filter_by(is_active=True).first()
                if not active:
                    vehicle = Vehicle.query.filter_by(code="RG-01").first()
                    if vehicle:
                        code = f"SIM-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
                        db.session.add(
                            SimulationSession(
                                vehicle_id=vehicle.id,
                                session_code=code,
                                scenario_type=self._sim.scenario,
                                track_condition=self._sim.track_condition,
                                is_active=True,
                                is_simulated=True,
                                config_json=self._sim.get_config(),
                            )
                        )
                        db.session.commit()

            self._thread = threading.Thread(target=self._loop, daemon=True, name="raceguard-sim-runner")
            self._thread.start()
        return self.get_status(app)

    def stop(self, app) -> dict:
        with self._lock:
            self._running = False
        return self.get_status(app)

    def _loop(self):
        while True:
            with self._lock:
                if not self._running:
                    break
                interval = self._interval
            try:
                if self._app is not None:
                    self.emit_one(self._app)
            except Exception as exc:
                with self._lock:
                    self._last_error = str(exc)
            time.sleep(interval)


simulator_runner = SimulatorRunner()
