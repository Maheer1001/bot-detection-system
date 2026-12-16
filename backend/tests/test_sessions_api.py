"""The /sessions endpoints the scanner websocket calls, against a stand-in database."""

import importlib
import sys

import pytest
from flask import Flask
from flask_smorest import Api

from captcha.guard_session import sign_guard_session_id

CAPTURE_ID = "5b0f6c3e-2a4d-4a8e-9a51-3c1f2b7d9e10"
GUARD_SESSION_ID = "0039511d-ce7c-4aff-b73d-7e9845f7e590"
GUARD_SECRET = "guard-secret-for-tests-0123456789abcdef"
RAW_GUARD_ID = "0123456789abcdef0123456789abcdef"
COLLECTION_SECRET = "collection-secret-for-tests-0123456789"
RELAY_SECRET = "relay-secret-for-tests-0123456789abcdef"
EVENT = {"event_type": "mousemove", "timestamp": "2026-01-01T00:00:00Z", "data": {"x": 1, "y": 2}}


class FakeDb:
    """Stands in for db/db.py and records the calls the endpoints make."""

    def __init__(self):
        """Start with no calls recorded."""
        self.calls = []

    def create_capture(self, meta):
        """Record the call and return a fixed capture id."""
        self.calls.append(("create_capture", meta))
        return CAPTURE_ID

    def link_capture_to_guard_session(self, capture_id, guard_session_id):
        """Record the call."""
        self.calls.append(("link_capture_to_guard_session", capture_id, guard_session_id))

    def ingest_event(self, capture_id, event_type, data):
        """Record the call."""
        self.calls.append(("ingest_event", capture_id, event_type, data))

    def get_capture_sessions(self, capture_id):
        """No sessions."""
        return None

    def get_capture_events(self, capture_id):
        """No events."""
        return None

    def update_root_trust(self, *args):
        """Record the call."""
        self.calls.append(("update_root_trust", *args))


@pytest.fixture
def database(monkeypatch):
    """FakeDb in place of db/db.py, with the sessions blueprint imported against it."""
    fake = FakeDb()
    monkeypatch.setitem(sys.modules, "db.db", fake)
    for name in ("sessions", "sessions.sessions", "machinelearning.classifier"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    return fake


@pytest.fixture
def client(database):
    """A test client of an app with only the sessions blueprint."""
    sessions = importlib.import_module("sessions")
    app = Flask(__name__)
    app.config.update(API_TITLE="test", API_VERSION="1", OPENAPI_VERSION="3.0.2")
    Api(app).register_blueprint(sessions.blp)
    return app.test_client()


def test_a_capture_started_with_a_guard_session_id_is_linked_to_it(client, database):
    response = client.post("/sessions/", json={"author_id": "own_u1", "guard_session_id": GUARD_SESSION_ID})
    assert response.status_code == 201
    assert response.get_json()["session_id"] == CAPTURE_ID
    assert ("link_capture_to_guard_session", CAPTURE_ID, GUARD_SESSION_ID) in database.calls


@pytest.mark.parametrize("meta", [{"author_id": "own_u1"}, {"guard_session_id": ""}, {"guard_session_id": 7}])
def test_a_capture_without_a_guard_session_id_is_not_linked(client, database, meta):
    assert client.post("/sessions/", json=meta).status_code == 201
    assert not [call for call in database.calls if call[0] == "link_capture_to_guard_session"]


@pytest.mark.parametrize("headers", [{}, {"X-Guard-Secret": "wrong"}])
def test_starting_a_capture_needs_the_relay_secret_when_it_is_set(client, database, monkeypatch, headers):
    monkeypatch.setenv("GUARD_SHARED_SECRET", RELAY_SECRET)
    assert client.post("/sessions/", json={}, headers=headers).status_code == 403
    assert database.calls == []


@pytest.mark.parametrize("headers", [{}, {"X-Guard-Secret": "wrong"}])
def test_posting_events_needs_the_relay_secret_when_it_is_set(client, database, monkeypatch, headers):
    monkeypatch.setenv("GUARD_SHARED_SECRET", RELAY_SECRET)
    assert client.post(f"/sessions/{CAPTURE_ID}/events", json=EVENT, headers=headers).status_code == 403
    assert database.calls == []


def test_the_relay_with_the_secret_can_start_a_capture_and_post_events(client, database, monkeypatch):
    monkeypatch.setenv("GUARD_SHARED_SECRET", RELAY_SECRET)
    headers = {"X-Guard-Secret": RELAY_SECRET}
    assert client.post("/sessions/", json={}, headers=headers).status_code == 201
    assert client.post(f"/sessions/{CAPTURE_ID}/events", json=EVENT, headers=headers).status_code == 202


def test_with_a_guard_secret_an_unsigned_guard_session_id_is_not_linked(client, database, monkeypatch):
    monkeypatch.setenv("GUARD_SESSION_SECRET", GUARD_SECRET)
    assert client.post("/sessions/", json={"guard_session_id": GUARD_SESSION_ID}).status_code == 201
    assert not [call for call in database.calls if call[0] == "link_capture_to_guard_session"]


def test_with_a_guard_secret_a_signed_guard_session_id_is_linked(client, database, monkeypatch):
    monkeypatch.setenv("GUARD_SESSION_SECRET", GUARD_SECRET)
    signed_id = sign_guard_session_id(RAW_GUARD_ID, GUARD_SECRET)
    assert client.post("/sessions/", json={"guard_session_id": signed_id}).status_code == 201
    assert ("link_capture_to_guard_session", CAPTURE_ID, signed_id) in database.calls


def created_meta(database):
    """The metadata the endpoint passed to create_capture."""
    return next(call[1] for call in database.calls if call[0] == "create_capture")


def test_a_live_capture_keeps_device_details_but_not_the_labels_a_visitor_sent(client, database):
    meta = {"author_type": "human", "author_id": "own_u1", "source": "own", "bot_name": "x", "os": "Windows"}
    assert client.post("/sessions/", json=meta).status_code == 201
    stored = created_meta(database)
    assert (stored["source"], stored["author_id"], stored["os"]) == ("live", "live", "Windows")
    assert "bot_name" not in stored


@pytest.mark.parametrize("headers", [{}, {"X-Data-Collection-Secret": "wrong"}])
def test_labels_are_dropped_without_the_data_collection_secret(client, database, monkeypatch, headers):
    monkeypatch.setenv("DATA_COLLECTION_SECRET", COLLECTION_SECRET)
    client.post("/sessions/", json={"author_type": "bot", "source": "own"}, headers=headers)
    assert created_meta(database)["source"] == "live"


def test_a_data_collection_run_keeps_its_labels(client, database, monkeypatch):
    monkeypatch.setenv("DATA_COLLECTION_SECRET", COLLECTION_SECRET)
    meta = {"author_type": "bot", "author_id": "own_u1", "source": "own"}
    client.post("/sessions/", json=meta, headers={"X-Data-Collection-Secret": COLLECTION_SECRET})
    assert created_meta(database) == meta
