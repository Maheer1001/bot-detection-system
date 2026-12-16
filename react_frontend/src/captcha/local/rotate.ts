import type { RotateBlock } from '@seepine/captcha'
import type { RotateView } from '../source/contract.ts'
import { loadSeepine, pickOne, toDataUrl, type Seepine } from '../seepine.ts'
import type { LocalVariant } from './variant.ts'

const PICTURE_SIZE = 220

const THUMB_SIZES = [140, 150, 160, 170] as const

const ANGLE_TOLERANCE = 8

/** What is kept back for checking: seepine's block and its already-loaded validator. */
type RotateSolution = {
  block: RotateBlock
  library: Seepine['library']
}

/** Whether a rotation lines the centre up with the picture, judged by seepine's validator. */
function isAligned({ library, block }: RotateSolution, userAngle: number): boolean {
  return library.validateRotateCaptcha(block, userAngle - ANGLE_TOLERANCE, ANGLE_TOLERANCE * 2)
}

export const rotateVariant: LocalVariant<'rotate', RotateSolution> = {
  async create() {
    const { library, assets } = await loadSeepine()
    const thumbSize = pickOne(THUMB_SIZES)
    const generated = await library.generateRotateCaptcha({
      resources: { images: [pickOne(assets.backgrounds)] },
      options: { imageSquareSize: PICTURE_SIZE, rangeThumbImageSquareSize: [thumbSize] },
    })
    const view: RotateView = {
      image: toDataUrl(generated.masterImage, 'image/png'),
      thumb: toDataUrl(generated.thumbImage, 'image/png'),
      thumbSize,
      size: PICTURE_SIZE,
    }
    const solution: RotateSolution = { block: generated.block, library }
    return { view, solution }
  },

  isCorrect(solution, answer) {
    return isAligned(solution, answer.angle)
  },
}
