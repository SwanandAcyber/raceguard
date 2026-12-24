"""Configurable racing vehicle telemetry simulator.

DISCLAIMER: Produces synthetically generated motorsport telemetry ONLY.
It does NOT represent actual Formula 1 vehicle telemetry or validated physical models.
"""

import math
import random
from datetime import datetime, timezone
from app.security.hmac_verifier import sign_telemetry_envelope

SCENARIOS = [
    "normal",
    "gradual_degradation",
    "cooling_fault",
    "brake_overheat",
    "hydraulic_leak",
    "electrical_fault",
    "engine_vibration",
    "sensor_anomaly",
]

TRACK_CONDITIONS = {
    "qualifying": {"rpm_mult": 1.08, "temp_offset": 4.5, "brake_mult": 1.15, "vib_mult": 1.08},
    "race_pace": {"rpm_mult": 1.0, "temp_offset": 0.0, "brake_mult": 1.0, "vib_mult": 1.0},
    "safety_car": {"rpm_mult": 0.56, "temp_offset": -9.0, "brake_mult": 0.45, "vib_mult": 0.62},
    "wet_track": {"rpm_mult": 0.88, "temp_offset": -5.5, "brake_mult": 0.72, "vib_mult": 1.18},
    "high_ambient": {"rpm_mult": 1.02, "temp_offset": 9.5, "brake_mult": 1.12, "vib_mult": 1.03},
}


