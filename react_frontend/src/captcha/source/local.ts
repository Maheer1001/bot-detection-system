import { answerChallenge, issueChallenge } from '../challenge_store.ts'
import { LOCAL_VARIANTS } from '../local/index.ts'
import type { LocalVariant } from '../local/variant.ts'
import { guardSessionId } from '../guard_session.ts'
import { resolveTier } from '../tier_lock.ts'
import { CAPTCHA_TIERS, isTier, pickVariant, type TierId, type VariantId } from '../tiers.ts'
import type { ChallengeSource, IssuedChallenge, Submission, VariantPreference, Verdict } from './contract.ts'

const ASSIGNED_TIER_KEY_PREFIX = 'captcha-assigned-tier:'

function tierById(tierId: TierId) {
  const tier = CAPTCHA_TIERS.find((candidate) => candidate.id === tierId)
  if (!tier) {
    throw new Error(`Unknown tier ${tierId}`)
  }
  return tier
}

/** One of the tiers, drawn at random. */
function drawRandomTier(): TierId {
  return CAPTCHA_TIERS[Math.floor(Math.random() * CAPTCHA_TIERS.length)].id
}

/** The tier stored under `key`, or null when there is none or storage is unavailable. */
function readStoredTier(key: string): TierId | null {
  try {
    const stored = sessionStorage.getItem(key)
    return isTier(stored) ? stored : null
  } catch {
    return null
  }
}

/** A random tier for the guard session id, kept in sessionStorage so a reload cannot re-roll it. */
function randomTierFor(guardSessionId: string): TierId {
  const key = ASSIGNED_TIER_KEY_PREFIX + guardSessionId
  const stored = readStoredTier(key)
  if (stored) {
    return stored
  }
  const drawn = drawRandomTier()
  try {
    sessionStorage.setItem(key, drawn)
  } catch {
  }
  return drawn
}

async function createVariant<V extends VariantId>(tier: TierId, variant: V): Promise<IssuedChallenge> {
  const generator = LOCAL_VARIANTS[variant] as LocalVariant<V>
  const { view, solution } = await generator.create()
  return { challengeId: issueChallenge(variant, solution), tier, variant, view } as IssuedChallenge
}

function checkSubmission<V extends VariantId>(submission: Submission<V>): Verdict {
  const checker = LOCAL_VARIANTS[submission.variant] as LocalVariant<V>
  return answerChallenge<unknown>(submission.challengeId, (solution) => checker.isCorrect(solution, submission.answer))
}

export const localSource: ChallengeSource = {
  mode: 'local',

  async assignTier() {
    return { tier: guardSessionId ? randomTierFor(guardSessionId) : resolveTier(), trusted: false }
  },

  createChallenge(tier: TierId, preference?: VariantPreference) {
    if (preference && 'keep' in preference) {
      return createVariant(tier, preference.keep)
    }
    return createVariant(tier, pickVariant(tierById(tier), preference?.avoid))
  },

  async submitAnswer(submission: Submission) {
    return checkSubmission(submission)
  },

  continueTrusted() {},
}
