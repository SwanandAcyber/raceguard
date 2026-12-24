from flask import request, has_request_context
from app.extensions import db
from app.models import AuditLog


def log_audit(
    action: str,
    resource: str,
    status: str = "success",
    user=None,
    details: dict | None = None,
    method: str | None = None,
    ip_address: str | None = None,
    commit: bool = True,
) -> AuditLog:
    """Persist a structured audit log entry."""
    if has_request_context():
        req_method = method or request.method
        req_ip = ip_address or request.headers.get("X-Forwarded-For", request.remote_addr or "")
    else:
        req_method = method or "INTERNAL"
        req_ip = ip_address or "127.0.0.1"

    entry = AuditLog(
        user_id=user.id if user else None,
        username=user.username if user else "system",
        role_name=user.role.name if (user and user.role) else "anonymous",
        action=action,
        resource=resource,
        method=req_method,
        status=status,
        ip_address=str(req_ip)[:64],
        details_json=details or {},
    )
    db.session.add(entry)
    if commit:
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
    return entry
