import { loadSvgCaptcha } from '../svg_captcha.ts'
import type { LocalVariant } from './variant.ts'

const DRAWING_OPTIONS = {
  noise: 14,
  color: false,
  width: 200,
  height: 72,
  fontSize: 54,
}

const OPERAND_RANGE = { min: 1, max: 9 }

const OPERATORS = ['+', '-'] as const

type Operator = (typeof OPERATORS)[number]

/** A sum with two operations, such as `7+3-4`, and its result. */
type Sum = { expression: string; result: number }

/** A random whole number from `min` to `max` inclusive. */
function randomBetween(min: number, max: number): number {
  return min + Math.floor(Math.random() * (max - min + 1))
}

/** The next operation and number for a running total. */
function nextStep(total: number): { operator: Operator; operand: number } {
  const picked = OPERATORS[randomBetween(0, OPERATORS.length - 1)]
  const operator: Operator = picked === '-' && total < OPERAND_RANGE.min ? '+' : picked
  const largest = operator === '-' ? Math.min(OPERAND_RANGE.max, total) : OPERAND_RANGE.max
  return { operator, operand: randomBetween(OPERAND_RANGE.min, largest) }
}

/** The total after applying one step. */
function applyStep(total: number, step: { operator: Operator; operand: number }): number {
  return step.operator === '+' ? total + step.operand : total - step.operand
}

/** Three random numbers joined by two random operations, evaluated left to right. */
function randomSum(): Sum {
  const first = randomBetween(OPERAND_RANGE.min, OPERAND_RANGE.max)
  const second = nextStep(first)
  const afterSecond = applyStep(first, second)
  const third = nextStep(afterSecond)
  return {
    expression: `${first}${second.operator}${second.operand}${third.operator}${third.operand}`,
    result: applyStep(afterSecond, third),
  }
}

/** An SVG string as a data URL an image element can show. */
function svgDataUrl(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

export const mathsVariant: LocalVariant<'maths', string> = {
  async create() {
    const { drawText } = await loadSvgCaptcha()
    const sum = randomSum()
    const image = svgDataUrl(drawText(sum.expression, DRAWING_OPTIONS))
    return {
      view: { image, width: DRAWING_OPTIONS.width, height: DRAWING_OPTIONS.height },
      solution: String(sum.result),
    }
  },

  isCorrect(solution, answer) {
    return answer.text.trim() === solution
  },
}
