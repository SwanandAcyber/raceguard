import hashlib
import hmac
import json
from datetime import datetime, timezone


def canonical_json_bytes(data: dict) -> bytes:
    """Serialize dict deterministically for HMAC signing and hashing."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def compute_payload_hash(data: dict) -> str:
    return hashlib.sha256(canonical_json_bytes(data)).hexdigest()


def sign_telemetry_envelope(envelope_without_sig: dict, secret: str) -> str:
    """Compute HMAC-SHA256 hex digest over canonical envelope bytes."""
    clean = {k: v for k, v in envelope_without_sig.items() if k != "signature"}
    mac = hmac.new(secret.encode("utf-8"), canonical_json_bytes(clean), hashlib.sha256)
    return mac.hexdigest()


def verify_hmac_signature(envelope: dict, secret: str, provided_signature: str) -> bool:
    """Constant-time verification of telemetry envelope HMAC-SHA256 signature."""
    if not provided_signature or not isinstance(provided_signature, str):
        return False
    expected = sign_telemetry_envelope(envelope, secret)
    return hmac.compare_digest(expected.lower(), provided_signature.strip().lower())


def parse_iso_timestamp(ts: str) -> datetime | None:
    if not ts or not isinstance(ts, str):
        return None
    normalized = ts.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def validate_timestamp_window(ts: str, max_skew_seconds: int = 120) -> tuple[bool, datetime | None, float]:
    """Validate timestamp freshness to defeat stale replay or future-dated frames."""
    parsed = parse_iso_timestamp(ts)
    if parsed is None:
        return False, None, 0.0
    now = datetime.now(timezone.utc)
    skew = abs((now - parsed).total_seconds())
    return skew <= max_skew_seconds, parsed, skew
