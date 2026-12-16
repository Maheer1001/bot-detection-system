import type { ClickDot } from '@seepine/captcha'
import type { ClickView } from '../source/contract.ts'
import { loadSeepine, pickOne, toDataUrl, type Seepine } from '../seepine.ts'
import type { LocalVariant } from './variant.ts'

const PICTURE_SIZE = { width: 300, height: 220 } as const

const HINT_SIZE = { width: 180, height: 50 } as const

const CHARACTER_POOL = [...'ABCDEFGHJKMNPRSTUVWXY']

const CLICK_TOLERANCE = 16

const CLICK_OPTIONS = {
  imageSize: PICTURE_SIZE,
  thumbImageSize: HINT_SIZE,
  rangeLen: { min: 4, max: 5 },
  disabledRangeVerifyLen: true,
}

const MAX_GENERATIONS = 20

/** What is kept back for checking: the dots to click, in order, and the already-loaded validator. */
type ClickSolution = {
  dots: ClickDot[]
  library: Seepine['library']
}

type GeneratedClick = Awaited<ReturnType<Seepine['library']['generateClickCaptcha']>>

/** Whether no character appears twice among `dots`. */
function hasDistinctCharacters(dots: ClickDot[]): boolean {
  return new Set(dots.map((dot) => dot.value)).size === dots.length
}

/** One click captcha picture over a random background and hint-strip background. */
function generateOnce({ library, assets, fontFamily }: Seepine): Promise<GeneratedClick> {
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
async function generateDistinct(seepine: Seepine): Promise<GeneratedClick> {
  let generated = await generateOnce(seepine)
  for (let generations = 1; generations < MAX_GENERATIONS && !hasDistinctCharacters(generated.dots); generations += 1) {
    generated = await generateOnce(seepine)
  }
  return generated
}

export const clickVariant: LocalVariant<'click', ClickSolution> = {
  async create() {
    const seepine = await loadSeepine()
    const generated = await generateDistinct(seepine)
    const view: ClickView = {
      image: toDataUrl(generated.masterImage, 'image/jpeg'),
      thumb: toDataUrl(generated.thumbImage, 'image/png'),
      width: PICTURE_SIZE.width,
      height: PICTURE_SIZE.height,
      thumbWidth: HINT_SIZE.width,
      thumbHeight: HINT_SIZE.height,
    }
    const solution: ClickSolution = { dots: generated.dots, library: seepine.library }
    return { view, solution }
  },

  isCorrect(solution, answer) {
    const { dots, library } = solution
    const clicks = answer.clicks.map(({ x, y }) => ({ x, y }))
    return library.validateClickCaptcha(dots, clicks, { padding: CLICK_TOLERANCE })
  },
}
