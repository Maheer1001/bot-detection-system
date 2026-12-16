import { loadSeepine, pickOne, toDataUrl } from '../seepine.js'

const PICTURE_SIZE = 220

const THUMB_SIZES = [140, 150, 160, 170]

export const rotateVariant = {
  async create() {
    const { library, assets } = await loadSeepine()
    const thumbSize = pickOne(THUMB_SIZES)
    const generated = await library.generateRotateCaptcha({
      resources: { images: [pickOne(assets.backgrounds)] },
      options: { imageSquareSize: PICTURE_SIZE, rangeThumbImageSquareSize: [thumbSize] },
    })
    const view = {
      image: toDataUrl(generated.masterImage, 'image/png'),
      thumb: toDataUrl(generated.thumbImage, 'image/png'),
      thumbSize,
      size: PICTURE_SIZE,
    }
    return { view, solution: { angle: generated.block.angle } }
  },
}
