# Captcha backend API (what the frontend expects)

The page runs in one of two modes, chosen at build time by `VITE_CAPTCHA_MODE`:

| Mode | Set with | Challenges come from | Answers are checked by |
| --- | --- | --- | --- |
| `local` (default) | nothing | the browser (`src/captcha/local/`) | the browser (`src/captcha/challenge_store.ts`) |
| `server` | `VITE_CAPTCHA_MODE=server` | the Flask backend, through the endpoints below | the Flask backend |

This document describes what the backend provides for server mode. There is
no separate captcha server: the endpoints are part of the team's Flask backend
(`backend/captcha/` at the repository root; see the captcha section of
`backend/README.md`). The backend runs a small Node helper,
`captcha_generator/`, to draw each picture, and keeps and checks the answers
itself in Python. The TypeScript shapes are in
`src/captcha/source/contract.ts`; the requests are made by
`src/captcha/source/server.ts`.

## Overall flow

```
website guard ──redirect──► Flask backend
                              ▲     │
               /api/captcha/*,│     │ page, challenge images,
          /captcha/submit form│     ▼ cookies, 303 redirect
                            browser (this page)
```

1. The website guard sends the visitor to the captcha page with its guard session id
   in the query: `https://<captcha host>/?session_id=<token>`, its temporary
   session id (Docs/Infra.md). The page sends it to the endpoints below as
   `session_id`
   (`website_guard/src/session_ids.py` makes the token: a UUID, or with
   `GUARD_SESSION_SECRET` set, a signed id; the guard also sets it as its own
   HttpOnly session cookie). The URL is the same for
   every visitor and every challenge; the page never chooses its own tier.
2. The Flask backend serves the built page (`dist/`) for that URL. Without a
   well-formed `session_id` it answers `400` instead (Docs/Infra.md).
3. The page asks `GET /api/captcha/assignment` for its tier, then
   `POST /api/captcha/challenges` for a challenge, and draws it.
4. The visitor answers. The page posts an ordinary HTML form to
   `POST /captcha/submit` with the answer. The server checks it and replies
   `303 See Other` with a `Location` header. The captcha is a loop: a wrong
   answer leads back to the captcha page for a new challenge; a correct answer
   leads to a decision, either back to the site (with a pass cookie) or
   another captcha. The decision follows the bot detection model: an untrusted
   visit gets another captcha, a trusted one (or one the model has not scored
   yet) goes back to the site. An unscored visit stays trusted afterwards only
   if the scanner is capturing it.
5. A visitor the database already trusts sees a **Continue to the site**
   button instead of a challenge, which posts to `POST /captcha/continue`.

All requests go to the page's own origin, so cookies set by the backend
are sent with every request (`credentials: 'same-origin'`). During development
the Vite dev server forwards `/api/captcha/*` and `/captcha/submit` to
`CAPTCHA_SERVER_URL` (default `http://127.0.0.1:5000`), so the same holds.

## `GET /api/captcha/assignment?session_id=<token>`

Which tier this visitor gets, decided by the server, and whether the visit is
already trusted. The tier is the one the bot detection model assigned the
visit, or a random one if it has not scored it yet (the page's local mode
always draws at random). The tier is sticky per guard session id: the same
guard session id always gets the same tier, so reloading the page cannot
re-roll an easier one.

A missing or malformed guard session id (not 16 to 128 URL-safe base64
characters, or, when the backend has `GUARD_SESSION_SECRET`, not signed by the
guard) is answered with `400`, since a pass without a guard session id could
never reach the guard. The other endpoints and the page treat it the same way.

Response `200`:

```json
{ "tier": "easy", "trusted": false }
```

`tier` is one of `easy`, `medium`, `hard`. When `trusted` is `true` the page
shows a **Continue to the site** button instead of a challenge. Any non-2xx status shows "The
captcha could not be loaded" on the page.

## `POST /api/captcha/challenges`

A new challenge for the tier. The server keeps the solution; the response
carries only what the page draws.

Request body (JSON):

```json
{ "session_id": "<token or null>", "tier": "easy", "keep_variant": null, "avoid_variant": "jigsaw" }
```

| Field | Meaning |
| --- | --- |
| `keep_variant` | Set after the visitor used up a challenge's attempts in the page: a fresh challenge of the same variant is wanted. |
| `avoid_variant` | Set when the visitor pressed **New challenge**: a different variant is wanted. |

Both are hints, and the backend ignores them: it picks
the variant itself, so a script cannot steer every challenge to the variant
that is easiest to guess (the Easy sum has under thirty possible answers).

