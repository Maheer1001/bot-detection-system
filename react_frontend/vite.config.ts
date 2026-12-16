import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'
import { nodePolyfills } from 'vite-plugin-node-polyfills'
import { serveCanvaskitWasm } from './vite_plugins/canvaskit_wasm.ts'
import { fixSeepineClickHint } from './vite_plugins/seepine_click_hint_fix.ts'

const ENV_DIR = '..'

export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, ENV_DIR, ''), ...process.env }
  const CAPTCHA_SERVER_URL = env.CAPTCHA_SERVER_URL || 'http://127.0.0.1:5000'
  return {
    envDir: ENV_DIR,
    plugins: [
      react(),
      serveCanvaskitWasm(),
      fixSeepineClickHint(),
      nodePolyfills({ include: ['crypto', 'stream'], globals: { Buffer: true, global: true, process: true } }),
    ],
    resolve: {
      alias: {
        'node:buffer': 'buffer',
      },
    },
    optimizeDeps: {
      exclude: ['@seepine/captcha'],
      include: ['canvaskit-wasm/full'],
    },
    server: {
      proxy: {
        '/api/captcha': { target: CAPTCHA_SERVER_URL, changeOrigin: false },
        '/captcha/submit': { target: CAPTCHA_SERVER_URL, changeOrigin: false },
        '/captcha/continue': { target: CAPTCHA_SERVER_URL, changeOrigin: false },
      },
    },
  }
})
