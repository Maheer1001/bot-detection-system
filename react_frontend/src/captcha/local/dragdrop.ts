import type { Block } from '@seepine/captcha'
import { loadSeepine, toDataUrl, type Seepine } from '../seepine.ts'
import type { LocalVariant } from './variant.ts'

const PICTURE_SIZE = { width: 300, height: 220 }

const DROP_TOLERANCE_PX = 6

/** Seepine's block and its already-loaded validator, kept back for checking. */
type DragDropSolution = {
  block: Block
  validate: Seepine['library']['validateSlideCaptcha']
}

export const dragdropVariant: LocalVariant<'dragdrop', DragDropSolution> = {
  async create() {
    const seepine = await loadSeepine()
    const { masterImage, tileImage, block } = await seepine.library.generateSlideCaptcha({
      mode: 'drag',
      resources: { backgrounds: seepine.assets.backgrounds, graphImages: seepine.assets.tiles },
      options: { imageSize: PICTURE_SIZE },
    })
    const solution: DragDropSolution = { block, validate: seepine.library.validateSlideCaptcha }
    return {
      view: {
        image: toDataUrl(masterImage, 'image/jpeg'),
        thumb: toDataUrl(tileImage, 'image/png'),
        thumbX: block.dx,
        thumbY: block.dy,
        thumbWidth: block.width,
        thumbHeight: block.height,
        width: PICTURE_SIZE.width,
        height: PICTURE_SIZE.height,
      },
      solution,
    }
  },

  isCorrect(solution, answer) {
    const { block, validate } = solution
    return validate(block, answer.x, answer.y, { padding: DROP_TOLERANCE_PX })
  },
}
