import type { VariantAnswers, VariantViews } from '../source/contract.ts'
import type { VariantId } from '../tiers.ts'

/** How one variant is generated and checked in the browser (local mode). */
export type LocalVariant<V extends VariantId, Solution = unknown> = {
  /** A new challenge: the view the component draws and the solution kept back for checking. */
  create(): Promise<{ view: VariantViews[V]; solution: Solution }>
  /** Whether `answer` solves the challenge whose stored solution is `solution`. */
  isCorrect(solution: Solution, answer: VariantAnswers[V]): boolean
}
