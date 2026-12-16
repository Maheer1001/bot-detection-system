import GoCaptcha from 'go-captcha-react'
import type { ChallengeProps } from '../../captcha/events.ts'
import type { Point } from '../../captcha/source/contract.ts'
import { useChallengeAnswer } from '../../captcha/use_challenge_answer.ts'
import ChallengeMessage from '../challenge_message.tsx'

const SLIDE_TITLE = 'Drag the slider to fit the piece'

/** Easy tier, jigsaw variant: slide the cut-out piece into its slot. */
export default function JigsawChallenge({ tierId, events, challenge, submit, replace }: ChallengeProps<'jigsaw'>) {
  const { view } = challenge
  const { message, reportOpen, requestNewChallenge, sendAnswer } = useChallengeAnswer({ tierId, events, submit, replace })

  const slideConfig = { width: view.width, height: view.height, title: SLIDE_TITLE }
  const slideData = {
    image: view.image,
    thumb: view.thumb,
    thumbX: view.thumbX,
    thumbY: view.thumbY,
    thumbWidth: view.thumbWidth,
    thumbHeight: view.thumbHeight,
  }

  function confirmDrop(dropped: Point, resetSlider: () => void) {
    sendAnswer({ x: dropped.x, y: dropped.y }, resetSlider)
  }

  return (
    <div className="challenge-stack">
      <GoCaptcha.Slide
        data={slideData}
        config={slideConfig}
        events={{ move: reportOpen, refresh: requestNewChallenge, confirm: confirmDrop }}
      />
      <ChallengeMessage message={message} />
    </div>
  )
}
