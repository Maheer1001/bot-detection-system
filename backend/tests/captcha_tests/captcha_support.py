"""Shared test data, stand-ins and request helpers for the captcha tests."""

import json
import threading
import time
from dataclasses import replace
from pathlib import Path

from flask import Flask

from captcha import blp, page_blp
from captcha.config import CaptchaConfig
from captcha.examiner import EXTENSION_KEY, create_examiner
from captcha.generator import GeneratedChallenge, GeneratorError
from captcha.pass_cookie import PASS_COOKIE_NAME
from captcha.session_cookie import SESSION_COOKIE_NAME
from captcha.stores import TierAssignments
from captcha.tiers import CAPTCHA_TIERS

GUARD_SESSION_ID = "Q" * 43
OTHER_GUARD_SESSION_ID = "R" * 43
SECRET = "s" * 40
RETURN_URL = "https://guarded.example/_guard/resume?session_id={session_id}"
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
GENERATOR_DIR = REPOSITORY_ROOT / "captcha_generator"
SOLUTIONS = {
    "jigsaw": {"x": 120, "y": 40},
    "dragdrop": {"x": 150, "y": 90},
    "rotate": {"angle": 100},
    "click": {"dots": [{"x": 10, "y": 20, "width": 40, "height": 40}, {"x": 200, "y": 100, "width": 38, "height": 38}]},
    "maths": {"text": "7"},
    "text": {"text": "abcde"},
}

RIGHT_ANSWERS = {
    "jigsaw": {"x": 120, "y": 40},
    "dragdrop": {"x": 150, "y": 90},
    "rotate": {"angle": 260},
    "click": {"clicks": [{"x": 30, "y": 40}, {"x": 219, "y": 119}]},
    "maths": {"text": "7"},
    "text": {"text": "ABCDE"},
}

RIGHT_ANSWER = RIGHT_ANSWERS["maths"]

WRONG_ANSWER = {"text": "-1"}


class FakeClock:
    """A clock the test moves by hand, in seconds."""

    def __init__(self) -> None:
        """Start at an arbitrary moment."""
        self.time = 1_000.0

    def __call__(self) -> float:
        """The current moment."""
        return self.time


class FakeGenerator:
    """Stands in for the Node helper with fixed views and known solutions."""

    def __init__(self, delay: float = 0.0) -> None:
        """Optionally wait delay seconds per picture, to widen race windows."""
        self.delay = delay
        self.variants: list[str] = []

    def generate(self, variant: str) -> GeneratedChallenge:
        """A fixed challenge of the variant."""
        self.variants.append(variant)
        if self.delay:
            time.sleep(self.delay)
        return GeneratedChallenge(view={"image": "data:image/png;base64,AA=="}, solution=SOLUTIONS[variant])


class FakeVisitorRecords:
    """Stands in for the database with tiers, trust and stored URIs set by the test."""

    def __init__(self, tiers=None, trust=None, stored_uris=None, captures=None) -> None:
        """Start with the given tiers, trust, stored URIs and captures, keyed by guard session id."""
        self.tiers = dict(tiers or {})
        self.trusts = dict(trust or {})
        self.stored_uris = dict(stored_uris or {})
        self.captures = dict(captures or {})
        self.links: list[tuple[str, str]] = []
        self.granted: list[str] = []

    def assigned_tier(self, guard_session_id):
        """The tier the test set for the guard session."""
        return self.tiers.get(guard_session_id)

    def link(self, captcha_session_id, guard_session_id):
        """Record the link."""
        self.links.append((captcha_session_id, guard_session_id))

    def trust(self, guard_session_id):
        """The trust the test set for the guard session."""
        return self.trusts.get(guard_session_id)

    def grant_unscored_trust(self, guard_session_id):
        """Record the grant."""
        self.granted.append(guard_session_id)

    def take_stored_uri(self, guard_session_id):
        """The stored URI the test set, removed as it is read."""
        return self.stored_uris.pop(guard_session_id, None)

    def capture_id(self, guard_session_id):
        """The capture the test set for the guard session."""
        return self.captures.get(guard_session_id)


