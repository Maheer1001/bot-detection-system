"""The cookie set after a passed captcha, signed so it cannot be forged."""

import base64
import binascii
import hashlib
import hmac
import json
import time
from typing import Any

PASS_COOKIE_NAME = "__Host-botbuster_captcha-pass"
PASS_COOKIE_MAX_AGE_SECONDS = 10 * 60
FORMAT_VERSION = "v1"


def _base64url(data: bytes) -> str:
    """URL-safe base64 of bytes, without padding."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _from_base64url(text: str) -> bytes:
    """Bytes from URL-safe base64 with or without padding."""
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(secret: str, signed_part: str) -> str:
    """The base64url HMAC-SHA256 of a string."""
    digest = hmac.new(secret.encode("utf-8"), signed_part.encode("utf-8"), hashlib.sha256).digest()
    return _base64url(digest)


def create_pass_cookie_value(
    secret: str, guard_session_id: str, tier: str, variant: str, now: float | None = None
) -> str:
    """A signed cookie value for a passed guard session id."""
    issued_at = int(time.time() if now is None else now)
    payload = {
        "guardSessionId": guard_session_id,
        "tier": tier,
        "variant": variant,
        "issuedAt": issued_at,
        "expiresAt": issued_at + PASS_COOKIE_MAX_AGE_SECONDS,
    }
    encoded = _base64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signed_part = f"{FORMAT_VERSION}.{encoded}"
    return f"{signed_part}.{_sign(secret, signed_part)}"


def verify_pass_cookie(secret: str, value: object, now: float | None = None) -> dict[str, Any] | None:
    """The payload of a pass cookie value, or None when it is malformed, wrongly signed or expired."""
    parts = str(value).split(".")
    if len(parts) != 3:
        return None
    version, encoded_payload, signature = parts
    if version != FORMAT_VERSION:
        return None
    expected_signature = _sign(secret, f"{version}.{encoded_payload}")
    if not hmac.compare_digest(expected_signature.encode("ascii"), signature.encode("utf-8")):
        return None
    try:
        payload = json.loads(_from_base64url(encoded_payload))
    except (ValueError, binascii.Error):
        return None
    if not isinstance(payload, dict):
        return None
    moment = time.time() if now is None else now
    if not payload.get("expiresAt", 0) > moment:
        return None
    return payload
