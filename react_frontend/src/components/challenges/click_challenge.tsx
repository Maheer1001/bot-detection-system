import '../../styles/challenges_medium.css'
import GoCaptcha from 'go-captcha-react'
import { useMemo } from 'react'
import type { ChallengeProps } from '../../captcha/events.ts'
import type { Point } from '../../captcha/source/contract.ts'
import { useChallengeAnswer } from '../../captcha/use_challenge_answer.ts'
import ChallengeMessage from '../challenge_message.tsx'

/** Medium tier, click variant: click the hint strip's characters in order. */
export default function ClickChallenge({ tierId, events, challenge, submit, replace }: ChallengeProps<'click'>) {
  const { view } = challenge
  const { status, message, reportOpen, requestNewChallenge, sendAnswer, showMessage } = useChallengeAnswer({
    tierId,
    events,
    submit,
    replace,
  })
  const config = useMemo(
    () => ({
      width: view.width,
      height: view.height,
      thumbWidth: view.thumbWidth,
      thumbHeight: view.thumbHeight,
      title: 'Click in order:',
      buttonText: 'Confirm',
    }),
    [view],
  )
  const picture = useMemo(() => ({ image: view.image, thumb: view.thumb }), [view])

  function confirmClicks(points: Point[], resetClicks: () => void) {
    if (points.length === 0) {
      showMessage('Click the characters on the picture first.')
      return
    }
    sendAnswer({ clicks: points.map(({ x, y }) => ({ x, y })) }, resetClicks)
  }

  return (
    <div className="challenge-stack click-challenge" aria-busy={status === 'checking'}>
      <GoCaptcha.Click
        config={config}
        data={picture}
        events={{ click: reportOpen, refresh: requestNewChallenge, confirm: confirmClicks }}
      />
      <ChallengeMessage message={message} className="click-challenge__message" keepSpace />
    </div>
  )
}
