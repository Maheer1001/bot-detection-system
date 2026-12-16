import { guardSessionId } from '../guard_session.ts'
import { isTier, type TierId } from '../tiers.ts'
import type { ChallengeSource, IssuedChallenge, Submission, TierAssignment, VariantPreference, Verdict } from './contract.ts'

const API_BASE = '/api/captcha'
const SUBMIT_URL = '/captcha/submit'
const CONTINUE_URL = '/captcha/continue'

async function requestJson<T>(path: string, init: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    ...init,
  })
  if (!response.ok) {
    throw new Error(`Captcha server ${path} returned ${response.status}`)
  }
  return (await response.json()) as T
}

/** Post an HTML form so the browser follows the server's 303 redirect itself. */
function postForm(action: string, fields: Record<string, string>) {
  const form = document.createElement('form')
  form.method = 'post'
  form.action = action
  form.hidden = true
  for (const [name, value] of Object.entries(fields)) {
    const input = document.createElement('input')
    input.type = 'hidden'
    input.name = name
    input.value = value
    form.append(input)
  }
  document.body.append(form)
  form.submit()
}

export const serverSource: ChallengeSource = {
  mode: 'server',

  async assignTier(): Promise<TierAssignment> {
    const query = new URLSearchParams({ session_id: guardSessionId ?? '' })
    const { tier, trusted } = await requestJson<{ tier: string; trusted?: boolean }>(`/assignment?${query}`, {
      method: 'GET',
    })
    if (!isTier(tier)) {
      throw new Error(`Captcha server assigned an unknown tier: ${tier}`)
    }
    return { tier, trusted: trusted === true }
  },

  createChallenge(tier: TierId, preference?: VariantPreference): Promise<IssuedChallenge> {
    const keep = preference && 'keep' in preference ? preference.keep : null
    const avoid = preference && 'avoid' in preference ? preference.avoid : null
    return requestJson<IssuedChallenge>('/challenges', {
      method: 'POST',
      body: JSON.stringify({ session_id: guardSessionId, tier, keep_variant: keep, avoid_variant: avoid }),
    })
  },

  submitAnswer(submission: Submission): Promise<Verdict> {
    postForm(SUBMIT_URL, {
      session_id: guardSessionId ?? '',
      challenge_id: submission.challengeId,
      variant: submission.variant,
      answer: JSON.stringify(submission.answer),
    })
    return new Promise<Verdict>(() => {})
  },

  continueTrusted() {
    postForm(CONTINUE_URL, { session_id: guardSessionId ?? '' })
  },
}
