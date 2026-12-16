import type { IssuedChallenge, VariantAnswers, Verdict } from './source/contract.ts'
import type { TierId, VariantId } from './tiers.ts'

/** Lifecycle events every challenge component reports to the stats hook. */
export type CaptchaEvents = {
  onOpen: (tierId: TierId) => void
  onPass: (tierId: TierId) => void
  onFail: (tierId: TierId) => void
  onRefresh: (tierId: TierId) => void
  onError: (tierId: TierId) => void
}

/** Why a component asks for a fresh challenge. */
export type ReplaceReason = 'refresh' | 'expired' | 'out-of-attempts'

/** Props every challenge component receives from its tier's box. */
export type ChallengeProps<V extends VariantId = VariantId> = {
  tierId: TierId
  events: CaptchaEvents
  challenge: IssuedChallenge<V>
  submit: (answer: VariantAnswers[V]) => Promise<Verdict>
  replace: (reason: ReplaceReason) => void
}
