# Captcha frontend

A small React + TypeScript (Vite) page that shows open-source captcha challenges
at three difficulty tiers (Easy, Medium, Hard) and counts how each one goes. It
is the captcha step BotBuster sends a suspicious visitor to, and a test bench
for comparing the tiers side by side.

Every challenge is rendered inside this page (no third-party iframe or hosted
service), so mouse and keyboard activity while solving it can be recorded. That
is the reason the page does not use hosted captchas such as hCaptcha, whose
challenge runs in a cross-origin iframe the page cannot observe.

## What is in this folder

| Path | Contents |
| --- | --- |
| `src/` | The page itself (see [Source layout](#source-layout)) |
| [`docs/backend_api.md`](docs/backend_api.md) | What the backend provides for server mode: endpoints, request and response shapes, and the 303 submission |
| [`licenses/`](licenses/README.md) | Everything about licences: the generated list of every package and asset in the built page with full licence texts, the asset licence files, and the generator |
| [`vite_plugins/`](vite_plugins/README.md) | The two project-specific Vite plugins (serving canvaskit's `.wasm` file, patching the @seepine/captcha click hint bug) |
| `vite.config.ts` | Build settings: registers the plugins, the `node:buffer` alias, the Node polyfills for captcha.gif and the dev proxy to the Flask backend |
| `package.json` | Dependencies, npm scripts and the `allowScripts` entry (see [Setup](#setup)) |
| `index.html`, `tsconfig*.json`, `eslint.config.js` | Standard Vite, TypeScript and ESLint configuration |

## Local and server mode

The page talks to one **challenge source**, chosen at build time by the
`VITE_CAPTCHA_MODE` setting, read like `CAPTCHA_SERVER_URL` from the root `.env`
(see [Configuration](../README.md#configuration)) or the shell:

| Mode | Set with | What happens |
| --- | --- | --- |
| Local (default) | nothing | Challenges are generated and checked in the browser (`src/captcha/local/`). Opened with a guard id (`?session_id=<token>`), the page acts as the visitor sees it: one random tier, kept for that guard session id so a reload cannot re-roll it, standing in for the trust score from the bot detection model. Opened without one, it is the test bench: `?tier=` picks a tier, and the stats and reset buttons are available. |
| Server | `VITE_CAPTCHA_MODE=server` | The team's Flask backend (`../backend/`, its `captcha/` package) picks the tier from the guard's id (`?session_id=<token>`), creates each challenge and keeps the answer. Answers are sent as an ordinary form post to `/captcha/submit`, and the backend's 303 redirect takes the visitor on. The backend also serves the built page. |

Both modes use the same challenge components; only the source changes. The
server side is described in [`docs/backend_api.md`](docs/backend_api.md), and
[`../backend/README.md`](../backend/README.md#captcha) explains how to run it.
In development, `npm run dev` forwards `/api/captcha/*` and `/captcha/submit`
to `CAPTCHA_SERVER_URL` (default `http://127.0.0.1:5000`, where `flask run`
listens):

```bash
VITE_CAPTCHA_MODE=server CAPTCHA_SERVER_URL=http://127.0.0.1:5000 npm run dev
```

## Tiers and variants

Each tier has two variants. One is picked at random whenever the tier's
challenge loads, and **New challenge** switches to the other variant. Every
variant's interface, images and answer checking come from open-source
libraries; the code in this folder only connects them.

| Tier | Variant | Interface | Images and answer check |
| --- | --- | --- | --- |
| Easy | Jigsaw slider | go-captcha-react `Slide` | @seepine/captcha slide (basic) |
| Easy | Solve the sum | input box around an svg-captcha-browser image | Three numbers from 1 to 9 joined by two random + or - signs (for example `7+3-4`), drawn by svg-captcha-browser in the Rock Salt font: oversized overlapping grey glyphs under fourteen noise curves; result kept in the challenge store |
| Medium | Drag the piece into place | go-captcha-react `SlideRegion` | @seepine/captcha slide (drag) |
| Medium | Click characters in order | go-captcha-react `Click` | @seepine/captcha click (text), with its hint strip bug patched by `vite_plugins/seepine_click_hint_fix.ts` |
| Hard | Rotate to match | go-captcha-react `Rotate` | @seepine/captcha rotate |
| Hard | Type the text | input box around a captcha.gif image | captcha.gif: five lower-case letters bent along random sine waves, struck through by a wavy line, punched with seventy white specks and reduced to their outlines (edge filter); answer kept in the challenge store |

## Open-source components

| Component | Licence | Role |
| --- | --- | --- |
| [go-captcha-react](https://github.com/wenlng/go-captcha-react) | MIT | Slide, drag-drop, rotate and click interfaces |
| [@seepine/captcha](https://github.com/seepine/captcha) | MIT | Generates and validates the picture challenges in the browser |
| [canvaskit-wasm](https://www.npmjs.com/package/canvaskit-wasm) | BSD-3-Clause | Skia graphics engine @seepine/captcha draws with |
| [go-captcha-resources](https://github.com/wenlng/go-captcha-resources) | MIT | Background photos, tiles and thumbnails (bundled in @seepine/captcha, byte-identical) |
| DejaVu Sans (bundled in @seepine/captcha) | Bitstream Vera licence | Font for the click characters |
| [svg-captcha-browser](https://github.com/Dreams-d/svg-captcha) (browser fork of [svg-captcha](https://github.com/produck/svg-captcha)) | MIT | Draws the Easy sum as SVG |
| [Rock Salt](https://github.com/google/fonts/tree/main/apache/rocksalt) font by Sideshow, vendored at `src/assets/fonts/` | Apache-2.0 | Scrawled marker font for the Easy sum |
| [captcha.gif](https://github.com/imranbarbhuiya/captcha.gif) (port of the [brokestream C captcha](http://brokestream.com/captcha.html)) | MIT | Hard text: wave-warped letters drawn as a GIF |
| [vite-plugin-node-polyfills](https://github.com/davidmyersdev/vite-plugin-node-polyfills), with crypto-browserify and stream-browserify | MIT | Browser versions of `crypto` and `stream` that captcha.gif imports |
| [buffer](https://github.com/feross/buffer) | MIT | Browser version of the Node `Buffer` that @seepine/captcha imports |

The full licence text of every package and asset in the built page, including
all transitive dependencies, is in
[`licenses/THIRD_PARTY_LICENSES.md`](licenses/THIRD_PARTY_LICENSES.md);
[`licenses/README.md`](licenses/README.md) explains how it is generated.

@seepine/captcha also bundles a GPL-licensed Chinese font; it is never
imported, so it is not part of the build. Hosted or embedded services and
[react-rotate-captcha](https://github.com/cgfeel/react-rotate-captcha) (its
prebuilt bundle fails under React 19) were ruled out.

## Requirements

- Node.js `^20.19.0` or `>=22.12.0` (needed by Vite 8)
- A recent npm 11 (tested with 11.19; check with `npm --version`), for the
  `allowScripts` entry below

No keys are needed. The only settings are `VITE_CAPTCHA_MODE` and
`CAPTCHA_SERVER_URL`, both optional (see [Local and server mode](#local-and-server-mode)).

## Setup

```bash
cd react_frontend
npm install
```

`package.json` denies one install script with
`"allowScripts": { "@seepine/captcha": false }`. @seepine/captcha 0.1.6 ships
a `postinstall` script that calls a tool it does not install, which makes a
plain `npm install` fail; the denial skips only that script, and every other
package's install scripts run as normal. Older npm ignores the field and the
install fails on that script. Remove the entry once a fixed @seepine/captcha
release is out.

The picture challenges load about 3 MB of images and an 8 MB WebAssembly file
(`canvaskit.wasm`) the first time one is shown.

## Running

```bash
npm run dev       # dev server, usually http://localhost:5173
npm run lint      # ESLint
npm run build     # type-check and build into dist/
npm run preview   # serve the built dist/ locally
npm run licenses  # regenerate licenses/THIRD_PARTY_LICENSES.md after dependency changes
```

## Using the page

| URL | Shows |
| --- | --- |
| `/` | All three tiers (the test view) |
| `/?tier=easy` / `medium` / `hard` | Just that tier, centred |

Clicking a tier's title in the three-panel view opens that tier.

**Tier lock.** Opening a tier locks the browser tab to it until it is solved.
While it is locked, changing the URL to another tier, removing `?tier=` or
mistyping it all lead back to the locked tier. Solving it clears the lock, and
**Continue** returns to the three-panel view; in production that step would send
the visitor back to the site they came from. Unknown tiers with no lock fall
back to `/`.

The lock is stored per tab (`sessionStorage`), so a new tab, a private window or
clearing site data gets round it. It is a convenience, not security. See
[Limitations](#limitations).

**Stats.** The stats table counts, per tier:

| Column | Counted when |
| --- | --- |
| Successful | the challenge is solved (once per challenge until **Reset captchas**) |
| Failed | an answer is wrong or too fast |
| Refreshes | **New challenge** is clicked |
| Errors | a challenge cannot be created or drawn |

Stats live in memory only and reset on reload.

## Source layout

```
src/
  main.tsx                 entry point
  captcha_page.tsx         page: gets the tier from the source and switches views
  vite-env.d.ts            types for the VITE_CAPTCHA_MODE setting
  assets/fonts/            vendored Rock Salt font (licence in licenses/assets/)
  captcha/
    source/
      contract.ts          shapes shared by both modes: views, answers, verdicts
      local.ts             local mode: generate and check in the browser
      server.ts            server mode: fetch challenges, post the answer form
      index.ts             picks the source from VITE_CAPTCHA_MODE
    local/                 one in-browser generator and checker per variant
    guard_session.ts       reads the website guard's ?session_id= from the page URL
    challenge_store.ts     local mode: answers, expiry, attempt limit
    seepine.ts             loads @seepine/captcha and its bundled images
    svg_captcha.ts         loads svg-captcha-browser with the shared font
    tiers.ts               tiers, their variants and random variant choice
    events.ts              component props and the events every challenge reports
    use_challenge_answer.ts   the answer flow every challenge shares: open, send, verdict, messages
    tier_lock.ts           local mode: ?tier= URL handling and the per-tab lock
    stats.ts, use_captcha_stats.ts   local mode: per-tier counts
  components/
    captcha_box.tsx        one tier's box: loads a challenge from the source, New challenge button
    challenges/            one component per variant; each only draws the view and returns the answer
    challenge_message.tsx  the status line under a challenge
    passed_page.tsx, stats_page.tsx, stats_table.tsx   local test-bench screens
  styles/
    global.css, buttons.css, captchas.css, stats.css   page-wide styles
    challenges_easy.css, challenges_medium.css, challenges_hard.css   per-tier styles
```

## Limitations

- **Local mode keeps answers in the browser.** In local mode the challenges
  are generated in the page and their answers are kept in
  `src/captcha/challenge_store.ts`, so a script on the page could read them.
  Server mode keeps them in the Flask backend, so the page never sees them.
- **The click hint strip needs a library patch.** @seepine/captcha 0.1.6 draws
  every character into the "click in order" strip in placement order while the
  answer is a random selection in a random order, so the strip does not match
  the answer. `vite_plugins/seepine_click_hint_fix.ts` rewrites that one call
  as the library is served or bundled, and stops the dev server and the build
  with an error if an upgrade changes that code. The library picks characters
  with repeats, so every character on the picture is part of the answer and
  pictures with a repeated character are generated again.
- **The Hard text uses lower-case letters only.** captcha.gif draws from 25
  built-in lower-case letter shapes (a to y), so capitals are not possible
  without drawing new letter shapes. The answer is case-insensitive. Its edge
  filter can only be on or off; it is on, and the white specks are cut from the
  library's default of 100 to 70 so slightly more of each stroke survives.
- **The sum uses the earlier Hard text look.** "Solve the sum" draws its
  expression with the settings the Hard text used before captcha.gif (Rock
  Salt, overlapping glyphs, fourteen noise curves), so the + and - signs can be
  hard to tell from the noise lines. In a blind test with those settings on
  six capitals, a frontier vision model read 3 of 20 words and 76% of single
  characters.
- **Library close icons.** The jigsaw shows go-captcha-react's close icon, which
  only snaps the piece back; it cannot be hidden through the component's options.
- **Mouse data is collected by the scanner, not this code.** Flask inlines
  `sauron/scanner.js` into the served page; it records how the visitor moves
  and sends it to the scanner websocket. This page only shows the challenge
  and submits the answer.
- **The local tier lock is not security.** In local mode the `?tier=` lock can
  be bypassed as described above. In server mode the server assigns the tier
  from the guard session id and the page ignores `?tier=`.
