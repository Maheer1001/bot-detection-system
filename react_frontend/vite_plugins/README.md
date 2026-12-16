# Vite plugins

Project-specific Vite plugins, registered in `../vite.config.ts`. They run
only while the dev server serves the page or `npm run build` bundles it.

| File | Purpose |
| --- | --- |
| [`canvaskit_wasm.ts`](canvaskit_wasm.ts) | Serves canvaskit-wasm's `canvaskit.wasm` at `/canvaskit.wasm` in development and copies it into `dist/`. @seepine/captcha draws its images with canvaskit-wasm, which loads the file from the site root. |
| [`seepine_click_hint_fix.ts`](seepine_click_hint_fix.ts) | Patches a bug in @seepine/captcha 0.1.6 where the "click in this order" hint strip shows every character instead of the answer. It rewrites one call in the library's `dist/click/captcha.mjs` as it is served or bundled, and stops the dev server and build with an error if a library upgrade changes that code. Remove it once @seepine/captcha ships a fix. |

The remaining build settings (the `node:buffer` alias and the Node polyfills
for captcha.gif) are in `../vite.config.ts` itself.
