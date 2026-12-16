# BotBuster

> **Group project.** Built by a team for a University of Southampton COMP3226
> group project (2025–26). This repo starts from the code as submitted; every
> setting, address and secret is read from the environment (see
> [Configuration](#configuration)).

Detects bots and AI agents from how a visitor behaves (mouse movement,
keystrokes, browsing), and challenges suspicious visitors with a captcha.

## Repository layout

| Folder | What it is | Docs |
| --- | --- | --- |
| `backend/` | Flask API (sessions, events, metrics, guard session helpers) backed by Postgres, plus the captcha examiner (serves the captcha page, hands out challenges, keeps the answers and marks them) and the bot detection models | [backend/README.md](backend/README.md) |
| `captcha_generator/` | Small Node helper the backend runs to draw each captcha picture (a command, not a server) | [captcha_generator/README.md](captcha_generator/README.md) |
| `react_frontend/` | Captcha page with Easy/Medium/Hard tiers of open-source challenges, two variants each | [react_frontend/README.md](react_frontend/README.md) |
| `website_guard/` | Guard reverse proxy: sends unverified visitors to the captcha and injects the scanner into pages | [website_guard/README.md](website_guard/README.md) |
| `sauron/` | The scanner (`scanner.js`), its websocket server (`ws_sauron.py`) and the Sauron browser extension | [sauron/README.md](sauron/README.md) |

## Configuration

Nothing is hard-coded: every setting, address and secret comes from one `.env`
file at the repository root, which every part (backend, website guard,
`ws_sauron`, the frontend's dev server and build, and the scripts) loads.
Variables already set in the shell take precedence over it.

```bash
cp .env.example .env            # Windows: copy .env.example .env
```

[`.env.example`](.env.example) lists every setting, grouped by part, and marks
each one:

| Mark | Meaning |
| --- | --- |
| `[required]` | That part does not work without it |
| `[production]` | Not needed to try it locally, but set it for any real deployment: the default is a local address or an unsigned, insecure mode |
| `[optional]` | Has a sensible default; leave it blank to keep that |

- **To try it locally**, only the database settings (`DBHOST`, `DBNAME`,
  `DBUSER`, `DBPASSWORD`, `SSLMODE`) are needed. Everything else defaults to
  local addresses, and the parts log a warning for each secret left unset.
- **For a deployment**, also set `GUARD_SESSION_SECRET`, `GUARD_SHARED_SECRET`
  and `CAPTCHA_COOKIE_SECRET` (each shared by the parts that need it, so set
  once), `RETURN_URL`, and the addresses `BACKEND_URL`, `CAPTCHA_URL`,
  `API_BASE` and `SCANNER_WS_URL`. Generate each secret with
  `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
- **Only for specific jobs**: `E2E_ORIGIN_DIR` (the local end-to-end script),
  `BOUN_DIR` and `KEYSTROKE_DYNAMICS_DIR` (importing the public datasets), and
  `DATA_COLLECTION_SECRET` (a local relay collecting labelled data).

`.env` is gitignored; never commit real values.

## Getting started

Each part is set up separately. See its README:

- **Backend**: [backend/README.md](backend/README.md) covers Python setup
  (including Node inside the venv with `nodeenv`), requirements, the
  database settings, running the API, the API docs, the captcha (how it
  works, its settings and endpoints), tests and the machine-learning code.
- **Captcha frontend**: [react_frontend/README.md](react_frontend/README.md)
  covers Node setup, local and server mode, the tiers and their open-source
  libraries and licences, running the dev server, the project structure and
  current limitations.
- **Captcha pictures**: [captcha_generator/README.md](captcha_generator/README.md)
  covers the Node helper the backend runs to draw each challenge, what it
  prints, its libraries and licences.
- **Website guard**: [website_guard/README.md](website_guard/README.md) covers
  running the guard, its config and signing secret, its caveats and its
  control flow.
- **Scanner and Sauron**: [sauron/README.md](sauron/README.md) covers the
  scanner, setting up and running the websocket server and its tests, and
  loading the Sauron extension in Firefox.

## Python environments

Each Python folder (`backend/`, `website_guard/`, `sauron/`) has its own
`requirements.txt` and its own virtual environment in `<folder>/.venv`
(gitignored). Always work on a folder with **that folder's** environment
active. You need Python 3.11 or newer.

You can use either plain `venv` + `pip` (comes with Python) or
[uv](https://docs.astral.sh/uv/) (much faster, same result). Pick one per
environment.

### Getting uv (optional)

Check whether you already have it:

```bash
uv --version
```

If that fails, install it with one of:

```bash
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
# or
winget install --id=astral-sh.uv -e

# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
# or, on macOS
brew install uv

# Anywhere Python already works
pip install uv
```

Open a new terminal afterwards so `uv` is on your PATH.

### Creating a folder's environment

Run these from inside the folder (`backend/`, `website_guard/` or `sauron/`).

With uv:

```bash
uv venv                              # creates .venv in this folder
uv pip install -r requirements.txt
```

With plain venv + pip:

```bash
python -m venv .venv
# activate it (see below), then:
pip install -r requirements.txt
```

### Activating it

You need the environment active to run the code with plain `python`:

| Shell | Command |
| --- | --- |
| PowerShell | `.venv\Scripts\Activate.ps1` |
| Command Prompt | `.venv\Scripts\activate.bat` |
| Git Bash | `source .venv/Scripts/activate` |
| macOS / Linux | `source .venv/bin/activate` |

Run `deactivate` to leave it. If PowerShell refuses to run the script, allow
local scripts once with
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

With uv you can skip activation: `uv run python app.py` (or any command) runs
it inside this folder's `.venv`.

### Updating a folder's requirements

After installing a new package, freeze from inside that folder with its
environment active:

```bash
uv pip freeze > requirements.txt     # uv environments
pip freeze > requirements.txt        # venv + pip environments
```

Use `uv pip freeze` in a uv environment: `uv venv` does not put `pip` inside
`.venv`, so a bare `pip freeze` there lists your global Python packages
instead.

Never freeze from an environment that has more than one folder's packages
installed, or they will leak into that folder's list.

### The root requirements.txt

The root `requirements.txt` has no packages of its own; it only includes each
folder's list. Use it for a quick all-in-one install from the repo root
(`uv pip install -r requirements.txt` or `pip install -r requirements.txt`),
but never freeze from that environment or into the root file.
