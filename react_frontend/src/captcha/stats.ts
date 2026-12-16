import type { TierId } from './tiers.ts'

export type TierStats = {
  failed: number
  successful: number
  refreshes: number
  errors: number
}

export type StatsByTier = Record<TierId, TierStats>

const emptyTierStats = (): TierStats => ({
  failed: 0,
  successful: 0,
  refreshes: 0,
  errors: 0,
})

export const emptyStats = (): StatsByTier => ({
  easy: emptyTierStats(),
  medium: emptyTierStats(),
  hard: emptyTierStats(),
})
