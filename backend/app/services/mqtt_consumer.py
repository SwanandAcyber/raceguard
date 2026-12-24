"""Eclipse Mosquitto MQTT consumer feeding RaceGuard's unified ingestion service."""

import json
import logging
import threading

logger = logging.getLogger(__name__)


class MqttIngestionConsumer:
    def __init__(self, app):
        self.app = app
        self._client = None
        self._thread = None
        self.connected = False

    def start(self):
        if not self.app.config.get("MQTT_ENABLED", False):
            return
        host = self.app.config.get("MQTT_BROKER_HOST", "localhost")
        port = int(self.app.config.get("MQTT_BROKER_PORT", 1883))
        topic = self.app.config.get("MQTT_TOPIC", "raceguard/telemetry/#")

        try:
            import paho.mqtt.client as mqtt

            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="raceguard-backend-consumer")

            def on_connect(cli, userdata, flags, reason_code, properties=None):
                self.connected = reason_code == 0
                if self.connected:
                    cli.subscribe(topic, qos=1)
                    logger.info("MQTT consumer connected to %s:%s subscribed to %s", host, port, topic)

            def on_disconnect(cli, userdata, disconnect_flags, reason_code, properties=None):
                self.connected = False

            def on_message(cli, userdata, msg):
                with self.app.app_context():
                    from app.services.ingestion import ingest_telemetry_envelope

                    try:
                        envelope = json.loads(msg.payload.decode("utf-8"))
                    except Exception:
                        envelope = {}
                    ingest_telemetry_envelope(
                        envelope,
                        source_ip=f"mqtt://{host}",
                        transport_protocol="MQTT",
                        run_inference=True,
                    )

            client.on_connect = on_connect
            client.on_disconnect = on_disconnect
            client.on_message = on_message
            client.connect_async(host, port, keepalive=30)
            client.loop_start()
            self._client = client
        except Exception as exc:
            logger.warning("Could not start MQTT consumer (%s:%s): %s", host, port, exc)

    def stop(self):
        if self._client:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            self._client = None
            self.connected = False
