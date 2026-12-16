# BotBuster

**Tells people from bots by how they move and type, and gives anyone who looks
automated a captcha as hard as they look suspicious.**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Tests](https://img.shields.io/badge/tests-179%20passing-16A34A)

> **Group project.** Built by a team for a University of Southampton COMP3226
> group project (2025–26). This repo starts from the code as submitted; every
> setting, address and secret is read from the environment (see
> [Configuration](#configuration)).

<p align="center">
  <img src="media/demo.gif" alt="How a visit is scored (website guard, scanner, two 1D CNNs, p(human), then trusted, easy, medium or hard), then all six captcha puzzles being solved: jigsaw slider, solve the sum, drag the piece into place, click characters in order, rotate to match and type the text, and finally the re-score after a right answer" width="760"/>
</p>

## How it works

```mermaid
flowchart LR
    V([Visitor]) --> G[Website guard<br/>reverse proxy]
    G -- injects --> S[Scanner<br/>mouse + keystrokes]
    S -- websocket --> W[ws_sauron<br/>relay]
    W --> B[Backend<br/>two 1D CNNs]
    B -- "p(human) ≥ 0.75" --> OK([Straight through])
    B -- "below 0.75" --> C[Captcha<br/>easy / medium / hard]
    C -- right answer, re-scored --> OK
    C -- still looks like a bot --> C
```

1. The **website guard** sits in front of a site as a reverse proxy. It
   injects the **scanner** into every HTML page and sends visitors it cannot
   vouch for to the captcha.
2. The scanner streams mouse movement, clicks and keystrokes over a websocket
   to **ws_sauron**, which relays them to the backend and asks for a score
   every 128 events.
3. Two small **1D convolutional networks**, one for mouse movement and one for
   keystrokes, score the capture in fixed-length windows and average into
   `p_human`.
4. `p_human` decides what happens: 0.75 and above is trusted and goes straight
   through; below that the visitor gets an **Easy** (from 0.55), **Medium**
   (from 0.30) or **Hard** captcha.
5. The scanner runs on the captcha page too. After a right answer the backend
   re-scores the visit from how the puzzle was solved, then sends the visitor
   back with a signed pass cookie, or gives them another captcha if they still
   look automated.

## Highlights

- **Behavioural detection.** Mouse windows of 128 events and keystroke windows
  of 64 keys, built from timing, speed, drags, clicks, hold and gap times.
  The networks are trained on labelled human and bot sessions, with importers
  for the public BOUN mouse-dynamics and a free-text keystroke dataset
  ([backend/README.md](backend/README.md#machine-learning)).
- **Six puzzle types in three tiers**, two per tier, all drawn by open-source
  libraries (go-captcha-react, @seepine/captcha, svg-captcha-browser and
  captcha.gif), with licences listed in
  [react_frontend/README.md](react_frontend/README.md#open-source-components).
- **Hard to game.** The server draws each challenge and keeps its answer;
  every challenge allows 3 tries in 120 seconds and belongs to one guard
  session; a visitor's tier is kept for 30 minutes so a reload cannot re-roll
  it; guard session ids and the pass cookie are signed; the backend scores the
  visit itself instead of trusting the browser.
- **Tested.** 179 tests: 159 for the backend (including each puzzle's answer
  check against the picture library's own), 8 for the guard, 5 for ws_sauron
  and 7 for the picture helper.

## Try it

### The captcha page, in a minute

The frontend's local mode generates and checks challenges in the browser, so
it needs no backend or database:

```bash
cd react_frontend
npm install
npm run dev
```

Open <http://localhost:5173/?tier=easy> (or `medium`, `hard`). **New
challenge** switches to the tier's other puzzle type.

### The whole system

Copy `.env.example` to `.env` and set the database settings (see
[Configuration](#configuration)), set up each part as its README describes
([Setting up each part](#setting-up-each-part)), then
`python scripts/start_local_e2e.py --origin-dir <folder>` starts the backend,
ws_sauron and the guard in front of a static site served from that folder.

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

## Setting up each part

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

## Tests

Each suite runs on its own, with that folder's environment active:

| Part | Command | Tests |
| --- | --- | --- |
| Backend | `cd backend && python -m pytest tests` | 159 |
| Website guard | `cd website_guard && python -m pytest tests` | 8 |
| ws_sauron | `cd sauron && python -m pytest tests` | 5 |
| Picture helper | `cd captcha_generator && npm test` | 7 |
| Frontend | `cd react_frontend && npm run lint && npm run build` | type check and lint |

None of them needs a database or network. A few backend tests run the real
picture helper and are skipped when `captcha_generator/node_modules` is
missing.

## Demo GIF

[`scripts/demo_gif/`](scripts/demo_gif) rebuilds `media/demo.gif`: with the
frontend's dev server running, `record.py` solves each puzzle type on the
local-mode test bench in a headless browser, and `compose.py` adds the
captions and slides. It needs `pip install -r scripts/demo_gif/requirements.txt`
and `python -m playwright install chromium`.

## Python environments

<details>
<summary>Per-folder virtual environments with venv or uv: creating, activating and freezing them</summary>

Each Python folder (`backend/`, `website_guard/`, `sauron/`) has its own
`requirements.txt` and its own virtual environment in `<folder>/.venv`
(gitignored). Always work on a folder with **that folder's** environment
active. You need Python 3.11 or newer.

You can use either plain `venv` + `pip` (comes with Python) or
[uv](https://docs.astral.sh/uv/) (much faster, same result). Pick one per
environment.

#### Getting uv (optional)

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

#### Creating a folder's environment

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

#### Activating it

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

#### Updating a folder's requirements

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

#### The root requirements.txt

The root `requirements.txt` has no packages of its own; it only includes each
folder's list. Use it for a quick all-in-one install from the repo root
(`uv pip install -r requirements.txt` or `pip install -r requirements.txt`),
but never freeze from that environment or into the root file.

</details>
