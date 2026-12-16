"""Captcha settings, read from environment variables only."""

import logging
import os
import secrets
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_RETURN_URL = "http://localhost:8080/"
DEFAULT_GENERATOR_DIR = REPOSITORY_ROOT / "captcha_generator"
DEFAULT_FRONTEND_DIST = REPOSITORY_ROOT / "react_frontend" / "dist"
DEFAULT_SCANNER_SCRIPT = REPOSITORY_ROOT / "sauron" / "scanner.js"
MIN_SECRET_LENGTH = 32

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CaptchaConfig:
    """The captcha settings read from the environment."""

    return_url: str
    cookie_secret: str
    generator_dir: Path
    node_command: str | None
    frontend_dist: Path
    scanner_script: Path = DEFAULT_SCANNER_SCRIPT
    guard_session_secret: str | None = None
    scanner_ws_url: str | None = None
    scanner_source: str | None = None


def is_usable_return_url(value: str) -> bool:
    """Whether a return URL is an absolute http(s) URL or a path on this origin."""
    if value.startswith("/"):
        return not value.startswith("//") and not value.startswith("/\\")
    parts = urlsplit(value)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def read_return_url(value: str | None) -> str:
    """The return URL from RETURN_URL, or the default with a warning."""
    if not value:
        logger.warning("RETURN_URL is unset; passed visitors are sent to %s", DEFAULT_RETURN_URL)
        return DEFAULT_RETURN_URL
    if not is_usable_return_url(value):
        raise ValueError(f'RETURN_URL must be an absolute http(s) URL or a path starting with "/", got "{value}"')
    return value


def read_cookie_secret(value: str | None) -> str:
    """The HMAC secret from CAPTCHA_COOKIE_SECRET, or a random one with a warning."""
    if not value:
        logger.warning(
            "CAPTCHA_COOKIE_SECRET is unset; a random secret is used, so pass cookies stop verifying when the process restarts"
        )
        return secrets.token_urlsafe(32)
    if len(value) < MIN_SECRET_LENGTH:
        raise ValueError(f"CAPTCHA_COOKIE_SECRET must be at least {MIN_SECRET_LENGTH} characters")
    return value


def read_guard_session_secret(value: str | None) -> str | None:
    """The key the guard signs its session ids with, from GUARD_SESSION_SECRET, or None with a warning."""
    if not value:
        logger.warning("GUARD_SESSION_SECRET is unset; any guard session id of the right shape is accepted")
        return None
    if len(value) < MIN_SECRET_LENGTH:
        raise ValueError(f"GUARD_SESSION_SECRET must be at least {MIN_SECRET_LENGTH} characters")
    return value


def read_config(environment: Mapping[str, str] | None = None) -> CaptchaConfig:
    """The captcha configuration from an environment, os.environ (after loading .env) by default."""
    if environment is None:
        load_dotenv()
        environment = os.environ
    return CaptchaConfig(
        return_url=read_return_url(environment.get("RETURN_URL")),
        cookie_secret=read_cookie_secret(environment.get("CAPTCHA_COOKIE_SECRET")),
        generator_dir=Path(environment.get("CAPTCHA_GENERATOR_DIR") or DEFAULT_GENERATOR_DIR),
        node_command=environment.get("CAPTCHA_NODE") or None,
        frontend_dist=Path(environment.get("FRONTEND_DIST") or DEFAULT_FRONTEND_DIST),
        scanner_script=Path(environment.get("SCANNER_SCRIPT") or DEFAULT_SCANNER_SCRIPT),
        guard_session_secret=read_guard_session_secret(environment.get("GUARD_SESSION_SECRET")),
        scanner_ws_url=environment.get("SCANNER_WS_URL") or None,
        scanner_source=environment.get("SCANNER_SOURCE") or None,
    )
