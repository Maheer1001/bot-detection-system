import type { VariantId } from '../tiers.ts'
import { clickVariant } from './click.ts'
import { dragdropVariant } from './dragdrop.ts'
import { jigsawVariant } from './jigsaw.ts'
import { mathsVariant } from './maths.ts'
import { rotateVariant } from './rotate.ts'
import { textVariant } from './text.ts'
import type { LocalVariant } from './variant.ts'

export const LOCAL_VARIANTS: { [V in VariantId]: LocalVariant<V> } = {
  jigsaw: jigsawVariant,
  maths: mathsVariant,
  rotate: rotateVariant,
  click: clickVariant,
  dragdrop: dragdropVariant,
  text: textVariant,
}
