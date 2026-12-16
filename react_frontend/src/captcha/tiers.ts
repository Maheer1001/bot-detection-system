export const CAPTCHA_TIERS = [
  { id: 'easy', title: 'Easy', variants: ['jigsaw', 'maths'] },
  { id: 'medium', title: 'Medium', variants: ['dragdrop', 'click'] },
  { id: 'hard', title: 'Hard', variants: ['rotate', 'text'] },
] as const

export type CaptchaTier = (typeof CAPTCHA_TIERS)[number]

export type TierId = CaptchaTier['id']

export type VariantId = CaptchaTier['variants'][number]

export const VARIANT_TITLES: Record<VariantId, string> = {
  jigsaw: 'Jigsaw slider',
  maths: 'Solve the sum',
  rotate: 'Rotate to match',
  click: 'Click characters in order',
  dragdrop: 'Drag the piece into place',
  text: 'Type the text',
}

/** True when `value` names one of the tiers. */
export function isTier(value: string | null): value is TierId {
  return CAPTCHA_TIERS.some((tier) => tier.id === value)
}

/** The display title of a tier. */
export function tierTitle(tierId: TierId): string {
  return CAPTCHA_TIERS.find((tier) => tier.id === tierId)?.title ?? tierId
}

/** One of the tier's variants at random, preferring one different from `previous`. */
export function pickVariant(tier: CaptchaTier, previous?: VariantId): VariantId {
  const choices = tier.variants.filter((variant) => variant !== previous)
  const pool = choices.length > 0 ? choices : tier.variants
  return pool[Math.floor(Math.random() * pool.length)]
}
