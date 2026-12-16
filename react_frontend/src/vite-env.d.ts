/// <reference types="vite/client" />

/** Build-time settings read from `.env` files or the environment. */
interface ImportMetaEnv {
  readonly VITE_CAPTCHA_MODE?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
