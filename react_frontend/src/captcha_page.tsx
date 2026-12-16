import './styles/buttons.css'
import './styles/captchas.css'
import { useEffect, useEffectEvent, useState } from 'react'
import CaptchaBox from './components/captcha_box.tsx'
import PassedPage from './components/passed_page.tsx'
import StatsPage from './components/stats_page.tsx'
import type { CaptchaEvents } from './captcha/events.ts'
import { guardSessionId } from './captcha/guard_session.ts'
import { challengeSource } from './captcha/source/index.ts'
import { unlockTier } from './captcha/tier_lock.ts'
import { CAPTCHA_TIERS, type TierId } from './captcha/tiers.ts'
import { useCaptchaStats } from './captcha/use_captcha_stats.ts'

type View = 'captcha' | 'stats' | 'passed'

/** The tier assignment: still loading, failed, or settled (null meaning every tier side by side). */
type Assignment =
  | { state: 'loading' }
  | { state: 'failed' }
  | { state: 'ready'; tier: TierId | null; trusted: boolean }

const IS_TEST_BENCH = challengeSource.mode === 'local' && !guardSessionId

/** The captcha page: the assigned tier's challenge, or the test bench in local mode. */
export default function CaptchaPage() {
  const [view, setView] = useState<View>('captcha')
  const [passedTierId, setPassedTierId] = useState<TierId | null>(null)
  const [assignment, setAssignment] = useState<Assignment>({ state: 'loading' })
  const [generation, setGeneration] = useState(0)
  const [continuing, setContinuing] = useState(false)
  const { stats, track, clearPending, resetStats } = useCaptchaStats()

  const settleAssignment = useEffectEvent((next: Assignment) => setAssignment(next))

  useEffect(() => {
    challengeSource.assignTier().then(
      ({ tier, trusted }) => settleAssignment({ state: 'ready', tier, trusted }),
      () => settleAssignment({ state: 'failed' }),
    )
  }, [])

  const selectedTier = assignment.state === 'ready' ? assignment.tier : null
  const visibleTiers = selectedTier ? CAPTCHA_TIERS.filter((tier) => tier.id === selectedTier) : CAPTCHA_TIERS

  function resetCaptchas() {
    clearPending()
    setGeneration((current) => current + 1)
  }

  function handlePass(tierId: TierId) {
    if (!track.onPass(tierId)) {
      return
    }
    setPassedTierId(tierId)
    if (tierId === selectedTier) {
      unlockTier()
    }
    setView('passed')
  }

  /** After a pass: back to all tiers on the test bench, else a fresh challenge of the same tier. */
  function handlePassedContinue() {
    if (selectedTier) {
      resetCaptchas()
      if (IS_TEST_BENCH) {
        setAssignment({ state: 'ready', tier: null, trusted: false })
      }
    }
    setView('captcha')
  }

  function handleContinueTrusted() {
    setContinuing(true)
    challengeSource.continueTrusted()
  }

  const events: CaptchaEvents = { ...track, onPass: handlePass }

  if (assignment.state !== 'ready') {
    return (
      <div className="captcha-page">
        <p className="challenge-message">
          {assignment.state === 'loading' ? 'Loading the captcha…' : 'The captcha could not be loaded. Reload the page to try again.'}
        </p>
      </div>
    )
  }

  if (assignment.trusted) {
    return (
      <div className="captcha-page">
        <h2 className="captcha-page__title">You're already verified</h2>
        <p className="challenge-message">No captcha needed this time.</p>
        <button className="btn btn-primary" disabled={continuing} onClick={handleContinueTrusted}>
          Continue to the site
        </button>
      </div>
    )
  }

  return (
    <>
      <div
        className={view === 'captcha' ? 'captcha-page' : 'captcha-page view-hidden'}
        aria-hidden={view !== 'captcha'}
      >
        <h2 className="captcha-page__title">{selectedTier ? 'Captcha' : 'Captchas'}</h2>
        <div className={selectedTier ? 'captcha-grid captcha-grid--single' : 'captcha-grid'}>
          {visibleTiers.map((tier) => (
            <CaptchaBox
              key={`${tier.id}-${generation}`}
              tier={tier}
              linkTitle={IS_TEST_BENCH && !selectedTier}
              allowNewChallenge
              events={events}
            />
          ))}
        </div>

        {IS_TEST_BENCH ? (
          <div className="captcha-actions">
            <button className="btn btn-primary" onClick={() => setView('stats')}>
              Stats check
            </button>
            <button className="btn btn-danger" onClick={resetCaptchas}>
              Reset captchas
            </button>
          </div>
        ) : null}
      </div>

      {view === 'stats' ? (
        <StatsPage stats={stats} onBack={() => setView('captcha')} onReset={resetStats} />
      ) : null}

      {view === 'passed' ? (
        <PassedPage
          passedTierId={passedTierId}
          stats={stats}
          continueLabel={selectedTier ? 'Continue' : 'Back to captcha'}
          onContinue={handlePassedContinue}
        />
      ) : null}
    </>
  )
}
