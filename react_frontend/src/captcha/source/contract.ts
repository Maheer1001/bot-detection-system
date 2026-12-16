import type { TierId, VariantId } from '../tiers.ts'

/** Picture data for go-captcha-react's Slide and SlideRegion widgets (jigsaw and drag-drop). */
export type SlideView = {
  image: string
  thumb: string
  thumbX: number
  thumbY: number
  thumbWidth: number
  thumbHeight: number
  width: number
  height: number
}

/** Picture data for go-captcha-react's Rotate widget. */
export type RotateView = {
  image: string
  thumb: string
  thumbSize: number
  size: number
}

/** Picture data for go-captcha-react's Click widget: the picture and the hint strip. */
export type ClickView = {
  image: string
  thumb: string
  width: number
  height: number
  thumbWidth: number
  thumbHeight: number
}

/** A single picture to read and type an answer for (the sum and the text captcha). */
export type TypedView = {
  image: string
  width: number
  height: number
}

/** What each variant's component is given to draw. */
export type VariantViews = {
  jigsaw: SlideView
  dragdrop: SlideView
  rotate: RotateView
  click: ClickView
  maths: TypedView
  text: TypedView
}

/** A point in picture pixels. */
export type Point = { x: number; y: number }

/** What each variant's component sends back as its answer. */
export type VariantAnswers = {
  jigsaw: Point
  dragdrop: Point
  rotate: { angle: number }
  click: { clicks: Point[] }
  maths: { text: string }
  text: { text: string }
}

/** A challenge ready to show: its id, tier, variant and the view to draw. */
export type IssuedChallenge<Variant extends VariantId = VariantId> = {
  [V in Variant]: { challengeId: string; tier: TierId; variant: V; view: VariantViews[V] }
}[Variant]

/** An answer to one challenge, ready to submit. */
export type Submission<Variant extends VariantId = VariantId> = {
  [V in Variant]: { challengeId: string; variant: V; answer: VariantAnswers[V] }
}[Variant]

/** The outcome of a submission in local mode. */
export type Verdict = {
  passed: boolean
  attemptsLeft: number
  expired: boolean
}

/** Which variant a new challenge should be: `keep` the same one or `avoid` it. */
export type VariantPreference = { keep: VariantId } | { avoid: VariantId }

/** The tier to show (null: every tier side by side) and whether the visitor is already trusted. */
export type TierAssignment = { tier: TierId | null; trusted: boolean }

/** Where challenges come from and where answers go. */
export type ChallengeSource = {
  readonly mode: 'local' | 'server'
  /** The tier to show and whether the visitor is already trusted. */
  assignTier(): Promise<TierAssignment>
  /** Which variant a new challenge should be: `keep` the same one or `avoid` it. */
  createChallenge(tier: TierId, preference?: VariantPreference): Promise<IssuedChallenge>
  /** Submit an answer: local mode resolves with the verdict, server mode navigates away. */
  submitAnswer(submission: Submission): Promise<Verdict>
  /** Send an already trusted visitor back to the site, through the server's 303 response. */
  continueTrusted(): void
}