class VehicleTelemetrySimulator:
    def __init__(
        self,
        vehicle_code: str = "RG-01",
        source_id: str = "rg01-ecu-main",
        api_key: str = "",
        hmac_secret: str = "",
        start_seq: int = 1,
        start_hours: float = 28.5,
        seed: int | None = None,
    ):
        self.vehicle_code = vehicle_code
        self.source_id = source_id
        self.api_key = api_key
        self.hmac_secret = hmac_secret
        self.sequence_number = start_seq
        self.operating_hours = start_hours
        self.step_count = 0
        self.scenario = "normal"
        self.track_condition = "race_pace"
        self.degradation_level = 0.08  # 0.0 (fresh) to 1.0 (end of life)
        self.ambient_temp_c = 28.0
        self.fault_severity = 0.65
        self.rng = random.Random(seed)
        self._last_sample: dict | None = None

    def configure(
        self,
        scenario: str | None = None,
        track_condition: str | None = None,
        degradation_level: float | None = None,
        ambient_temp_c: float | None = None,
        fault_severity: float | None = None,
    ):
        if scenario and scenario in SCENARIOS:
            self.scenario = scenario
        if track_condition and track_condition in TRACK_CONDITIONS:
            self.track_condition = track_condition
        if degradation_level is not None:
            self.degradation_level = max(0.0, min(1.0, float(degradation_level)))
        if ambient_temp_c is not None:
            self.ambient_temp_c = max(5.0, min(55.0, float(ambient_temp_c)))
        if fault_severity is not None:
            self.fault_severity = max(0.1, min(1.0, float(fault_severity)))

    def get_config(self) -> dict:
        return {
            "vehicle_code": self.vehicle_code,
            "scenario": self.scenario,
            "track_condition": self.track_condition,
            "degradation_level": round(self.degradation_level, 3),
            "ambient_temp_c": round(self.ambient_temp_c, 1),
            "fault_severity": round(self.fault_severity, 2),
            "operating_hours": round(self.operating_hours, 2),
            "sequence_number": self.sequence_number,
            "is_simulated": True,
        }

    def generate_sample(self, dt_hours: float = 0.02) -> dict:
        self.step_count += 1
        self.operating_hours += dt_hours
        cond = TRACK_CONDITIONS.get(self.track_condition, TRACK_CONDITIONS["race_pace"])
        amb_bias = (self.ambient_temp_c - 26.0) * 0.35

        # Lap-phase harmonic profile simulates straights & braking zones
        phase = self.step_count * 0.42
        throttle_wave = 0.5 + 0.5 * math.sin(phase)
        braking_wave = max(0.0, -math.cos(phase))

        if self.scenario == "gradual_degradation":
            self.degradation_level = min(1.0, self.degradation_level + 0.008 * self.fault_severity)

        d = self.degradation_level
        f = self.fault_severity

        rpm = (8200.0 + 4600.0 * throttle_wave) * cond["rpm_mult"] + self.rng.gauss(0, 140)
        rpm = max(3200.0, min(14800.0, rpm))
        vehicle_speed = (rpm / 14500.0) * 325.0 + self.rng.gauss(0, 3.0)
        vehicle_speed = max(55.0, min(345.0, vehicle_speed))

        # Baseline coupled thermal & mechanical values
        engine_temp = 91.0 + (rpm / 14500.0) * 11.0 + d * 11.5 + cond["temp_offset"] + amb_bias + self.rng.gauss(0, 0.7)
        coolant_temp = engine_temp - 11.0 + d * 4.5 + self.rng.gauss(0, 0.5)
        oil_pressure = 4.65 - (rpm / 14500.0) * 0.45 - d * 1.15 + self.rng.gauss(0, 0.07)
        vibration = 1.45 + (rpm / 14500.0) * 1.05 + d * 1.85 + self.rng.gauss(0, 0.09)
        brake_temp = (410.0 + 260.0 * braking_wave) * cond["brake_mult"] + d * 115.0 + amb_bias * 2.0 + self.rng.gauss(0, 11.0)
        hydraulic_pressure = 188.0 - d * 24.0 + self.rng.gauss(0, 2.0)
        battery_voltage = 13.65 - d * 0.75 + self.rng.gauss(0, 0.06)

        # Scenario-specific mechanical faults (physically continuous & correlated)
        if self.scenario == "cooling_fault":
            coolant_temp += 16.5 * f + self.rng.uniform(0, 3.0)
            engine_temp += 18.0 * f + self.rng.uniform(0, 3.5)
            oil_pressure -= 0.55 * f
        elif self.scenario == "brake_overheat":
            brake_temp += 265.0 * f + self.rng.uniform(0, 40.0)
            vibration += 0.9 * f
        elif self.scenario == "hydraulic_leak":
            hydraulic_pressure -= 58.0 * f + self.rng.uniform(0, 8.0)
            brake_temp += 55.0 * f
        elif self.scenario == "electrical_fault":
            battery_voltage -= 2.15 * f + self.rng.uniform(0, 0.3)
            rpm -= 450 * f
        elif self.scenario == "engine_vibration":
            vibration += 3.1 * f + self.rng.uniform(0, 0.6)
            oil_pressure -= 0.85 * f
            engine_temp += 7.5 * f
        elif self.scenario == "sensor_anomaly":
            # Sudden single-sensor spike to test anomaly detection
            if self.step_count % 3 == 0:
                engine_temp += 28.0 * f

        # Clamp within realistic sensor ranges (so normal/fault scenarios stay physical unless spoofed)
        sample = {
            "engine_temp": round(max(45.0, min(140.0, engine_temp)), 2),
            "oil_pressure": round(max(0.8, min(7.2, oil_pressure)), 2),
            "coolant_temp": round(max(40.0, min(126.0, coolant_temp)), 2),
            "rpm": round(max(2800.0, min(15000.0, rpm)), 1),
            "vehicle_speed": round(max(40.0, min(352.0, vehicle_speed)), 2),
            "vibration": round(max(0.2, min(9.8, vibration)), 3),
            "brake_temp": round(max(120.0, min(1140.0, brake_temp)), 2),
            "hydraulic_pressure": round(max(78.0, min(230.0, hydraulic_pressure)), 2),
            "battery_voltage": round(max(9.8, min(14.9, battery_voltage)), 3),
            "operating_hours": round(self.operating_hours, 2),
        }
        self._last_sample = sample
        return sample

    def build_signed_envelope(self, sample: dict | None = None, transport: str = "REST") -> dict:
        data = sample or self.generate_sample()
        seq = self.sequence_number
        self.sequence_number += 1
        envelope = {
            "vehicle_code": self.vehicle_code,
            "source_id": self.source_id,
            "api_key": self.api_key,
            "sequence_number": seq,
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "transport_protocol": transport,
            "is_simulated": True,
            "data_source": "SIMULATED_SYNTHETIC",
            "telemetry": data,
        }
        if self.hmac_secret:
            envelope["signature"] = sign_telemetry_envelope(envelope, self.hmac_secret)
        return envelope
