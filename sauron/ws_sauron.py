import asyncio
import httpx
import websockets
import json
import os

LISTEN_PORT = int(os.getenv("LISTEN_PORT", "26141"))

API_BASE = os.getenv("API_BASE", "http://127.0.0.1:5000")
API_TIMEOUT = int(os.getenv("API_TIMEOUT", "120"))
EVENTS_PER_SCORE = int(os.getenv("EVENTS_PER_SCORE", "128"))


def relay_headers():
    headers = {}
    secret = os.getenv("GUARD_SHARED_SECRET")
    if secret:
        headers["X-Guard-Secret"] = secret
    collection_secret = os.getenv("DATA_COLLECTION_SECRET")
    if collection_secret:
        headers["X-Data-Collection-Secret"] = collection_secret
    return headers


async def score(client, session_id):
    try:
        r = await client.post(f"/sessions/{session_id}/classify", headers=relay_headers())
        r.raise_for_status()
    except httpx.HTTPError as e:
        print(f"Scoring capture {session_id} failed: {e}")


async def handler(ws):
    session_id = None
    events_since_score = 0
    async with httpx.AsyncClient(base_url=API_BASE, timeout=API_TIMEOUT) as client:
        try:
            async for message in ws:
                try:
                    data = json.loads(message)
                    if session_id == None:
                        r = await client.post("/sessions/", json=data, headers=relay_headers())
                        r.raise_for_status()
                        session_id = r.json()["session_id"]
                        await ws.send('{"success": 1}')
                        continue

                    r = await client.post(f"/sessions/{session_id}/events", json=data, headers=relay_headers())
                    r.raise_for_status()
                    assert r.json()["status"] == "accepted"
                    await ws.send('{"success": 1}')

                except:
                    await ws.send('{"success": 0}')
                    continue

                events_since_score += 1
                if events_since_score >= EVENTS_PER_SCORE:
                    events_since_score = 0
                    await score(client, session_id)
        finally:
            if session_id and events_since_score:
                await score(client, session_id)


async def main():
    async with websockets.serve(handler, "0.0.0.0", LISTEN_PORT):
        print(f"Listening on ws://localhost:{LISTEN_PORT}")
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
