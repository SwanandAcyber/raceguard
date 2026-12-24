import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent

load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BASE_DIR / ".env")


class Config:
    ENV = os.getenv("FLASK_ENV", "development")
    DEBUG = ENV == "development"
    TESTING = False

    SECRET_KEY = os.getenv(
        "SECRET_KEY", "raceguard-dev-secret-change-in-production-min-32-chars"
    )
    JWT_SECRET_KEY = os.getenv(
        "JWT_SECRET_KEY", "raceguard-jwt-dev-secret-change-in-production-min-32-chars"
    )
    JWT_EXPIRES_MINUTES = int(os.getenv("JWT_EXPIRES_MINUTES", "480"))

    # Defaults to SQLite for instant standalone Windows dev if MySQL URL is not provided.
    # Docker Compose sets DATABASE_URL=mysql+pymysql://... explicitly.
    DEFAULT_SQLITE_PATH = BASE_DIR / "raceguard.db"
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {"pool_pre_ping": True, "pool_recycle": 300}
        if not SQLALCHEMY_DATABASE_URI.startswith("sqlite")
        else {}
    )

    # Telemetry security settings
    HMAC_MAX_SKEW_SECONDS = int(os.getenv("HMAC_MAX_SKEW_SECONDS", "120"))
    DEFAULT_SOURCE_ID = os.getenv("DEFAULT_SOURCE_ID", "rg01-ecu-main")
    DEFAULT_SOURCE_API_KEY = os.getenv(
        "DEFAULT_SOURCE_API_KEY", "rg-demo-api-key-change-me"
    )
    DEFAULT_SOURCE_HMAC_SECRET = os.getenv(
        "DEFAULT_SOURCE_HMAC_SECRET",
        "rg-demo-hmac-secret-change-in-production-2026",
    )

    # Rate limiting
    RATE_LIMIT_REQUESTS = int(os.getenv("RATE_LIMIT_REQUESTS", "120"))
    RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))
    INGEST_RATE_LIMIT_REQUESTS = int(os.getenv("INGEST_RATE_LIMIT_REQUESTS", "240"))

    # MQTT
    MQTT_ENABLED = os.getenv("MQTT_ENABLED", "false").lower() == "true"
    MQTT_BROKER_HOST = os.getenv("MQTT_BROKER_HOST", "localhost")
    MQTT_BROKER_PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))
    MQTT_TOPIC = os.getenv("MQTT_TOPIC", "raceguard/telemetry/#")

    # CORS
    CORS_ORIGINS = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173",
        ).split(",")
        if o.strip()
    ]

    # Artifacts
    ARTIFACTS_DIR = BASE_DIR / "artifacts"

    # Optional external LLM for RAG assistant
    LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
    LLM_API_BASE_URL = os.getenv(
        "LLM_API_BASE_URL", "https://api.openai.com/v1"
    ).rstrip("/")
    LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")


class TestConfig(Config):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    MQTT_ENABLED = False
    RATE_LIMIT_REQUESTS = 100
    INGEST_RATE_LIMIT_REQUESTS = 15
    RATE_LIMIT_WINDOW_SECONDS = 60
