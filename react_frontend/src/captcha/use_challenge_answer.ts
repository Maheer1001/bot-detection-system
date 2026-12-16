import { useEffect, useRef, useState } from 'react'
import type { ChallengeProps } from './events.ts'
import type { Verdict } from './source/contract.ts'

/** Where a challenge's answer stands: none sent yet, waiting for the verdict, or passed. */
export type AnswerStatus = 'answering' | 'checking' | 'passed'

/** What a widget does when a wrong answer still leaves tries: put its piece, slider or clicks back. */
type ResetWidget = () => void

const CHECKING_MESSAGE = 'Checking…'
const PASSED_MESSAGE = 'Correct.'
const SEND_FAILED_MESSAGE = 'The answer could not be checked.'

/** The status line after a wrong answer that still leaves tries. */
export function triesLeftMessage(attemptsLeft: number): string {
  return `Not quite. ${attemptsLeft} ${attemptsLeft === 1 ? 'try' : 'tries'} left.`
}

/** What the hook needs from a challenge component's props; Answer is that variant's answer shape. */
type AnswerFlowProps<Answer> = Pick<ChallengeProps, 'tierId' | 'events' | 'replace'> & {
  submit: (answer: Answer) => Promise<Verdict>
}

/** The answer flow every challenge component shares, so a component only draws its widget. */
export function useChallengeAnswer<Answer>({ tierId, events, submit, replace }: AnswerFlowProps<Answer>) {
  const [status, setStatus] = useState<AnswerStatus>('answering')
  const [message, setMessage] = useState('')
  const opened = useRef(false)
  const locked = useRef(false)
  const mounted = useRef(true)

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
    }
  }, [])

  function settle(next: AnswerStatus, notice: string) {
    locked.current = next !== 'answering'
    setStatus(next)
    setMessage(notice)
  }

  function reportOpen() {
    if (opened.current) {
      return
    }
    opened.current = true
    events.onOpen(tierId)
  }

  function requestNewChallenge() {
    events.onRefresh(tierId)
    replace('refresh')
  }

  function applyVerdict(verdict: Verdict, resetWidget?: ResetWidget) {
    if (verdict.passed) {
      settle('passed', PASSED_MESSAGE)
      events.onPass(tierId)
      return
    }
    if (verdict.expired) {
      replace('expired')
      return
    }
    events.onFail(tierId)
    if (verdict.attemptsLeft === 0) {
      replace('out-of-attempts')
      return
    }
    settle('answering', triesLeftMessage(verdict.attemptsLeft))
    resetWidget?.()
  }

  function reportSendFailure(resetWidget?: ResetWidget) {
    settle('answering', SEND_FAILED_MESSAGE)
    events.onError(tierId)
    resetWidget?.()
  }

  function sendAnswer(answer: Answer, resetWidget?: ResetWidget) {
    if (locked.current) {
      return
    }
    reportOpen()
    settle('checking', CHECKING_MESSAGE)
    submit(answer).then(
      (verdict) => {
        if (mounted.current) {
          applyVerdict(verdict, resetWidget)
        }
      },
      () => {
        if (mounted.current) {
          reportSendFailure(resetWidget)
        }
      },
    )
  }

  return {
    status,
    message,
    isLocked: status !== 'answering',
    reportOpen,
    requestNewChallenge,
    sendAnswer,
    showMessage: setMessage,
  }
}
