import asyncio
import httpx

import session_ids
from session_ids import as_session_id


async def get_child_session_id_valid(session_id, config):
    session_id = as_session_id(session_id)
    if session_id is None:
        return {"is_trusted": False, "is_temp": False}

    async with httpx.AsyncClient(
            base_url = config["database"]["url"], 
            timeout = config["database"]["timeout"]
        ) as client:

        r = await client.get(f"/guard/child-sessions/{session_id}/valid")
        r.raise_for_status()
    return r.json()


async def update_temporal_session_id(temp_session_id, config):
    new_session_id = session_ids.new_session_id()
    async with httpx.AsyncClient(
            base_url = config["database"]["url"], 
            timeout = config["database"]["timeout"]
        ) as client:

        r = await client.put(
                "/guard/sessions/temporal", 
                json = {
                    "temp_session_id": as_session_id(temp_session_id), 
                    "new_session_id": new_session_id
                }
        )
        r.raise_for_status()

    return new_session_id.encode("ascii")


async def store_requested_uri(session_id, requested_uri, expires, config):
    async with httpx.AsyncClient(
            base_url = config["database"]["url"], 
            timeout = config["database"]["timeout"]
        ) as client:

        r = await client.put(
                "/guard/kv", 
                json = {
                    "key": as_session_id(session_id), 
                    "value": requested_uri.decode("latin-1"), 
                    "expires_at": int(expires * 1000)
                }
        )
        r.raise_for_status()
