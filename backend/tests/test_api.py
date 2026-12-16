import requests

BASE_URL = "http://127.0.0.1:5000/sessions"

# 1. Start a new session (POST /sessions/)
res = requests.post(
    f"{BASE_URL}/",
    json={
        "author_id": "own_u001",
        "os": "Windows",
        "browser_name": "Chrome",
        "screen_width_px": 1920,
        "screen_height_px": 1080,
    },
)
print("1. Create Session:", res.status_code, res.json())
assert res.status_code == 201
capture_id = res.json()["session_id"]

# 2. Retrieve the session (GET /sessions/<id>)
res = requests.get(f"{BASE_URL}/{capture_id}")
print("2. Get Session:", res.status_code, res.json())
assert res.status_code == 200

# 3. Send a batch of keystroke events (POST /sessions/<id>/events)
res = requests.post(
    f"{BASE_URL}/{capture_id}/events",
    json={
        "event_type": "keystroke",
        "timestamp": "2026-11-23T15:58:00Z",
        "data": {
            "segment_no": 1,
            "task": "free_text",
            "prompt": "The quick brown fox",
            "text_length": 2,
            "events": [
                {"seq": 1, "key": "T", "t_down_ms": 120, "t_up_ms": 195},
                {"seq": 2, "key": "h", "t_down_ms": 240, "t_up_ms": 310},
            ],
        },
    },
)
print("3. Ingest Keystrokes:", res.status_code, res.json())
assert res.status_code == 202

# 4. Send a batch of mouse events (POST /sessions/<id>/events)
res = requests.post(
    f"{BASE_URL}/{capture_id}/events",
    json={
        "event_type": "mouse",
        "timestamp": "2026-11-23T15:58:01Z",
        "data": {
            "events": [
                {"event_idx": 1, "t_ms": 150, "x_px": 500, "y_px": 320, "action": "move"},
                {"event_idx": 2, "t_ms": 400, "x_px": 512, "y_px": 330, "button": "left", "action": "click"},
            ],
        },
    },
)
print("4. Ingest Mouse:", res.status_code, res.json())
assert res.status_code == 202

# 5. Test 404 handling on a fake UUID
fake_id = "00000000-0000-0000-0000-000000000000"
res = requests.get(f"{BASE_URL}/{fake_id}")
print("5. Fake ID Check:", res.status_code, res.json())
assert res.status_code == 404