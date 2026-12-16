import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, join } from 'node:path'
import { normalizePath, type Plugin } from 'vite'

const SEEPINE_CLICK_MODULE_SUFFIX = '/@seepine/captcha/dist/click/captcha.mjs'
const seepineClickModulePath = join(
  dirname(createRequire(import.meta.url).resolve('@seepine/captcha/package.json')),
  'dist/click/captcha.mjs',
)
const SEEPINE_THUMB_BUG = 'drawThumb(backend, this.opts, dots)'
const SEEPINE_THUMB_FIX =
  'drawThumb(backend, this.opts, verify.map((picked) => dots.find((dot) => Object.keys(picked).every((key) => dot[key] === picked[key]))))'

/** Fixes `@seepine/captcha` 0.1.6 putting every character in the click hint strip. */
export function fixSeepineClickHint(): Plugin {
  function patch(source: string): string {
    const occurrences = source.split(SEEPINE_THUMB_BUG).length - 1
    if (occurrences !== 1) {
      throw new Error(
        `fix-seepine-click-hint: expected "${SEEPINE_THUMB_BUG}" once in ${seepineClickModulePath}, found it ${occurrences} times. ` +
          'Check whether the installed @seepine/captcha still has the hint strip bug and update or remove this patch.',
      )
    }
    return source.replace(SEEPINE_THUMB_BUG, SEEPINE_THUMB_FIX)
  }
  return {
    name: 'fix-seepine-click-hint',
    enforce: 'pre',
    configResolved() {
      patch(readFileSync(seepineClickModulePath, 'utf8'))
    },
    transform(source, id) {
      if (!normalizePath(id.split('?')[0]).endsWith(SEEPINE_CLICK_MODULE_SUFFIX)) {
        return null
      }
      return { code: patch(source), map: null }
    },
  }
}
