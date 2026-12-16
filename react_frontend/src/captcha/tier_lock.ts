import { isTier, type TierId } from './tiers.ts'

const TIER_LOCK_KEY = 'captcha-tier-lock'

function readLock(): TierId | null {
  try {
    const stored = sessionStorage.getItem(TIER_LOCK_KEY)
    return isTier(stored) ? stored : null
  } catch {
    return null
  }
}

function writeLock(tier: TierId | null) {
  try {
    if (tier) {
      sessionStorage.setItem(TIER_LOCK_KEY, tier)
    } else {
      sessionStorage.removeItem(TIER_LOCK_KEY)
    }
  } catch {
  }
}

function setUrlTier(tier: TierId | null) {
  const url = new URL(window.location.href)
  if (tier) {
    url.searchParams.set('tier', tier)
  } else {
    url.searchParams.delete('tier')
  }
  window.history.replaceState(null, '', url.pathname + url.search + url.hash)
}

/** The tier this page load shows (null for every tier), correcting the URL to match the lock. */
export function resolveTier(): TierId | null {
  const requested = new URL(window.location.href).searchParams.get('tier')
  const locked = readLock()

  if (locked) {
    if (requested !== locked) {
      setUrlTier(locked)
    }
    return locked
  }

  if (isTier(requested)) {
    writeLock(requested)
    return requested
  }

  if (requested !== null) {
    setUrlTier(null)
  }
  return null
}

/** Called when the locked tier is solved, so a reload no longer forces it. */
export function unlockTier() {
  writeLock(null)
  setUrlTier(null)
}

export function tierHref(tierId: TierId): string {
  return `?tier=${tierId}`
}
