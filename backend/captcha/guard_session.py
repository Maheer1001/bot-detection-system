"""The website guard's session id, which the guard sends as ?session_id=."""

import base64
import hashlib
import hmac
import re

GUARD_SESSION_ID_FIELD = "session_id"
GUARD_SESSION_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{16,128}")
SIGNED_GUARD_SESSION_ID_PATTERN = re.compile(r"([0-9a-f]{32})-([A-Za-z0-9_-]{43})")


def sign_guard_session_id(raw_id: str, secret: str) -> str:
    """The guard's signed id for a raw id: the raw id, a dash and its HMAC-SHA256 in unpadded base64url."""
    mac = hmac.new(secret.encode("utf-8"), raw_id.encode("ascii"), hashlib.sha256).digest()
    return raw_id + "-" + base64.urlsafe_b64encode(mac).rstrip(b"=").decode("ascii")


def as_guard_session_id(value: object, secret: str | None = None) -> str | None:
    """The guard session id, or None when it is missing, not shaped like one, or not signed with the secret."""
    if not isinstance(value, str):
        return None
    if GUARD_SESSION_ID_PATTERN.fullmatch(value) is None:
        return None
    if secret is None:
        return value
    signed = SIGNED_GUARD_SESSION_ID_PATTERN.fullmatch(value)
    if signed is None or not hmac.compare_digest(sign_guard_session_id(signed.group(1), secret), value):
        return None
    return value
