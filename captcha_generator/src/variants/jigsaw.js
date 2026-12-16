import { loadSeepine, pickOne } from '../seepine.js'
import { toSlideSolution, toSlideView } from './slide_view.js'

const PICTURE_SIZE = { width: 300, height: 220 }

export const jigsawVariant = {
  async create() {
    const { library, assets } = await loadSeepine()
    const { masterImage, tileImage, block } = await library.generateSlideCaptcha({
      mode: 'basic',
      resources: { backgrounds: [pickOne(assets.backgrounds)], graphImages: [pickOne(assets.tiles)] },
      options: { imageSize: PICTURE_SIZE },
    })
    return { view: toSlideView(block, masterImage, tileImage, PICTURE_SIZE), solution: toSlideSolution(block) }
  },
}
