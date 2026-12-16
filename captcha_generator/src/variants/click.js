import { loadSeepine, pickOne, toDataUrl } from '../seepine.js'

const PICTURE_SIZE = { width: 300, height: 220 }

const HINT_SIZE = { width: 180, height: 50 }

const CHARACTER_POOL = [...'ABCDEFGHJKMNPRSTUVWXY']

const CLICK_OPTIONS = {
  imageSize: PICTURE_SIZE,
  thumbImageSize: HINT_SIZE,
  rangeLen: { min: 4, max: 5 },
  disabledRangeVerifyLen: true,
}

const MAX_GENERATIONS = 20

/** Whether no character appears twice among the dots. */
function hasDistinctCharacters(dots) {
  return new Set(dots.map((dot) => dot.value)).size === dots.length
}

/** One click captcha picture over a random background and hint-strip background. */
function generateOnce({ library, assets, fontFamily }) {
  return library.generateClickCaptcha({
    mode: 'text',
    resources: {
      backgrounds: [pickOne(assets.backgrounds)],
      thumbBackgrounds: [pickOne(assets.thumbs)],
      chars: CHARACTER_POOL,
      fonts: [fontFamily],
    },
    options: CLICK_OPTIONS,
  })
}

/** A click captcha picture with no repeated character, retried up to `MAX_GENERATIONS` times. */
async function generateDistinct(seepine) {
  let generated = await generateOnce(seepine)
  for (let generations = 1; generations < MAX_GENERATIONS && !hasDistinctCharacters(generated.dots); generations += 1) {
    generated = await generateOnce(seepine)
  }
  return generated
}

/** The dots to click, in order: each character's top-left corner and size in picture pixels. */
function toClickSolution(dots) {
  return { dots: dots.map(({ x, y, width, height }) => ({ x, y, width, height })) }
}

export const clickVariant = {
  async create() {
    const seepine = await loadSeepine()
    const generated = await generateDistinct(seepine)
    const view = {
      image: toDataUrl(generated.masterImage, 'image/jpeg'),
      thumb: toDataUrl(generated.thumbImage, 'image/png'),
      width: PICTURE_SIZE.width,
      height: PICTURE_SIZE.height,
      thumbWidth: HINT_SIZE.width,
      thumbHeight: HINT_SIZE.height,
    }
    return { view, solution: toClickSolution(generated.dots) }
  },
}
