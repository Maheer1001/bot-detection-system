"""The captcha's own long-lived id for a visitor's session."""

import re
import secrets

SESSION_COOKIE_NAME = "__Host-botbuster_captcha-session_id"
DAY_LENGTH_SECONDS = 60 * 60 * 24
SESSION_COOKIE_MAX_AGE_DAYS = 30
SESSION_COOKIE_MAX_AGE_SECONDS = DAY_LENGTH_SECONDS * SESSION_COOKIE_MAX_AGE_DAYS
SESSION_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")


def new_session_id() -> str:
    """A new captcha session id."""
    return secrets.token_urlsafe(32)


def as_session_id(value: object) -> str | None:
    """The captcha session id, or None when the value is missing or malformed."""
    if not isinstance(value, str):
        return None
    if SESSION_ID_PATTERN.fullmatch(value) is None:
        return None
    return value
