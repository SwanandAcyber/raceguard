"""Optional MQTT publisher for sending signed simulated telemetry frames."""

import json
import logging

logger = logging.getLogger(__name__)


class MqttTelemetryPublisher:
    def __init__(self, host: str = "localhost", port: int = 1883, topic_prefix: str = "raceguard/telemetry"):
        self.host = host
        self.port = port
        self.topic_prefix = topic_prefix.rstrip("/")
        self._client = None

    def connect(self) -> bool:
        try:
            import paho.mqtt.client as mqtt

            self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="raceguard-simulator-pub")
            self._client.connect(self.host, self.port, keepalive=30)
            self._client.loop_start()
            return True
        except Exception as exc:
            logger.warning("MQTT publisher connection failed (%s:%s): %s", self.host, self.port, exc)
            self._client = None
            return False

    def publish(self, vehicle_code: str, envelope: dict) -> bool:
        if not self._client:
            return False
        topic = f"{self.topic_prefix}/{vehicle_code}"
        info = self._client.publish(topic, json.dumps(envelope), qos=1)
        return info.rc == 0

    def disconnect(self):
        if self._client:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            self._client = None
