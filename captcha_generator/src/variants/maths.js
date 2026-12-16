import { randomInt } from 'node:crypto'
import { fileURLToPath } from 'node:url'
import svgCaptcha from 'svg-captcha'

const ROCK_SALT_FONT_PATH = fileURLToPath(
  new URL('../../../react_frontend/src/assets/fonts/RockSalt-Regular.ttf', import.meta.url),
)

const DRAWING_OPTIONS = {
  noise: 14,
  color: false,
  width: 200,
  height: 72,
  fontSize: 54,
}

const OPERAND_RANGE = { min: 1, max: 9 }

const OPERATORS = ['+', '-']

let fontLoaded = false

/** A random whole number from `min` to `max` inclusive. */
function randomBetween(min, max) {
  return randomInt(min, max + 1)
}

/** The next operation and number for a running total. */
function nextStep(total) {
  const picked = OPERATORS[randomBetween(0, OPERATORS.length - 1)]
  const operator = picked === '-' && total < OPERAND_RANGE.min ? '+' : picked
  const largest = operator === '-' ? Math.min(OPERAND_RANGE.max, total) : OPERAND_RANGE.max
  return { operator, operand: randomBetween(OPERAND_RANGE.min, largest) }
}

/** The total after applying one step. */
function applyStep(total, step) {
  return step.operator === '+' ? total + step.operand : total - step.operand
}

/** Three random numbers joined by two random operations, evaluated left to right. */
export function randomSum() {
  const first = randomBetween(OPERAND_RANGE.min, OPERAND_RANGE.max)
  const second = nextStep(first)
  const afterSecond = applyStep(first, second)
  const third = nextStep(afterSecond)
  return {
    expression: `${first}${second.operator}${second.operand}${third.operator}${third.operand}`,
    result: applyStep(afterSecond, third),
  }
}

/** Loads Rock Salt into svg-captcha once. */
function ensureFontLoaded() {
  if (fontLoaded) {
    return
  }
  svgCaptcha.loadFont(ROCK_SALT_FONT_PATH)
  fontLoaded = true
}

/** An SVG string as a data URL an image element can show. */
function svgDataUrl(svg) {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

export const mathsVariant = {
  async create() {
    ensureFontLoaded()
    const sum = randomSum()
    const image = svgDataUrl(svgCaptcha(sum.expression, DRAWING_OPTIONS))
    return {
      view: { image, width: DRAWING_OPTIONS.width, height: DRAWING_OPTIONS.height },
      solution: { text: String(sum.result) },
    }
  },
}
