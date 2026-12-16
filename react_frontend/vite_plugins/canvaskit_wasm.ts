import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import type { Plugin } from 'vite'

const CANVASKIT_WASM_URL = '/canvaskit.wasm'
const canvaskitWasmPath = createRequire(import.meta.url).resolve('canvaskit-wasm/bin/full/canvaskit.wasm')

/** Serves `canvaskit.wasm` from the site root, where canvaskit-wasm loads it once pre-bundled. */
export function serveCanvaskitWasm(): Plugin {
  return {
    name: 'serve-canvaskit-wasm',
    configureServer(server) {
      server.middlewares.use(CANVASKIT_WASM_URL, (_request, response) => {
        response.setHeader('Content-Type', 'application/wasm')
        response.end(readFileSync(canvaskitWasmPath))
      })
    },
    generateBundle() {
      this.emitFile({ type: 'asset', fileName: 'canvaskit.wasm', source: readFileSync(canvaskitWasmPath) })
    },
  }
}
