import GoCaptcha from 'go-captcha-react'
import { useMemo } from 'react'
import type { ChallengeProps } from '../../captcha/events.ts'
import type { Point } from '../../captcha/source/contract.ts'
import { useChallengeAnswer } from '../../captcha/use_challenge_answer.ts'
import '../../styles/challenges_medium.css'
import ChallengeMessage from '../challenge_message.tsx'

const WIDGET_TITLE = 'Drag the piece into its hole'

/** Medium tier, drag-drop variant: the piece is dragged in two dimensions into its hole. */
export default function DragDropChallenge({ tierId, events, challenge, submit, replace }: ChallengeProps<'dragdrop'>) {
  const { view } = challenge
  const { message, reportOpen, requestNewChallenge, sendAnswer } = useChallengeAnswer({ tierId, events, submit, replace })
  const widgetConfig = useMemo(
    () => ({ width: view.width, height: view.height, title: WIDGET_TITLE, showTheme: true }),
    [view.width, view.height],
  )

  function confirmDrop(dropped: Point, resetPiece: () => void) {
    sendAnswer({ x: dropped.x, y: dropped.y }, resetPiece)
  }

  return (
    <div className="challenge-stack">
      <GoCaptcha.SlideRegion
        data={view}
        config={widgetConfig}
        events={{ move: reportOpen, confirm: confirmDrop, refresh: requestNewChallenge, close: requestNewChallenge }}
      />
      <ChallengeMessage message={message} />
    </div>
  )
}
