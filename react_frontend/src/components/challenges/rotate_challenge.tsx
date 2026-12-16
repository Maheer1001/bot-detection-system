import '../../styles/challenges_hard.css'
import GoCaptcha from 'go-captcha-react'
import { useMemo } from 'react'
import type { ChallengeProps } from '../../captcha/events.ts'
import { useChallengeAnswer } from '../../captcha/use_challenge_answer.ts'
import ChallengeMessage from '../challenge_message.tsx'

/** Hard tier, rotate variant: turn the centre until it lines up with its surroundings. */
export default function RotateChallenge({ tierId, events, challenge, submit, replace }: ChallengeProps<'rotate'>) {
  const { view } = challenge
  const { status, message, reportOpen, requestNewChallenge, sendAnswer } = useChallengeAnswer({
    tierId,
    events,
    submit,
    replace,
  })
  const config = useMemo(() => ({ size: view.size, title: 'Drag the slider to straighten the picture' }), [view])
  const picture = useMemo(
    () => ({ angle: 0, image: view.image, thumb: view.thumb, thumbSize: view.thumbSize }),
    [view],
  )

  function confirmAngle(angle: number, resetSlider: () => void) {
    sendAnswer({ angle }, resetSlider)
  }

  return (
    <div className="challenge-stack rotate-challenge" aria-busy={status === 'checking'}>
      <GoCaptcha.Rotate
        config={config}
        data={picture}
        events={{ rotate: reportOpen, refresh: requestNewChallenge, confirm: confirmAngle }}
      />
      <ChallengeMessage message={message} className="rotate-challenge__message" keepSpace />
    </div>
  )
}
