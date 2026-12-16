# Captcha generator (picture-making helper)

This folder makes the captcha pictures for the Flask backend. It is a small
Node command, not a server: it opens no port and does not run on its own. The
backend (`../backend/captcha/`) runs it once for every new challenge, reads
what it prints, sends the picture to the page and keeps the answer to itself.
Checking answers, cookies and redirects all happen in Python in the backend;
see the captcha section of [`../backend/README.md`](../backend/README.md#captcha).

Why Node at all? The libraries that draw the pictures (listed below) are
JavaScript libraries, and they are the same ones the page uses in local mode,
so both modes draw identical challenges.

## What it does

```bash
node src/generate.js <variant>
```

`<variant>` is one of `jigsaw`, `maths`, `rotate`, `click`, `dragdrop` or
`text`. The command prints one line of JSON and exits:

```json
{ "view": { "image": "data:image/jpeg;base64,...", "...": "..." }, "solution": { "x": 118, "y": 62 } }
```

- `view` is what the page draws; its fields per variant are listed in
  [`../react_frontend/docs/backend_api.md`](../react_frontend/docs/backend_api.md).
- `solution` is plain JSON (numbers, strings and lists) that the backend keeps
  and checks answers against. It never reaches the browser.

| Variant | Tier | `solution` |
| --- | --- | --- |
| `jigsaw` | Easy | `{ "x", "y" }`: top-left corner of the hole, in picture pixels |
| `maths` | Easy | `{ "text" }`: the result of the sum, such as `"7"` |
| `dragdrop` | Medium | `{ "x", "y" }`: top-left corner of the hole, in picture pixels |
| `click` | Medium | `{ "dots": [{ "x", "y", "width", "height" }, ...] }`: each character's box, in the order to click |
| `rotate` | Hard | `{ "angle" }`: how far the picture was turned, in degrees |
| `text` | Hard | `{ "text" }`: the five letters in the picture |

If something goes wrong (an unknown variant, a broken install), it prints a
short message on stderr and exits with status 1, and the backend answers the
page with `503`.

One call takes about 0.1 to 0.25 seconds on a laptop, most of it Node
starting up, so the backend simply starts a fresh `node` process per
challenge.

## Setup

Requires Node 24 or newer. The backend's setup installs Node inside the
backend's Python virtual environment with `nodeenv -p`; with that environment
active:

```bash
cd captcha_generator
npm install
npm test          # node --test: generators, the command and the click hint fix
```

`package.json` denies one install script with
`"allowScripts": { "@seepine/captcha": false }`, as `react_frontend/` does:
@seepine/captcha 0.1.6 ships a `postinstall` that runs `simple-git-hooks`, a
tool it does not install, which makes a plain `npm install` fail. Only that
script is skipped. It needs npm 11 or newer, which `nodeenv` installs with
Node.

## Code layout

| Path | What it is |
| --- | --- |
| `src/generate.js` | The command: one variant in, one JSON line out |
| `src/variants.js` | The six generators by variant name |
| `src/variants/` | One generator per variant, with the same options as the page's local mode (`../react_frontend/src/captcha/local/`) |
| `src/seepine.js` | Loads @seepine/captcha and its MIT/Bitstream-licensed assets (never its GPL WenQuanYi font) |
| `src/seepine_click_hint_fix.js` | Load hook that fixes the click hint strip bug |
| `test/` | `node --test` tests |

### Click hint fix

@seepine/captcha 0.1.6 draws every character into the click captcha's "click
in this order" strip, in placement order, instead of the answer in answer
order. `react_frontend/vite_plugins/seepine_click_hint_fix.ts` patches the
browser build; `src/seepine_click_hint_fix.js` applies the same text
replacement in Node through a synchronous module load hook
(`module.registerHooks`) on `@seepine/captcha/dist/click/captcha.mjs`, without
editing `node_modules`. The hook throws if the buggy call is not found exactly
once, and the generator refuses to draw if the click module was loaded without
the hook, so a library upgrade fails loudly. The dependency is pinned to
`0.1.6` for that reason.

## Dependencies

| Package | Licence | Used for |
| --- | --- | --- |
| @seepine/captcha 0.1.6 | MIT | Jigsaw, drag-drop, rotate and click pictures |
| canvaskit-wasm (via @seepine/captcha, with @webgpu/types, BSD-3-Clause) | BSD-3-Clause | Drawing for @seepine/captcha |
| svg-captcha | MIT | Maths picture (with opentype.js, MIT, and tiny-inflate, MIT) |
| captcha.gif | MIT | Text picture |

The maths picture reads the Rock Salt font (Apache License 2.0) from
`../react_frontend/src/assets/fonts/RockSalt-Regular.ttf`. The backgrounds,
thumbnails and tiles bundled in @seepine/captcha are byte-identical to
go-captcha-resources (MIT); the click font DejaVu Sans is under the Bitstream
Vera licence.
