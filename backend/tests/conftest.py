import pytest
from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.security.rate_limiter import rate_limiter


@pytest.fixture()
def app():
    rate_limiter.reset()
    application = create_app(config_class=TestConfig, seed_on_start=True, seed_history=False)
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def login_token(client, username: str, password: str) -> str:
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["access_token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
