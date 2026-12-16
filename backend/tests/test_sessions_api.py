"""The /sessions endpoints the scanner websocket calls, against a stand-in database."""

import importlib
import sys

import pytest
from flask import Flask
from flask_smorest import Api

CAPTURE_ID = "5b0f6c3e-2a4d-4a8e-9a51-3c1f2b7d9e10"
GUARD_SESSION_ID = "0039511d-ce7c-4aff-b73d-7e9845f7e590"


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
