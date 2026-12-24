from flask import Flask, jsonify
from app.config import Config
from app.extensions import cors, db, socketio
from app.ml.inference import model_registry
from app.routes import (
    assistant_bp,
    auth_bp,
    dashboard_bp,
    maintenance_bp,
    reports_bp,
    security_bp,
    telemetry_bp,
    twin_bp,
)
from app.seed import seed_database
from app.services.mqtt_consumer import MqttIngestionConsumer


def create_app(config_class=Config, seed_on_start: bool = True, seed_history: bool = True) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})
    socketio.init_app(app, cors_allowed_origins="*")

    # Security response headers
    @app.after_request
    def apply_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-RaceGuard-Data"] = "SIMULATED_SYNTHETIC"
        return response

    # Register blueprints
    for bp in (auth_bp, dashboard_bp, telemetry_bp, maintenance_bp, security_bp, twin_bp, assistant_bp, reports_bp):
        app.register_blueprint(bp)

    # Health check
    @app.get("/api/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "service": "RaceGuard API",
                "database": app.config["SQLALCHEMY_DATABASE_URI"].split("://")[0],
                "ml_models_loaded": model_registry.is_loaded,
                "mqtt_enabled": app.config["MQTT_ENABLED"],
                "data_source": "SIMULATED_SYNTHETIC",
            }
        )

    # Safe error handlers (never leak stack traces)
    @app.errorhandler(404)
    def handle_404(_):
        return jsonify({"error": "Endpoint not found", "code": "NOT_FOUND"}), 404

    @app.errorhandler(500)
    def handle_500(_):
        db.session.rollback()
        return jsonify({"error": "Internal server error", "code": "SERVER_ERROR"}), 500

    # Load ML artifacts & initialize DB
    model_registry.load(app.config["ARTIFACTS_DIR"])

    with app.app_context():
        db.create_all()
        if seed_on_start:
            seed_database(seed_history=seed_history)

    # Optional MQTT consumer
    mqtt_consumer = MqttIngestionConsumer(app)
    app.extensions["mqtt_consumer"] = mqtt_consumer
    if app.config.get("MQTT_ENABLED", False) and not app.config.get("TESTING", False):
        mqtt_consumer.start()

    return app
