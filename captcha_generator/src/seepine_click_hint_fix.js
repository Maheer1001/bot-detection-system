import { registerHooks } from 'node:module'

const SEEPINE_CLICK_MODULE_SUFFIX = '/@seepine/captcha/dist/click/captcha.mjs'

export const SEEPINE_THUMB_BUG = 'drawThumb(backend, this.opts, dots)'

export const SEEPINE_THUMB_FIX =
  'drawThumb(backend, this.opts, verify.map((picked) => dots.find((dot) => Object.keys(picked).every((key) => dot[key] === picked[key]))))'

let patchedModuleUrl = null

/** The click module's source with the hint strip call replaced. */
export function patchClickSource(source, moduleUrl) {
  const occurrences = source.split(SEEPINE_THUMB_BUG).length - 1
  if (occurrences !== 1) {
    throw new Error(
      `seepine click hint fix: expected "${SEEPINE_THUMB_BUG}" once in ${moduleUrl}, found it ${occurrences} times. ` +
        'Check whether the installed @seepine/captcha still has the hint strip bug and update or remove this fix.',
    )
  }
  return source.replace(SEEPINE_THUMB_BUG, SEEPINE_THUMB_FIX)
}

/** Whether a module URL is the ES module build of seepine's click captcha. */
function isClickModule(url) {
  return url.replaceAll('\\', '/').split('?')[0].endsWith(SEEPINE_CLICK_MODULE_SUFFIX)
}

registerHooks({
  load(url, context, nextLoad) {
    const loaded = nextLoad(url, context)
    if (!isClickModule(url)) {
      return loaded
    }
    const patchedSource = patchClickSource(Buffer.from(loaded.source).toString('utf8'), url)
    patchedModuleUrl = url
    return { ...loaded, source: patchedSource }
  },
})

/** Confirms the click module went through the fix. */
export function assertClickHintFixApplied() {
  if (patchedModuleUrl === null) {
    throw new Error(
      'seepine click hint fix: @seepine/captcha was imported but its click module never passed through the load hook. ' +
        'The library layout may have changed; check the fix before generating click challenges.',
    )
  }
}
