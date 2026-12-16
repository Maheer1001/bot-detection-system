# Sauron
## Cloudflare tunnel
To reach the websocket server from other machines, point a Cloudflare tunnel
hostname of your own at `http://localhost:26141` and run the tunnel with its
token from the environment (`CLOUDFLARE_TUNNEL_TOKEN`, see the root
`.env.example`):
```
docker run cloudflare/cloudflared:latest tunnel --no-autoupdate run --token "$CLOUDFLARE_TUNNEL_TOKEN"
```

## Scanner
`scanner.js` records mouse movement, presses and releases in the visitor's
browser and sends them to the websocket server: `SCANNER_WS_URL` when the
guard or backend sets it, otherwise `ws://localhost:26141`. The website guard
injects it into the HTML pages it serves and the backend inlines it into the
captcha page, each replacing `__GUARD_SESSION_ID__` with the visitor's guard
session id, which links the capture to the visit.

## Websocket server
```
python ws_sauron.py
```
`ws_sauron.py` starts a capture on the backend for each connection
(`POST /sessions/`), forwards each event (`POST /sessions/{id}/events`) and
asks the backend to score the capture every 128 events and when the
connection closes. If the backend sets `GUARD_SHARED_SECRET`, set the same
value in this server's environment; it is sent with every call. Set
`DATA_COLLECTION_SECRET` only on a relay used to collect labelled data, so the
backend keeps the labels its captures carry. Such a relay listens on
`127.0.0.1` only; never expose it to live visitors (for example through a
tunnel), as it vouches for every label it forwards.
Set it up in its own virtual environment in this folder. The
[root README](../README.md#python-environments) explains both options in full,
including how to install uv and how to activate in each shell.

With uv:

```
uv venv
uv pip install -r requirements.txt
uv run python ws_sauron.py
```

With plain venv + pip:

```
python -m venv .venv
.venv\Scripts\Activate.ps1      # PowerShell; Git Bash: source .venv/Scripts/activate; macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

After adding a package, run `uv pip freeze > requirements.txt` (uv) or
`pip freeze > requirements.txt` (venv + pip) here with this environment active.

## Tests
```
python -m pytest tests
```
Run from this folder with its environment active. The tests use a stand-in backend, so
they need no network.

## Extension
This can then connect to sauron, enable it by navigating to `about:debugging->This Firefox->Load Temporary Add-on...` then pick sauron/web_extension/manifest.json.


