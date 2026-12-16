import { clickVariant } from './variants/click.js'
import { dragdropVariant } from './variants/dragdrop.js'
import { jigsawVariant } from './variants/jigsaw.js'
import { mathsVariant } from './variants/maths.js'
import { rotateVariant } from './variants/rotate.js'
import { textVariant } from './variants/text.js'

export const VARIANTS = {
  jigsaw: jigsawVariant,
  maths: mathsVariant,
  rotate: rotateVariant,
  click: clickVariant,
  dragdrop: dragdropVariant,
  text: textVariant,
}

/** Whether a value names one of the variants. */
export function isVariant(value) {
  return typeof value === 'string' && Object.hasOwn(VARIANTS, value)
}
