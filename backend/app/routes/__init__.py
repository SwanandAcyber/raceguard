from .auth import auth_bp
from .dashboard import dashboard_bp
from .telemetry import telemetry_bp
from .maintenance import maintenance_bp
from .security import security_bp
from .digital_twin import twin_bp
from .assistant import assistant_bp
from .reports import reports_bp

__all__ = [
    "auth_bp",
    "dashboard_bp",
    "telemetry_bp",
    "maintenance_bp",
    "security_bp",
    "twin_bp",
    "assistant_bp",
    "reports_bp",
]
