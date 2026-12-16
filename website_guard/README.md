# Website Guard
## Run
- Set up this folder's environment: `uv venv` then
  `uv pip install -r requirements.txt` (or venv + pip, see the
  [root README](../README.md#python-environments))
- Update config to be accurate, or set `BACKEND_URL` and `CAPTCHA_URL` (see
  Config and the root `.env.example`)
- Set `GUARD_SESSION_SECRET` (see Config)
- While in project/website_guard directory run `python src`. The scanner is
  read from `../sauron/scanner.js`, so keep the repository layout or change
  `scanner.path`
- Tests: `python -m pytest tests`

## Config
Guard configuration can be updated in `config.json` (or the file named by
`GUARD_CONFIG`). `BACKEND_URL` and `CAPTCHA_URL` in the environment override
`database.url` and `captcha.url`, which default to a local backend.

Set `GUARD_SESSION_SECRET` in the environment (at least 32 random characters,
the same value as the backend's). The guard then signs every session id it
issues (`<32 hex>-<HMAC-SHA256 in base64url>`) and ignores session cookies it
did not sign. Without it the guard issues plain UUIDs and says so at startup.

- Guard Runs on http://`address.host`:`address.port`
- Verified traffic is redirected to `origin_server.host`:`origin_server.port`
- There can be up to `origin_server.max_pool_size` concurrent TCP connections
  between the guard reverse proxy and the origin server
- Database API is at `database.url`, with requests timing out after
  `database.timeout` seconds
- Unverified traffic is redirected to `captcha.url`?session_id=<TSID>
- HTML pages sent to verified traffic get `scanner.path` injected before `</body>`
- Each cookie has a keyname, and a time to live (TTL) in seconds

## Caveats
- Cached Requests are `GET` on client side, but can be `POST` on origin side
- With verified `session_id`, can make any type of request origin allows
- When unverified, can only make `GET` and `POST` requests while interactively browsing
- `OPTIONS` requests can be made unverified
- Discards `OPTIONS` request body
- Does not forward interim `1xx` headers
- Only supports python `HTTPStatus` codes for origin
- Only supports HTTP/1.1
- Does not support any transfer coding (e.g. chunked)
- Does not support TLS
- Previous 3 caveats can be resolved using Cloudflare tunnel
- Only supports TCP
- Requires entire body to be read by guard before forwarding body to client
- Can only redirect to one origin server
- Must restart guard after changes to the configuration

## Cloudflare tunnel
Start Cloudflare tunnels from hostnames of your own to
- the websocket server: http://localhost:26141
- the guard: http://localhost:8080

This is used for the following reasons:
- Can deploy guard reverse proxy and websocket servers anywhere without changing
  any configurations
- Don't need to port forward
- No need for TLS support
- Only need to implement HTTP/1.1
- No need to support "chunked" encoding type

The tunnel token is read from the environment (`CLOUDFLARE_TUNNEL_TOKEN`, see
the root `.env.example`):
```
docker run cloudflare/cloudflared:latest tunnel   \
    --no-autoupdate run                           \
    --token "$CLOUDFLARE_TUNNEL_TOKEN"
```

## Pseudocode
```
func Handle Request(Request):
    if (request == OPTIONS):
        Forward Request to Website
        return Website Response
    
    guard_sessionid = GetCookie(HOST_SESSION_ID)
    guard_receipt = GetCookie(HOST_RECEIPT)
    
    if (guard_sessionid):
        valid = DB_check_valid_sessionid(guard_sessionid)

        // sessionid is passed in uri query, unsafe to use for too long, 
        // as soon as captcha Links temporal session id with captcha session id
        // we can generate a new sessionid that hasn't been in a uri, and tell 
        // the db we changed the linked sessionid to the new one
        if (valid == trusted but session ID needs updating):
            new_guard_sessionid = UUID4()
            SetCookie(HOST_SESSION_ID, new_guard_sessionid)
            DBUpdateSessionID(old=guard_sessionid, new=new_guard_sessionid)

        if (valid == trusted):
            if (guard_receipt and guard_receipt in CACHE):
                Forward CACHE[guard_receipt] to Website
                DelCookie(HOST_RECEIPT)
                return Website Response (with injected scanner.js)

            Forward Request to Website
            return Website Response (with injected scanner.js)
    
    guard_temporal_sessionid = UUID4()
    guard_receipt = UUID4()
    
    SetCookie(HOST_SESSION_ID, guard_temporal_sessionid)
    SetCookie(HOST_RECEIPT, guard_receipt)
    
    SetDBValue(key=guard_temporal_sessionid, value=requesturi, expires=soonish)
    
    CACHE[guard_receipt] = Request
    Return 303 Redirect to CAPTCHA?session_id=guard_temporal_sessionid
```
