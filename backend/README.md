# BotBuster backend

Flask API that stores visitor sessions, mouse and keystroke events, and
metrics in Postgres. It also runs the captcha (it serves the captcha page,
hands out challenges and marks the answers; see [Captcha](#captcha)) and
the machine-learning models that score sessions as human or bot.

## Layout

| Path | What it is |
| --- | --- |
| `app.py` | Creates the Flask app and registers the API blueprints |
| `sessions/` | Sessions API (routes in `sessions.py`, request/response schemas in `schemas.py`) |
| `metrics/` | Metrics API (routes in `metrics.py`, schemas in `schemas.py`) |
| `captcha/` | Captcha API and the captcha page (see [Captcha](#captcha)); uses the database when `DBHOST` is set |
| `guard/` | The `/guard/*` endpoints the website guard calls: session trust, linking, promoting temporary ids, and a key-value store for return URIs |
| `db/` | Database connection (`get_conn.py`) and query helpers (`db.py`) |
| `machinelearning/` | The bot detection models, their training and their saved weights (see [Machine learning](#machine-learning)) |
| `schema.sql` | Postgres table definitions |
| `openapi.json` | Exported OpenAPI spec |
| `tests/test_api.py` | End-to-end test of the sessions API |
| `tests/captcha_tests/` | pytest tests of the captcha, one file per feature (no database or running server needed) |
| `tests/test_sessions_api.py` | pytest tests of the sessions API with a stand-in database |
| `tests/conftest.py` | Lets pytest import the backend's packages, and keeps pytest from collecting `test_api.py` (a script that needs a running server) |

## Requirements

- Python 3.11 or newer
- A Postgres database for the sessions and metrics API. The captcha uses it
  too when `DBHOST` is set, and runs without it otherwise
- Node.js 24 or newer for the captcha pictures. It does not have to be
  installed system-wide: the setup below puts it inside this folder's virtual
  environment with `nodeenv` (BSD licence), which is in `requirements.txt`.

## Setup

From this folder, create a virtual environment and install the requirements.
The [root README](../README.md#python-environments) explains both options in
full, including how to install uv and how to activate in each shell.

With uv:

```bash
uv venv
uv pip install -r requirements.txt
```

With plain venv + pip:

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1      # PowerShell; Git Bash: source .venv/Scripts/activate; macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Then, with the environment still active, install Node into it and set up the
captcha (only needed for the captcha, but `flask run` serves it too):

```bash
nodeenv -p                      # puts node and npm inside .venv (Scripts\ on Windows, bin/ elsewhere)
node --version                  # check: v24 or newer, from .venv

cd ../captcha_generator
npm install                     # the picture libraries

cd ../react_frontend
npm install
VITE_CAPTCHA_MODE=server npm run build     # PowerShell: $env:VITE_CAPTCHA_MODE='server'; npm run build
cd ../backend
```

`nodeenv -p` downloads the latest Node release and adds it to the
environment's activate scripts. Without activating (for example in a uv
setup), run it by path: `.venv\Scripts\nodeenv -p` (macOS/Linux:
`.venv/bin/nodeenv -p`). The backend finds `node` in `.venv` even when the
environment is not activated. If Node is already installed elsewhere,
`nodeenv -p` can be skipped and
`CAPTCHA_NODE` set to its path instead (see [Captcha settings](#captcha-settings)).

`requirements.txt` here lists what the backend needs: the API, the
machine-learning code (`numpy`, `scikit-learn`, `torch`), the test tools (`pytest`,
`requests`), `gunicorn`, and `nodeenv` for installing Node into the
environment. Keep `backend/.venv` for backend packages only.
After installing something new, run `uv pip freeze > requirements.txt` (uv) or
`pip freeze > requirements.txt` (venv + pip) here with this environment active.

The database connection is read from the `.env` file at the repository root
(gitignored), which every part shares. From the root, copy
[.env.example](../.env.example) to `.env` and fill in your database details
(see [Configuration](../README.md#configuration)):

```bash
cp .env.example .env            # Windows: copy .env.example .env
```

| Variable | Meaning |
| --- | --- |
| `DBHOST` | Database server address |
| `DBNAME` | Database name |
| `DBUSER` | Database user |
| `DBPASSWORD` | That user's password |
| `SSLMODE` | `require` for a hosted database, `disable` for a local one |

The tables are defined in [schema.sql](schema.sql). Run it once against a new
database, for example with `psql -f schema.sql`.

## Running

```bash
flask --app app:create_app run
```

## Deploying

What the running backend needs besides this folder:

- **The rest of the repository.** The captcha page is read from
  `../react_frontend/dist`, the picture helper from `../captcha_generator`
  (with its `node_modules`) and the scanner from `../sauron/scanner.js`.
  Deploy the repository root, or point `FRONTEND_DIST`, `CAPTCHA_GENERATOR_DIR`
  and `SCANNER_SCRIPT` at copies (see [Captcha settings](#captcha-settings)).
  Without the scanner the page is still served, but no visit is scored.
- **The model files.** `machinelearning/artifacts/` (`mouse.pt`,
  `keystroke.pt`, `scalers.json`) is committed. The models load at startup
  only when `scalers.json` is there; without them
  `POST /sessions/{id}/classify` answers `503` and the captcha skips scoring.
- **Secrets, shared with the other parts.** `CAPTCHA_COOKIE_SECRET` is the
  backend's own. `GUARD_SESSION_SECRET` must match the website guard's.
  `GUARD_SHARED_SECRET`, when set, must match `ws_sauron`'s: every
  `/sessions` endpoint (starting a capture, posting events, classifying)
  refuses requests without it in `X-Guard-Secret`. `DATA_COLLECTION_SECRET` is
  set only on a relay used to collect labelled data: captures sent with it in
  `X-Data-Collection-Secret` keep their labels, and every other capture is
  stored as `source = 'live'` with the labels the visitor sent dropped.
- **The scanner websocket.** `scanner.js` connects to `SCANNER_WS_URL`
  (by default `ws://localhost:26141`), where `sauron/ws_sauron.py` listens
  (see [../sauron/README.md](../sauron/README.md)). While it is down no
  captures are made, so visits stay unscored.
- **One worker process.** See [Captcha limitations](#captcha-limitations).

## Using API docs

Once the server is running, the terminal shows its address. Go to
`http://<development-server-address>/openapi.json` for the most up-to-date raw
spec, or `http://<development-server-address>/swagger` for the more readable
Swagger UI.

## Tests

The pytest tests need nothing running. From this folder, with the
environment active:

```bash
python -m pytest tests
```

| File | Covers |
| --- | --- |
| `test_tiers_and_challenges.py` | Tier assignment and issuing challenges |
| `test_answer_submission.py` | Marking answers, the loop back to the captcha, where a passed visitor goes |
| `test_answer_checks.py` | The answer check of each puzzle type |
| `test_cookies.py` | The pass cookie and the captcha session cookie |
| `test_page.py` | Serving the built page with the scanner, and the 400 without a guard session id |
| `test_visitor_records.py` | Model tiers, linking sessions, continuing when trusted, trust after a pass, stored return URIs |
| `test_config.py` | Settings from environment variables |
| `test_scoring.py` | Scoring the visit's capture after a right answer |
| `test_guard_session_signing.py` | Accepting only guard-signed session ids when `GUARD_SESSION_SECRET` is set |
| `test_picture_helper.py` | Running the Node helper, and agreement with the picture library's own checks |

Shared stand-ins and helpers are in `captcha_support.py`, fixtures in that
folder's `conftest.py`. `tests/test_sessions_api.py` covers starting a capture
and linking it to a guard session.

Most of them use a stand-in for the Node helper. A few run the real helper
for every variant and compare the Python answer checks with the picture
library's own; they are skipped if `node` or `captcha_generator/node_modules`
is missing.

`tests/test_api.py` exercises the sessions API end to end against a running
server on `http://127.0.0.1:5000`. With the server running, in a second
terminal run:

```bash
python tests/test_api.py
```

## Captcha

The backend is also the captcha "examiner": the part that hands out captcha
challenges, knows their answers and marks each answer right or wrong. There
is no separate captcha server. It lives in `captcha/`. Challenges and answers
stay in memory; the database (`captcha/visitors.py`, through `db/db.py`) is
only asked about the visit: which tier the model assigned it, whether it is
trusted, and where the guard wants it sent back. Without `DBHOST` (in the
environment or `.env`), or when a query fails, the captcha carries on with a
random tier, no trust and `RETURN_URL`.

### What happens, in plain words

```
website guard ──303 /?session_id=R──► Flask: captcha page + /api/captcha/* ──► browser draws the challenge
                                         │
browser ──POST /captcha/submit──► Flask marks the answer
                                         ├── right: decision ─┬── back to site: cookie + 303 stored URI or RETURN_URL
                                         │                    └── another captcha: 303 /?session_id=R
                                         └── wrong: 303 /?session_id=R (a new challenge)
```

1. The website guard (`../website_guard/`) sends a suspicious visitor
   to `/?session_id=R`, where `R` is the guard's temporary session id (a
   UUID, or a signed id when `GUARD_SESSION_SECRET` is set). Flask serves the built
   captcha page there, and links `R` to the visitor's captcha session id (the
   `__Host-botbuster_captcha-session_id` cookie) in the database: a
   `RootSessionID` row for the captcha session, and `R` as its child in
   `SessionIDRelation` (Docs/Infra.md). The page carries the scanner
   (`../sauron/scanner.js`, inlined before `</body>` with `R` filled in), which
   sends the visitor's mouse movements to the scanner websocket. Its capture is
   linked to the same root session, so the model scores how the puzzle is
   solved.
2. The page asks `GET /api/captcha/assignment?session_id=R` for its difficulty
   tier (Easy, Medium or Hard) and whether the visit is already trusted. The
   tier is the one the model assigned (`get_tier_for_guard_session`), or a
   random one if the visit has not been scored yet. Flask keeps it for 30
   minutes, so reloading the page cannot get an easier one. A trusted visitor
   gets a **Continue to the site** button instead of a challenge, which posts
   to `POST /captcha/continue`.
3. The page asks `POST /api/captcha/challenges` for a challenge. Flask picks
   one of the tier's two puzzle types itself and runs the small Node helper in
   `../captcha_generator/` (`node src/generate.js <variant>`), which draws the
   picture and prints it together with the answer. Flask sends only the
   picture to the browser and keeps the answer in memory.
4. The visitor answers. The page posts a normal form to `POST /captcha/submit`
   and Flask checks the answer in Python:
   - wrong: back to the captcha page for a new challenge;
   - right: Flask first scores the visit's scanner capture
     (`get_capture_for_guard_session`, then the model through
     `captcha/scoring.py`), so the result reflects how this puzzle was solved.
     It does this itself rather than trust a result reported by the browser.
     Then it asks the database whether the visit is now trusted, and a
     decision (`captcha/decision.py`) sends the visitor back to the website
     with a signed pass cookie, or gives them another captcha when the model
     says the visit is not trusted. A visit the model could not score (no
     capture, fewer than 16 mouse events, or no loaded models) goes
     back to the website.

Back to the website means the request URI the guard stored for `R` (read
once with `get_db_value`, and joined to `RETURN_URL`'s scheme and host), or
`RETURN_URL` itself when none was stored.

| Tier | Puzzle types |
| --- | --- |
| Easy | jigsaw slider, solve the sum |
| Medium | drag the piece into place, click characters in order |
| Hard | rotate to match, type the text |

Rules that stop guessing:

- Each challenge allows 3 answers within 120 seconds, is removed once passed
  or used up, and belongs to the guard session id it was made for (an answer sent with
  another guard session id gets `403`).
- There is no cap on challenges or answers per guard session id. As
  Docs/Infra.md specifies, a failure sends the visitor back to the captcha
  page and this repeats until they pass. What keeps bots in the loop is the
  decision after a pass (`captcha/decision.py`), which follows the model's
  trust.
- Flask always picks the puzzle type itself and ignores the page's
  `keep_variant` and `avoid_variant` hints.
- Where a passed visitor goes comes only from the URI the guard stored or
  `RETURN_URL`, never from the request. A stored URI on another site is
  ignored.

### How answers are checked

The picture puzzles use the same maths as the JavaScript library that draws
them (@seepine/captcha 0.1.6), ported to Python in `captcha/checkers.py`, and a
test compares the two on hundreds of random answers:

| Puzzle | Counts as right when |
| --- | --- |
| Jigsaw slider | the piece is dropped within 5 px of the hole on each axis |
| Drag the piece into place | within 6 px of the hole on each axis |
| Rotate to match | the turn is from 8 degrees short of the exact answer to just under 8 degrees past it |
| Click characters in order | every character is clicked, in the hint strip's order, each within 16 px of its centre |
| Solve the sum | the typed number equals the result, ignoring spaces around it |
| Type the text | the typed letters equal the picture's, ignoring capitals and spaces around them |

### Captcha settings

Set in the root `.env` (see [Configuration](../README.md#configuration)) or
in the environment, which takes precedence.

| Variable | Default | Meaning |
| --- | --- | --- |
| `RETURN_URL` | `http://localhost:8080/` (the guard's port), with a warning | Where a passed visitor is sent: a full `http(s)` address or a path starting with `/`. `{session_id}` in it is replaced by the guard session id, e.g. `https://site.example/_guard/resume?session_id={session_id}`. |
| `CAPTCHA_COOKIE_SECRET` | random each start, with a warning | Key that signs the pass cookie (HMAC-SHA256), at least 32 characters. Without it, cookies stop verifying when Flask restarts. |
| `CAPTCHA_NODE` | `node` next to the running Python (from `nodeenv -p`), then on `PATH` | Path to the Node program, if it is somewhere else. |
| `CAPTCHA_GENERATOR_DIR` | `../captcha_generator` | Folder of the picture helper. |
| `FRONTEND_DIST` | `../react_frontend/dist` | Folder of the built captcha page. |
| `SCANNER_SCRIPT` | `../sauron/scanner.js` | The scanner the captcha page carries. When it cannot be read, the page is served without it. |
| `GUARD_SESSION_SECRET` | unset, with a warning | The key the website guard signs its session ids with (HMAC-SHA256), at least 32 characters; give the guard the same value. When set, only guard session ids the guard signed are accepted. When unset, any id of the right shape is. |

For example, in PowerShell before `flask run`:

```powershell
$env:RETURN_URL = 'https://site.example/_guard/resume?session_id={session_id}'
$env:CAPTCHA_COOKIE_SECRET = '<at least 32 random characters>'
```

(Git Bash and macOS/Linux: `export RETURN_URL='...'`.) A good secret comes
from `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

### Endpoints

The exact request and response shapes are in
[`../react_frontend/docs/backend_api.md`](../react_frontend/docs/backend_api.md).

| Method and path | Purpose |
| --- | --- |
| `GET /api/captcha/assignment?session_id=` | `{ tier, trusted }`: the model's tier (else random), kept per guard session id |
| `POST /api/captcha/challenges` | `{ challengeId, tier, variant, view }`; `400` bad guard session id, `409` wrong tier, `503` picture helper failed |
| `POST /captcha/submit` | Marks the answer; always a `303` redirect (to the site or back to `/?session_id=`), `403` for another guard session's challenge |
| `POST /captcha/continue` | For a trusted visit, `303` to the site; otherwise `303` back to `/?session_id=` |
| `GET /` and other paths | The built captcha page, with `/canvaskit.wasm` sent as `application/wasm`. Paths under `/api`, `/sessions`, `/metrics`, `/swagger` and `/openapi.json` are never answered with the page. Without a well-formed `session_id` in the query the page is refused with `400`, since only the guard sends visitors here. |

The four captcha endpoints also appear in `/swagger`.

### Cookies

Both cookies use the `__Host-` prefix (Docs/Infra.md), so they are always
`Secure`, `Path=/` and without a `Domain`; the browser rejects them
otherwise. Browsers accept `Secure` cookies over plain HTTP only from
`localhost`, so during development open the page at `http://localhost:5000`.

| Cookie | Set by | What it is |
| --- | --- | --- |
| `__Host-botbuster_captcha-session_id` | the page (`captcha/page.py`), when the visitor has no valid one | The captcha's own long-lived id for the visitor (43 URL-safe characters, 30 days, HttpOnly, SameSite=Lax), the root session that guard sessions will be linked to |
| `__Host-botbuster_captcha-pass` | `/captcha/submit` after a pass | The signed pass described below (10 minutes, HttpOnly, SameSite=Lax) |

### Pass cookie

`__Host-botbuster_captcha-pass=v1.<payload>.<signature>`: `<payload>` is base64url JSON
`{ guardSessionId, tier, variant, issuedAt, expiresAt }` (Unix seconds, valid for 10
minutes) and `<signature>` is the base64url HMAC-SHA256 of `v1.<payload>`
under `CAPTCHA_COOKIE_SECRET`. `verify_pass_cookie` in
`captcha/pass_cookie.py` checks it. The guard does not read it yet: it lets a
visitor through only when the database trusts their session.

### Captcha code layout

| Path | What it is |
| --- | --- |
| `captcha/routes.py` | The four endpoints |
| `captcha/page.py` | Serves the built page |
| `captcha/generator.py` | Runs the Node picture helper |
| `captcha/checkers.py` | Answer checks per puzzle type |
| `captcha/answers.py` | Shape checks for submitted answers |
| `captcha/stores.py` | Open challenges and tier per guard session id (in memory, with locks) |
| `captcha/tiers.py` | Tiers and their puzzle types |
| `captcha/decision.py` | What happens after a right answer: another captcha when the model does not trust the visit |
| `captcha/scoring.py` | Scores a visit's scanner capture with the app's models |
| `captcha/visitors.py` | What the captcha asks the database about a visit |
| `captcha/pass_cookie.py` | Signed pass cookie |
| `captcha/session_cookie.py` | The captcha's own session cookie |
| `captcha/config.py` | Settings from environment variables |
| `captcha/examiner.py` | Bundles the above for the app |
| `captcha/guard_session.py` | Guard session id format and signature check |

### Captcha limitations

- Open challenges, tiers and counts are kept in the memory of one Python
  process. Run a single worker process: `flask run` does, and with gunicorn
  (Linux/macOS) use `gunicorn -w 1 --threads 8 "app:create_app()"`. Threads
  are fine, the stores use locks; several worker processes would each have
  their own memory, so a visitor's answer could reach a process that never
  saw the challenge. A restart forgets open challenges; visitors simply get a new
  one.
- Each picture starts a new `node` process (about 0.1 to 0.25 seconds).
- With no cap per guard session, a script can keep guessing: the Easy sum
  has under thirty possible answers. Only the model's trust stops that, so a
  script it scores as human, or never scores, is not stopped. Rate limiting
  per visitor (for example per IP address) would belong in the guard.
- A visit the model has not scored, because the scanner sent too little or
  nothing (blocked scripts, no mouse), gets a random tier, and a right answer
  returns it to the site with a pass cookie. The guard keeps trusting the visit
  only when the scanner started a capture for it, which the model can still
  score and revoke; with no capture at all the visit is not trusted.
- Without `GUARD_SESSION_SECRET`, guard session ids are only checked for
  shape, so a script can make one up to re-roll its tier. With it, only ids the
  guard signed are accepted. Signing does not stop a visitor sending fake
  mouse movement for their own real session id: the scanner runs in their
  browser, so anything it reports can be forged.

## Machine learning

Visits are scored by two small 1D convolutional networks, one for mouse
movement and one for keystrokes, trained on labelled human and bot sessions.

- `machinelearning/train.py`: loads the labelled sessions from the database
  (human or bot from `Users.author_type`; live captures are left out), cuts them into fixed-length windows
  (mouse: 128 events with a stride of 64, from time and position changes,
  speed, drags and clicks; keystrokes: 64 keys with a stride of 32, from hold
  and gap times and the kind of key), trains both networks and saves
  `artifacts/mouse.pt`, `artifacts/keystroke.pt` and `artifacts/scalers.json`.
  Run it from this folder with `python -m machinelearning.train`, with the
  database in the root `.env`.
- `machinelearning/classifier.py`: loads the saved models at startup.
  `score_capture` averages the two networks over a capture's windows into
  `p_human`, picks a tier from it (`0.75` and above trusted, then easy from
  `0.55`, medium from `0.30`, else hard) and stores both on the visit's
  `RootSessionID` row. `POST /sessions/{id}/classify` and the captcha (after a
  right answer) call it. A capture needs at least 16 mouse events, or a typing
  segment of at least 12 keys, to be scored.
- `machinelearning/merge_datasets.py`: imports the BOUN mouse dynamics and a
  free-text keystroke dataset into Postgres as training data (the dataset
  folders are set at the bottom of the file).
- `machinelearning/feature_extraction.py` and `machinelearning/svm.py`: an
  earlier approach (hand-made speed and turning features with a one-class SVM
  or an SVC), not used when scoring.
