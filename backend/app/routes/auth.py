from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from app.extensions import db
from app.models import Role, User
from app.security.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_auth,
    require_roles,
    verify_password,
)
from app.security.audit import log_audit

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    if not username or not password:
        return jsonify({"error": "Username and password are required", "code": "MISSING_CREDENTIALS"}), 400

    user = User.query.filter_by(username=username).first()
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        log_audit(
            action="auth_login_failed",
            resource="/api/auth/login",
            status="denied",
            details={"username": username},
        )
        return jsonify({"error": "Invalid username or password", "code": "INVALID_CREDENTIALS"}), 401

    user.last_login_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.session.commit()

    token = create_access_token(user)
    log_audit(action="auth_login_success", resource="/api/auth/login", status="success", user=user)
    return jsonify({"access_token": token, "token_type": "Bearer", "user": user.to_dict()})


@auth_bp.post("/register")
@require_roles("admin")
def register():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    full_name = str(data.get("full_name", "")).strip()
    role_name = str(data.get("role", "viewer")).strip()

    if len(username) < 3 or len(password) < 8 or "@" not in email:
        return jsonify({"error": "Valid username (3+), email, and password (8+) required"}), 400

    if User.query.filter((User.username == username) | (User.email == email)).first():
        return jsonify({"error": "Username or email already exists"}), 409

    role = Role.query.filter_by(name=role_name).first()
    if not role:
        return jsonify({"error": f"Unknown role: {role_name}"}), 400

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(password),
        full_name=full_name or username,
        role_id=role.id,
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    log_audit(
        action="user_created",
        resource="/api/auth/register",
        status="success",
        user=get_current_user(),
        details={"created_username": username, "role": role_name},
    )
    return jsonify({"user": user.to_dict()}), 201


@auth_bp.get("/me")
@require_auth
def me():
    return jsonify({"user": get_current_user().to_dict()})


@auth_bp.get("/users")
@require_roles("admin")
def list_users():
    users = User.query.order_by(User.id.asc()).all()
    return jsonify({"users": [u.to_dict() for u in users]})
