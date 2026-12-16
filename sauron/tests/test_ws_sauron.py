"""ws_sauron against a stand-in backend: starting a capture, forwarding events and asking for scores."""

import asyncio
import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ws_sauron

CAPTURE_ID = "cap-1"
START = json.dumps({"author_id": "own_ug", "source": "own", "guard_session_id": "g"})
EVENT = json.dumps({"event_type": "mouse", "timestamp": "2026-12-09T00:00:00Z", "data": {"event_idx": 0}})


class FakeWebSocket:
    """Delivers the given messages and records the replies."""

    def __init__(self, messages):
        """Deliver messages in order."""
        self.messages = messages
        self.replies = []

    async def _messages(self):
        for message in self.messages:
            yield message

    def __aiter__(self):
        """The messages, as the websockets library yields them."""
        return self._messages()

    async def send(self, reply):
        """Record a reply."""
        self.replies.append(json.loads(reply))


@pytest.fixture
def backend(monkeypatch):
    """A stand-in backend that records the requests ws_sauron makes."""
    requests = []

    def respond(request):
        requests.append(request)
        if request.url.path == "/sessions/":
            return httpx.Response(201, json={"session_id": CAPTURE_ID})
        if request.url.path.endswith("/events"):
            return httpx.Response(202, json={"status": "accepted"})
        return httpx.Response(200, json={})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        ws_sauron.httpx,
        "AsyncClient",
        lambda **options: real_client(transport=httpx.MockTransport(respond), **options),
    )
    return requests


def run(messages):
    """Run the handler over the messages and return the fake socket."""
    websocket = FakeWebSocket(messages)
    asyncio.run(ws_sauron.handler(websocket))
    return websocket


def classify_requests(requests):
    """The scoring requests among the recorded ones."""
    return [request for request in requests if request.url.path == f"/sessions/{CAPTURE_ID}/classify"]


def test_the_first_message_starts_a_capture_and_the_rest_are_forwarded_as_events(backend):
    websocket = run([START, EVENT, EVENT])
    assert websocket.replies == [{"success": 1}] * 3
    assert backend[0].url.path == "/sessions/"
    assert json.loads(backend[0].content)["guard_session_id"] == "g"
    assert [request.url.path for request in backend[1:3]] == [f"/sessions/{CAPTURE_ID}/events"] * 2


def test_a_capture_is_scored_every_window_of_events_and_when_the_socket_closes(backend):
    run([START] + [EVENT] * (ws_sauron.EVENTS_PER_SCORE + 2))
    scored_after = [backend.index(request) for request in classify_requests(backend)]
    assert scored_after == [ws_sauron.EVENTS_PER_SCORE + 1, len(backend) - 1]


def test_a_capture_with_no_new_events_is_not_scored_again_on_close(backend):
    run([START] + [EVENT] * ws_sauron.EVENTS_PER_SCORE)
    assert len(classify_requests(backend)) == 1


def test_scoring_sends_the_shared_secret_when_it_is_set(backend, monkeypatch):
    monkeypatch.setenv("GUARD_SHARED_SECRET", "shh")
    run([START, EVENT])
    assert classify_requests(backend)[0].headers["X-Guard-Secret"] == "shh"


def test_a_message_that_is_not_json_is_answered_with_a_failure(backend):
    assert run(["not json"]).replies == [{"success": 0}]
