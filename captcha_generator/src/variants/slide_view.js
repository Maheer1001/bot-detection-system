import { toDataUrl } from '../seepine.js'

/** The Slide widgets' picture data for a jigsaw or drag-drop puzzle, matching `SlideView`. */
export function toSlideView(block, masterImage, tileImage, pictureSize) {
  return {
    image: toDataUrl(masterImage, 'image/jpeg'),
    thumb: toDataUrl(tileImage, 'image/png'),
    thumbX: block.dx,
    thumbY: block.dy,
    thumbWidth: block.width,
    thumbHeight: block.height,
    width: pictureSize.width,
    height: pictureSize.height,
  }
}

/** The hole's top-left corner in picture pixels for a jigsaw or drag-drop puzzle. */
export function toSlideSolution(block) {
  return { x: block.x, y: block.y }
}
