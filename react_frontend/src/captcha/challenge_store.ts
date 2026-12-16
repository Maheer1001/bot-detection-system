import type { Verdict } from './source/contract.ts'
import type { VariantId } from './tiers.ts'

export const CHALLENGE_TTL_MS = 120_000
export const MAX_ATTEMPTS = 3

/** A challenge waiting for answers, with the solution its variant's checker needs. */
type OpenChallenge = {
  variant: VariantId
  solution: unknown
  createdAt: number
  attemptsLeft: number
}

const openChallenges = new Map<string, OpenChallenge>()

function dropExpired(now: number) {
  for (const [id, challenge] of openChallenges) {
    if (now - challenge.createdAt > CHALLENGE_TTL_MS) {
      openChallenges.delete(id)
    }
  }
}

/** Store a solution and return the new challenge's id. */
export function issueChallenge(variant: VariantId, solution: unknown): string {
  const now = Date.now()
  dropExpired(now)
  const id = crypto.randomUUID()
  openChallenges.set(id, { variant, solution, createdAt: now, attemptsLeft: MAX_ATTEMPTS })
  return id
}

/** Whether a challenge can still be answered: within its lifetime and with attempts left. */
function isAnswerable(challenge: OpenChallenge, now: number): boolean {
  return now - challenge.createdAt <= CHALLENGE_TTL_MS && challenge.attemptsLeft > 0
}

/** Use one attempt on a challenge; `isCorrect` decides whether the answer is right. */
export function answerChallenge<Solution>(challengeId: string, isCorrect: (solution: Solution) => boolean): Verdict {
  const challenge = openChallenges.get(challengeId)
  if (!challenge || !isAnswerable(challenge, Date.now())) {
    openChallenges.delete(challengeId)
    return { passed: false, attemptsLeft: 0, expired: true }
  }
  challenge.attemptsLeft -= 1
  const passed = isCorrect(challenge.solution as Solution)
  if (passed || challenge.attemptsLeft === 0) {
    openChallenges.delete(challengeId)
  }
  return { passed, attemptsLeft: passed ? 0 : challenge.attemptsLeft, expired: false }
}
