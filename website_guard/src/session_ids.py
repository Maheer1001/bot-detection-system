import base64
import hashlib
import hmac
import os
import re
from uuid import UUID, uuid4

SECRET_ENV = "GUARD_SESSION_SECRET"
SIGNED_SESSION_ID = re.compile(r"([0-9a-f]{32})-([A-Za-z0-9_-]{43})")


def session_secret():
    return os.getenv(SECRET_ENV, "").encode("utf-8")


def sign(raw_id, secret):
    mac = hmac.new(secret, raw_id.encode("ascii"), hashlib.sha256).digest()
    return raw_id + "-" + base64.urlsafe_b64encode(mac).rstrip(b"=").decode("ascii")


def new_session_id():
    secret = session_secret()
    if not secret:
        return str(uuid4())
    return sign(uuid4().hex, secret)


def as_session_id(cookie_value):
    try:
        value = cookie_value.decode("ascii")
    except (AttributeError, UnicodeDecodeError):
        return None

    secret = session_secret()
    if not secret:
        try:
            return str(UUID(value))
        except ValueError:
            return None

    match = SIGNED_SESSION_ID.fullmatch(value)
    if match is None or not hmac.compare_digest(sign(match.group(1), secret), value):
        return None
    return value
