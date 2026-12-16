import '../styles/captchas.css'
import { useEffect, useEffectEvent, useRef, useState } from 'react'
import type { CaptchaEvents, ChallengeProps, ReplaceReason } from '../captcha/events.ts'
import {
  challengeSource,
  type IssuedChallenge,
  type Submission,
  type VariantAnswers,
  type VariantPreference,
} from '../captcha/source/index.ts'
import { tierHref } from '../captcha/tier_lock.ts'
import { VARIANT_TITLES, type CaptchaTier, type VariantId } from '../captcha/tiers.ts'
import ClickChallenge from './challenges/click_challenge.tsx'
import DragDropChallenge from './challenges/drag_drop_challenge.tsx'
import JigsawChallenge from './challenges/jigsaw_challenge.tsx'
import MathsChallenge from './challenges/maths_challenge.tsx'
import RotateChallenge from './challenges/rotate_challenge.tsx'
import TextChallenge from './challenges/text_challenge.tsx'

const REPLACE_NOTICES: Record<ReplaceReason, string> = {
  refresh: '',
  expired: 'That challenge expired. Here is a new one.',
  'out-of-attempts': 'Out of tries. Here is a new one.',
}

type CaptchaBoxProps = {
  tier: CaptchaTier
  linkTitle: boolean
  allowNewChallenge: boolean
  events: CaptchaEvents
}

/** The component that draws the challenge's variant. */
function VariantChallenge(props: ChallengeProps) {
  switch (props.challenge.variant) {
    case 'jigsaw':
      return <JigsawChallenge {...(props as ChallengeProps<'jigsaw'>)} />
    case 'maths':
      return <MathsChallenge {...(props as ChallengeProps<'maths'>)} />
    case 'rotate':
      return <RotateChallenge {...(props as ChallengeProps<'rotate'>)} />
    case 'click':
      return <ClickChallenge {...(props as ChallengeProps<'click'>)} />
    case 'dragdrop':
      return <DragDropChallenge {...(props as ChallengeProps<'dragdrop'>)} />
    case 'text':
      return <TextChallenge {...(props as ChallengeProps<'text'>)} />
  }
}

/** One tier's panel: its title, the current variant and the challenge itself. */
export default function CaptchaBox({ tier, linkTitle, allowNewChallenge, events }: CaptchaBoxProps) {
  const { id: tierId, title } = tier
  const [challenge, setChallenge] = useState<IssuedChallenge | null>(null)
  const [failed, setFailed] = useState(false)
  const [notice, setNotice] = useState('')
  const latestRequest = useRef(0)

  function load(preference?: VariantPreference) {
    latestRequest.current += 1
    const request = latestRequest.current
    challengeSource.createChallenge(tierId, preference).then(
      (created) => {
        if (request === latestRequest.current) {
          setFailed(false)
          setChallenge(created)
        }
      },
      () => {
        if (request === latestRequest.current) {
          setFailed(true)
          events.onError(tierId)
        }
      },
    )
  }

  const loadFirst = useEffectEvent(() => load())

  useEffect(() => {
    loadFirst()
    return () => {
      latestRequest.current += 1
    }
  }, [])

  function newChallenge() {
    events.onRefresh(tierId)
    setNotice('')
    load(challenge ? { avoid: challenge.variant } : undefined)
  }

  function replaceChallenge(reason: ReplaceReason) {
    setNotice(REPLACE_NOTICES[reason])
    load(challenge ? { keep: challenge.variant } : undefined)
  }

  function submit(answer: VariantAnswers[VariantId]) {
    if (!challenge) {
      return Promise.reject(new Error('No challenge to answer'))
    }
    const submission = { challengeId: challenge.challengeId, variant: challenge.variant, answer } as Submission
    return challengeSource.submitAnswer(submission)
  }

  const boxEvents: CaptchaEvents = {
    ...events,
    onOpen: (tierId) => {
      setNotice('')
      events.onOpen(tierId)
    },
  }

  return (
    <div className="captcha-box">
      <h3 className="captcha-box__title">
        {linkTitle ? (
          <a className="captcha-box__link" href={tierHref(tierId)}>
            {title}
          </a>
        ) : (
          title
        )}
      </h3>
      <p className="captcha-box__kind">{challenge ? VARIANT_TITLES[challenge.variant] : 'Loading…'}</p>
      {notice ? (
        <p className="challenge-message captcha-box__notice" role="status">
          {notice}
        </p>
      ) : null}
      <div className="captcha-box__widget">
        {failed ? <p className="challenge-message">The challenge could not be loaded.</p> : null}
        {challenge && !failed ? (
          <VariantChallenge
            key={challenge.challengeId}
            tierId={tierId}
            events={boxEvents}
            challenge={challenge}
            submit={submit}
            replace={replaceChallenge}
          />
        ) : null}
      </div>
      {allowNewChallenge ? (
        <button type="button" className="challenge-link" onClick={newChallenge}>
          New challenge
        </button>
      ) : null}
    </div>
  )
}
