import { useState, type FormEvent } from 'react'
import type { ChallengeProps } from '../../captcha/events.ts'
import { useChallengeAnswer } from '../../captcha/use_challenge_answer.ts'
import '../../styles/challenges_hard.css'
import ChallengeMessage from '../challenge_message.tsx'

const ANSWER_MAX_LENGTH = 8

/** Hard tier, text variant: the letters in a distorted picture are typed back. */
export default function TextChallenge({ tierId, events, challenge, submit, replace }: ChallengeProps<'text'>) {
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
    <form className="challenge-stack text-challenge" onSubmit={handleSubmit}>
      <div className="text-challenge__picture">
        <img src={view.image} width={view.width} height={view.height} alt="Distorted letters to type" draggable={false} />
      </div>
      <div className="challenge-row">
        <input
          className="text-challenge__input"
          type="text"
          value={typed}
          onChange={(event) => handleTyping(event.target.value)}
          aria-label="Text in the picture"
          placeholder="Type the text"
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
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
