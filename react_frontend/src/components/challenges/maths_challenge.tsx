import { useState, type FormEvent } from 'react'
import type { ChallengeProps } from '../../captcha/events.ts'
import { useChallengeAnswer } from '../../captcha/use_challenge_answer.ts'
import '../../styles/challenges_easy.css'
import ChallengeMessage from '../challenge_message.tsx'

const ANSWER_MAX_LENGTH = 4

/** Easy tier, maths variant: solve a pictured sum such as `7+3-4`. */
export default function MathsChallenge({ tierId, events, challenge, submit, replace }: ChallengeProps<'maths'>) {
  const { view } = challenge
  const [typed, setTyped] = useState('')
  const { message, isLocked, reportOpen, sendAnswer } = useChallengeAnswer({ tierId, events, submit, replace })
  const hasAnswer = typed.trim() !== ''

  function handleTyping(value: string) {
    setTyped(value)
    reportOpen()
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!hasAnswer) {
      return
    }
    sendAnswer({ text: typed })
    setTyped('')
  }

  return (
    <form className="challenge-stack maths-challenge" onSubmit={handleSubmit}>
      <div className="maths-challenge__picture">
        <img
          src={view.image}
          width={view.width}
          height={view.height}
          alt="A sum with two operations to work out"
          draggable={false}
        />
      </div>
      <div className="challenge-row">
        <input
          className="maths-challenge__input"
          type="text"
          inputMode="numeric"
          pattern="[0-9 ]*"
          value={typed}
          onChange={(event) => handleTyping(event.target.value)}
          aria-label="Answer to the sum"
          placeholder="Answer"
          autoComplete="off"
          maxLength={ANSWER_MAX_LENGTH}
          disabled={isLocked}
        />
        <button type="submit" className="btn btn-primary" disabled={isLocked || !hasAnswer}>
          Check
        </button>
      </div>
      <ChallengeMessage message={message} />
    </form>
  )
}