class FailingGenerator:
    """A helper that always fails, as a broken Node install would."""

    def generate(self, variant: str) -> GeneratedChallenge:
        """Fail."""
        raise GeneratorError("node was not found")


def make_config(tmp_path: Path, **changes: object) -> CaptchaConfig:
    """A test configuration with a fixed secret and return URL."""
    config = CaptchaConfig(
        return_url=RETURN_URL,
        cookie_secret=SECRET,
        generator_dir=GENERATOR_DIR,
        node_command=None,
        frontend_dist=tmp_path / "dist",
    )
    return replace(config, **changes)


def make_app(tmp_path: Path, config_changes: dict[str, object] | None = None, **parts: object) -> Flask:
    """A bare Flask app with only the captcha blueprints."""
    parts.setdefault("generator", FakeGenerator())
    parts.setdefault("records", FakeVisitorRecords())
    parts.setdefault("assignments", TierAssignments(draw_tier=lambda: "easy"))
    parts.setdefault("choose_variant", lambda tier: CAPTCHA_TIERS[tier][1])
    app = Flask(__name__)
    app.extensions[EXTENSION_KEY] = create_examiner(make_config(tmp_path, **(config_changes or {})), **parts)
    app.register_blueprint(blp)
    app.register_blueprint(page_blp)
    return app


def request_challenge(client, guard_session_id=GUARD_SESSION_ID, **fields):
    """Ask for a challenge for the guard session id."""
    return client.post("/api/captcha/challenges", json={"session_id": guard_session_id, **fields})


def submit_answer(client, challenge, answer, guard_session_id=GUARD_SESSION_ID, variant=None):
    """Post the answer form for a challenge, without following the redirect."""
    form = {
        "session_id": guard_session_id,
        "challenge_id": challenge["challengeId"],
        "variant": variant or challenge["variant"],
        "answer": json.dumps(answer),
    }
    return client.post("/captcha/submit", data=form)


def back_to_captcha(guard_session_id=GUARD_SESSION_ID):
    """Where a visitor is sent for another challenge."""
    return f"/?session_id={guard_session_id}"


def back_to_site(guard_session_id=GUARD_SESSION_ID):
    """Where a visitor who passed is sent: the test RETURN_URL for their guard session."""
    return RETURN_URL.replace("{session_id}", guard_session_id)


def set_cookie_header(response, cookie_name):
    """The whole Set-Cookie header a response sends for a cookie, or None."""
    for header in response.headers.getlist("Set-Cookie"):
        if header.startswith(f"{cookie_name}="):
            return header
    return None


def session_cookie_header(response):
    """The Set-Cookie header for the captcha session cookie, or None."""
    return set_cookie_header(response, SESSION_COOKIE_NAME)


def cookie_value(header):
    """The value part of a Set-Cookie header."""
    return header.split(";", 1)[0].split("=", 1)[1]


def cookie_attributes(header):
    """The attributes of a Set-Cookie header, such as "Secure" or "Path=/"."""
    return [part.strip() for part in header.split(";")[1:]]


def pass_cookie_value(response):
    """The value of the pass cookie a response sets, or None."""
    header = set_cookie_header(response, PASS_COOKIE_NAME)
    return None if header is None else cookie_value(header)


def write_page(dist):
    """A small built page in dist: index.html, a wasm file and a script."""
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>captcha</title>", encoding="utf-8")
    (dist / "canvaskit.wasm").write_bytes(b"\0asm\1\0\0\0")
    (dist / "assets" / "page.js").write_text("console.log(1)", encoding="utf-8")


def run_together(count, action):
    """Run action(index) on count threads at once and return the results in order."""
    barrier = threading.Barrier(count)
    results = [None] * count

    def worker(index):
        barrier.wait()
        results[index] = action(index)

    threads = [threading.Thread(target=worker, args=(index,)) for index in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results