There is no limit on how many challenges one guard session id may be given
or how many answers it may send: as Docs/Infra.md specifies, the captcha is a
loop that repeats until the visitor passes.

`session_id` is required (`400` without a valid one). The tier used is always
the one assigned to the guard session id; a request whose `tier` differs from it is
answered with `409`, so the page cannot ask for an easier tier.

If the picture could not be made (for example Node is missing on the
backend), the request is answered with `503` and
`{ "error": "generator_failed" }`.

Response `200` or `201`:

```json
{ "challengeId": "<opaque id>", "tier": "easy", "variant": "jigsaw", "view": { "...": "..." } }
```

`view` depends on `variant`. Images are data URLs (`data:image/png;base64,...`,
`data:image/jpeg;base64,...`, `data:image/gif;base64,...` or
`data:image/svg+xml;...`) or URLs on the same origin.

| Variant | Tier | `view` fields | Generator used by `captcha_generator/` |
| --- | --- | --- | --- |
| `jigsaw` | easy | `image`, `thumb`, `thumbX`, `thumbY`, `thumbWidth`, `thumbHeight`, `width`, `height` | @seepine/captcha `generateSlideCaptcha` (basic) |
| `maths` | easy | `image`, `width`, `height` | svg-captcha `createCaptcha(text)` with the Rock Salt font |
| `rotate` | hard | `image`, `thumb`, `thumbSize`, `size` | @seepine/captcha `generateRotateCaptcha` |
| `click` | medium | `image`, `thumb`, `width`, `height`, `thumbWidth`, `thumbHeight` | @seepine/captcha `generateClickCaptcha` (text), with the hint strip fix from `vite_plugins/seepine_click_hint_fix.ts` |
| `dragdrop` | medium | same as `jigsaw` | @seepine/captcha `generateSlideCaptcha` (drag) |
| `text` | hard | `image`, `width`, `height` | captcha.gif `Captcha.generate` |

All of these run on Node, which is why the backend calls the helper in
`captcha_generator/` (`node src/generate.js <variant>`) rather than drawing in
Python. The page's local generators in `src/captcha/local/` use the same
options.

## `POST /captcha/submit`

Sent as a normal form post (`application/x-www-form-urlencoded`), not with
`fetch`, so the browser follows the response's redirect and leaves the page.

| Field | Contents |
| --- | --- |
| `session_id` | The guard's temporary session id from the page URL (empty if there was none) |
| `challenge_id` | The `challengeId` being answered |
| `variant` | The challenge's variant |
| `answer` | JSON, by variant (below) |

`answer` by variant, in picture pixels where relevant:

| Variant | `answer` |
| --- | --- |
| `jigsaw`, `dragdrop` | `{ "x": 121, "y": 34 }`: where the piece was dropped |
| `rotate` | `{ "angle": 312 }`: how far the picture was turned |
| `click` | `{ "clicks": [{ "x": 40, "y": 88 }, ...] }`: clicks in order |
| `maths`, `text` | `{ "text": "17" }`: what was typed |

Response: `303 See Other` with a `Location` header. Sending the visitor back
to the captcha page after a fail (`Location: /?session_id=<token>`) loads a new
challenge; any attempt counting is up to the server.

What the backend does:

| Case | Response |
| --- | --- |
| Correct answer, decision "back to the site" | Pass cookie `__Host-botbuster_captcha-pass` (HttpOnly, SameSite=Lax, Path=/, Secure), `303` to the URI the guard stored for the visit on `RETURN_URL`'s site, else to `RETURN_URL` (never a URL from the request) |
| Correct answer, decision "another captcha" | `303` to `/?session_id=<token>` |
| Wrong answer, or a `variant` or `answer` that does not fit the challenge | `303` to `/?session_id=<token>` |
| Unknown, expired (after 120 s) or used-up (3 attempts, or already passed) challenge | `303` to `/?session_id=<token>` |
| `session_id` differs from the guard session id the challenge was issued for | `403`, no attempt used |
| Missing or malformed `session_id` or `challenge_id` | `400` |

## `POST /captcha/continue`

A normal form post with one field, `session_id`, sent by the **Continue to the
site** button.

| Case | Response |
| --- | --- |
| The database trusts the visit | `303` to the site, as after a pass (no pass cookie) |
| Not trusted, or not scored yet | `303` to `/?session_id=<token>` |
| Missing or malformed `session_id` | `400` |

## Mouse and keyboard data

The page's own code does not record how the visitor moves or types. Flask
inlines the scanner (`sauron/scanner.js`) into the served page with the guard
session id filled in; it sends mouse events to the scanner websocket, which
stores them as a capture linked to the visit's root session. The backend
scores that capture when the answer is right.
