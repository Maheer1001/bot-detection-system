
export const GUARD_SESSION_ID_QUERY_PARAMETER = 'session_id'

const GUARD_SESSION_ID_PATTERN = /^[A-Za-z0-9_-]{16,128}$/

/** The guard session id in `url`, or null when it is missing or not shaped like one. */
export function guardSessionIdFrom(url: string): string | null {
  const value = new URL(url).searchParams.get(GUARD_SESSION_ID_QUERY_PARAMETER)
  return value && GUARD_SESSION_ID_PATTERN.test(value) ? value : null
}

export const guardSessionId: string | null = guardSessionIdFrom(window.location.href)
