import type { Block } from '@seepine/captcha'
import { loadSeepine, pickOne, toDataUrl, type Seepine } from '../seepine.ts'
import type { SlideView } from '../source/contract.ts'
import type { LocalVariant } from './variant.ts'

const IMAGE_SIZE = { width: 300, height: 220 }

const FIT_TOLERANCE_PX = 5

/** The target block and the already-loaded validator, so checking needs no further loading. */
type JigsawSolution = {
  block: Block
  validate: Seepine['library']['validateSlideCaptcha']
}

/** The Slide widget's picture data for a generated puzzle. */
function toSlideView(block: Block, masterImage: Uint8Array, tileImage: Uint8Array): SlideView {
  return {
    image: toDataUrl(masterImage, 'image/jpeg'),
    thumb: toDataUrl(tileImage, 'image/png'),
    thumbX: block.dx,
    thumbY: block.dy,
    thumbWidth: block.width,
    thumbHeight: block.height,
    ...IMAGE_SIZE,
  }
}

export const jigsawVariant: LocalVariant<'jigsaw', JigsawSolution> = {
  async create() {
    const { library, assets } = await loadSeepine()
    const { masterImage, tileImage, block } = await library.generateSlideCaptcha({
      mode: 'basic',
      resources: { backgrounds: [pickOne(assets.backgrounds)], graphImages: [pickOne(assets.tiles)] },
      options: { imageSize: IMAGE_SIZE },
    })
    const solution: JigsawSolution = { block, validate: library.validateSlideCaptcha }
    return { view: toSlideView(block, masterImage, tileImage), solution }
  },

  isCorrect(solution, answer) {
    const { block, validate } = solution
    return validate(block, answer.x, answer.y, { padding: FIT_TOLERANCE_PX })
  },
}
