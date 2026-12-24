from datetime import datetime, timedelta, timezone
from functools import wraps
import jwt
from flask import current_app, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import User
from .audit import log_audit


def hash_password(plain_password: str) -> str:
    return generate_password_hash(plain_password, method="pbkdf2:sha256", salt_length=16)


def verify_password(plain_password: str, password_hash: str) -> bool:
    return check_password_hash(password_hash, plain_password)


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=current_app.config["JWT_EXPIRES_MINUTES"])
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role.name if user.role else "viewer",
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
        "iss": "raceguard-api",
    }
    return jwt.encode(payload, current_app.config["JWT_SECRET_KEY"], algorithm="HS256")


def decode_token(token: str) -> dict:
    return jwt.decode(
        token,
        current_app.config["JWT_SECRET_KEY"],
        algorithms=["HS256"],
        issuer="raceguard-api",
    )


def _extract_bearer_token() -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header[7:].strip()
    return token or None


def get_current_user() -> User | None:
    return getattr(g, "current_user", None)


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = _extract_bearer_token()
        if not token:
            log_audit(
                action="auth_missing_token",
                resource=request.path,
                status="denied",
                details={"reason": "Missing Bearer token"},
            )
            return jsonify({"error": "Authentication required", "code": "MISSING_TOKEN"}), 401

        try:
            payload = decode_token(token)
            user_id = int(payload["sub"])
        except jwt.ExpiredSignatureError:
            log_audit(action="auth_token_expired", resource=request.path, status="denied")
            return jsonify({"error": "Token expired", "code": "TOKEN_EXPIRED"}), 401
        except (jwt.InvalidTokenError, KeyError, ValueError):
            log_audit(action="auth_invalid_token", resource=request.path, status="denied")
            return jsonify({"error": "Invalid authentication token", "code": "INVALID_TOKEN"}), 401

        user = db.session.get(User, user_id)
        if not user or not user.is_active:
            return jsonify({"error": "User inactive or not found", "code": "USER_INVALID"}), 401

        g.current_user = user
        g.jwt_payload = payload
        return fn(*args, **kwargs)

    return wrapper


def require_roles(*allowed_roles: str):
    def decorator(fn):
        @wraps(fn)
        @require_auth
        def wrapper(*args, **kwargs):
            user = get_current_user()
            user_role = user.role.name if (user and user.role) else ""
            if user_role not in allowed_roles:
                log_audit(
                    action="rbac_access_denied",
                    resource=request.path,
                    status="forbidden",
                    user=user,
                    details={"required_roles": list(allowed_roles), "user_role": user_role},
                )
                return (
                    jsonify(
                        {
                            "error": "Insufficient permissions for this action",
                            "code": "FORBIDDEN",
                            "required_roles": list(allowed_roles),
                            "current_role": user_role,
                        }
                    ),
                    403,
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator
