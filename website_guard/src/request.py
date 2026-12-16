import asyncio
from http import HTTPStatus
from uuid import uuid4
from time import time
from functools import cache
import os
import traceback

from body import read_body
from cache import cache_request, uncache_request
from db import get_child_session_id_valid, store_requested_uri, update_temporal_session_id
from headers import ResponseHeaders, RequestHeaders
from pool import ConnectionPool
from session_ids import as_session_id, new_session_id


async def forward_request(headers, body, config):
    pool = ConnectionPool(
        config["origin_server"]["host"], 
        config["origin_server"]["port"], 
        config["origin_server"]["max_pool_size"]
    )

    if body == None:
        body = b""
    headers.set_length(len(body))
    headers.strip_conn_headers()

    async with pool.connection() as (origin_reader, origin_writer, origin_state):
        origin_writer.write(bytes(headers))
        origin_writer.write(body)
        await origin_writer.drain()

        interim_headers, response_headers, response_body, reusable = \
            await read_origin_response(origin_reader, headers.method)

        reusable &= not response_headers.requested_conn_close()
        origin_state["reusable"] = reusable
        return (interim_headers, response_headers, response_body)


async def return_response(writer, headers, body=b"", head_request=False):
    if not head_request:
        headers.set_length(len(body))
    writer.write(bytes(headers))
    writer.write(body)
    await writer.drain()


async def read_origin_response(reader, request_method):
    interim_headers = []

    while True:
        headers = await ResponseHeaders.read_headers(reader)
        status = headers.status.value
        if 100 <= status < 200:
            if headers.status == HTTPStatus.SWITCHING_PROTOCOLS:
                raise NotImplementedError("HTTP protocol upgrades are unsupported")
            interim_headers.append(headers)
            continue
        body, reusable = await read_body(reader, headers, request_method=request_method)
        return interim_headers, headers, body, reusable


@cache
def read_scanner_script(path):
    with open(path, "rb") as file:
        return file.read()


def inject_scanner(response_headers, response_body, guard_session_id, config):
    content_type = b"".join(response_headers[b"content-type"]).lower()
    content_encoding = b"".join(response_headers[b"content-encoding"]).lower()
    if not content_type.startswith(b"text/html") or content_encoding not in {b"", b"identity"}:
        return response_body

    script = read_scanner_script(config["scanner"]["path"]).replace(
        b"__GUARD_SESSION_ID__", as_session_id(guard_session_id).encode("ascii")
    )
    ws_url = os.getenv("SCANNER_WS_URL") or config.get("scanner", {}).get("ws_url")
    if ws_url:
        script = script.replace(b"__SCANNER_WS_URL__", ws_url.encode("ascii"))
    source = os.getenv("SCANNER_SOURCE") or config.get("scanner", {}).get("source")
    if source:
        script = script.replace(b"__SCANNER_SOURCE__", source.encode("ascii"))
    script_tag = b"<script>" + script + b"</script>"
    body_end = response_body.lower().rfind(b"</body>")
    if body_end == -1:
        return response_body + script_tag
    return response_body[:body_end] + script_tag + response_body[body_end:]


async def handler(client_reader, client_writer, config):
    try:
        tcp_conn_close_requested = False
        while not tcp_conn_close_requested:
            headers = await RequestHeaders.read_headers(client_reader)
            tcp_conn_close_requested = headers.requested_conn_close()

            if headers.method == b"OPTIONS":
                _, reusable = await read_body(client_reader, headers)
                tcp_conn_close_requested |= not reusable
                interim_headers, response_headers, response_body = await forward_request(headers, None, config)
                response_headers.strip_conn_headers()
                await return_response(client_writer, response_headers, response_body)
                continue

            guard_session_id = headers.get_cookie(config["cookies"]["session_id"]["keyname"].encode("ascii"))
            guard_receipt = headers.get_cookie(config["cookies"]["receipt"]["keyname"].encode("ascii"))

            body, reusable = await read_body(client_reader, headers)
            tcp_conn_close_requested |= not reusable
            is_head = headers.method == b"HEAD"

            session_id_status = await get_child_session_id_valid(guard_session_id, config)
            if session_id_status["is_trusted"]:
                cached_request = await uncache_request(guard_session_id, guard_receipt)
                if cached_request:
                    headers, body = cached_request

                session_id_promoted = session_id_status["is_temp"]
                if session_id_promoted:
                    guard_session_id = await update_temporal_session_id(guard_session_id, config)

                interim_headers, response_headers, response_body = await forward_request(headers, body, config)
                response_headers.clear_cookie(config["cookies"]["receipt"]["keyname"].encode("ascii"))
                if session_id_promoted:
                    response_headers.set_cookie(
                            config["cookies"]["session_id"]["keyname"].encode("ascii"), 
                            guard_session_id, 
                            int(time()) + config["cookies"]["session_id"]["ttl"]
                    )
                response_headers.strip_conn_headers()
                if response_headers.status in {HTTPStatus.NO_CONTENT, HTTPStatus.NOT_MODIFIED}:
                    is_head = True
                if not is_head:
                    response_body = inject_scanner(response_headers, response_body, guard_session_id, config)
                await return_response(client_writer, response_headers, response_body, head_request=is_head)
                continue

            if headers.is_navigation():
                guard_receipt = str(uuid4()).encode("ascii")
                guard_temporal_session_id = new_session_id().encode("ascii")

                expires = time() + config["cookies"]["receipt"]["ttl"]
                await cache_request(guard_temporal_session_id, guard_receipt, (headers, body), expires)
                await store_requested_uri(guard_temporal_session_id, headers.target, expires, config)

                response_headers = ResponseHeaders(status=HTTPStatus.SEE_OTHER)
                response_headers[b"Location"] = [
                    config["captcha"]["url"].encode("ascii")
                        + b"?session_id=" 
                        + guard_temporal_session_id
                ]
                response_headers.set_cookie(
                        config["cookies"]["session_id"]["keyname"].encode("ascii"), 
                        guard_temporal_session_id, 
                        int(time()) + config["cookies"]["session_id"]["ttl"]
                )
                response_headers.set_cookie(
                        config["cookies"]["receipt"]["keyname"].encode("ascii"), 
                        guard_receipt, 
                        int(time()) + config["cookies"]["receipt"]["ttl"]
                )
               
                await return_response(client_writer, response_headers, head_request=is_head)
                continue

            response_headers = ResponseHeaders(status=HTTPStatus.FORBIDDEN)
            await return_response(client_writer, response_headers)
            continue

    except asyncio.LimitOverrunError:
        response_headers = ResponseHeaders(status=HTTPStatus.REQUEST_HEADER_FIELDS_TOO_LARGE)
        response_headers[b"Connection"] = [b"close"]
        await return_response(client_writer, response_headers)

    except Exception as e:
        try:
            response_headers = ResponseHeaders(status=HTTPStatus.INTERNAL_SERVER_ERROR)
            response_headers[b"Connection"] = [b"close"]
            await return_response(client_writer, response_headers)
        except:
            pass
        traceback.print_exc()
    
    finally:
        client_writer.close()

        try:
            await client_writer.wait_closed()
        except:
            pass


