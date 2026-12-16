import { useRef, useState } from 'react'
import type { CaptchaEvents } from './events.ts'
import { emptyStats, type StatsByTier, type TierStats } from './stats.ts'
import type { TierId } from './tiers.ts'

/** The captcha events, except that onPass says whether this pass was counted (false for a repeat). */
type StatsTracker = Omit<CaptchaEvents, 'onPass'> & { onPass: (tierId: TierId) => boolean }

export function useCaptchaStats() {
  const [stats, setStats] = useState<StatsByTier>(emptyStats)
  const passed = useRef(new Set<TierId>())

  function countOne(tierId: TierId, count: keyof TierStats) {
    setStats((current) => ({
      ...current,
      [tierId]: { ...current[tierId], [count]: current[tierId][count] + 1 },
    }))
  }

  const track: StatsTracker = {
    onOpen() {},
    onPass(tierId) {
      if (passed.current.has(tierId)) {
        return false
      }
      passed.current.add(tierId)
      countOne(tierId, 'successful')
      return true
    },
    onFail: (tierId) => countOne(tierId, 'failed'),
    onRefresh: (tierId) => countOne(tierId, 'refreshes'),
    onError: (tierId) => countOne(tierId, 'errors'),
  }

  /** Forget which tiers were passed, so freshly mounted challenges count again. */
  function clearPending() {
    passed.current.clear()
  }

  function resetStats() {
    setStats(emptyStats())
  }

  return { stats, track, clearPending, resetStats }
}

export type CaptchaTracker = ReturnType<typeof useCaptchaStats>['track']
