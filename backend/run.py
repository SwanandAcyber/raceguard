import os
from app import create_app
from app.extensions import socketio

app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    host = os.getenv("HOST", "0.0.0.0")
    print(f"[RaceGuard] Starting backend on http://{host}:{port} (SIMULATED TELEMETRY MODE)")
    socketio.run(app, host=host, port=port, debug=False, allow_unsafe_werkzeug=True)
