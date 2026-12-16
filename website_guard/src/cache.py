import asyncio
from time import time

cached_requests = {}
cache_lock = asyncio.Lock()

async def cache_request(guard_session_id, receipt, data, expires):
    async with cache_lock:
        cached_requests[receipt] = (guard_session_id, expires, data)

async def uncache_request(guard_session_id, receipt, delete=True):
    async with cache_lock:
        cached = cached_requests.get(receipt)
        if cached is None:
            return None
        cached_guard_session_id, expire_time, data = cached
        expired = expire_time < time()
        if expired:
            del cached_requests[receipt]
            return None
        if guard_session_id != cached_guard_session_id:
            return None
        if delete:
            del cached_requests[receipt]
        return data
