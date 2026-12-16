"""Guard session ids: plain UUIDs without a secret, HMAC-signed ids with one."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import session_ids

SECRET = "k" * 40
PLAIN_ID = "0039511d-ce7c-4aff-b73d-7e9845f7e590"


@pytest.fixture
def signed(monkeypatch):
    """Sign guard session ids with SECRET."""
    monkeypatch.setenv(session_ids.SECRET_ENV, SECRET)


@pytest.fixture
def unsigned(monkeypatch):
    """Issue plain guard session ids."""
    monkeypatch.delenv(session_ids.SECRET_ENV, raising=False)


def test_without_a_secret_plain_uuids_are_issued_and_accepted(unsigned):
    issued = session_ids.new_session_id()
    assert session_ids.as_session_id(issued.encode()) == issued
    assert session_ids.as_session_id(PLAIN_ID.encode()) == PLAIN_ID


def test_with_a_secret_issued_ids_are_signed_and_accepted(signed):
    issued = session_ids.new_session_id()
    assert session_ids.SIGNED_SESSION_ID.fullmatch(issued)
    assert session_ids.as_session_id(issued.encode()) == issued


def test_with_a_secret_made_up_and_altered_ids_are_refused(signed):
    issued = session_ids.new_session_id()
    raw_id, signature = issued.split("-", 1)
    other_raw_id = ("0" if raw_id[0] != "0" else "1") + raw_id[1:]
    assert session_ids.as_session_id(f"{other_raw_id}-{signature}".encode()) is None
    assert session_ids.as_session_id(session_ids.sign(raw_id, b"another secret").encode()) is None
    assert session_ids.as_session_id(PLAIN_ID.encode()) is None


def test_ids_signed_with_one_secret_are_refused_after_it_changes(signed, monkeypatch):
    issued = session_ids.new_session_id()
    monkeypatch.setenv(session_ids.SECRET_ENV, "j" * 40)
    assert session_ids.as_session_id(issued.encode()) is None


@pytest.mark.parametrize("cookie_value", [None, b"", b"\xff\xfe", b"../../kv?key=x"])
def test_missing_or_malformed_cookies_are_no_session(signed, cookie_value):
    assert session_ids.as_session_id(cookie_value) is None
