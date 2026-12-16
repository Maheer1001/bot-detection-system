type ChallengeMessageProps = {
  message: string
  className?: string
  keepSpace?: boolean
}

/** The status line under a challenge. */
export default function ChallengeMessage({ message, className = '', keepSpace = false }: ChallengeMessageProps) {
  if (!message && !keepSpace) {
    return null
  }
  return (
    <p className={`challenge-message ${className}`.trim()} role="status">
      {message}
    </p>
  )
}
