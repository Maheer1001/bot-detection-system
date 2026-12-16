import assert from 'node:assert/strict'
import { execFile } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { promisify } from 'node:util'
import { test } from 'node:test'
import { patchClickSource, SEEPINE_THUMB_BUG, SEEPINE_THUMB_FIX } from '../src/seepine_click_hint_fix.js'
import { isVariant, VARIANTS } from '../src/variants.js'
import { randomSum } from '../src/variants/maths.js'

const GENERATE_SCRIPT = fileURLToPath(new URL('../src/generate.js', import.meta.url))

const run = promisify(execFile)

/** Evaluates a sum such as `7+3-4` from left to right. */
function evaluate(expression) {
  const tokens = expression.match(/\d+|[+-]/g)
  let total = Number(tokens[0])
  for (let index = 1; index < tokens.length; index += 2) {
    total = tokens[index] === '+' ? total + Number(tokens[index + 1]) : total - Number(tokens[index + 1])
  }
  return total
}

/** Whether a value is plain JSON made only of numbers, strings, lists and objects of them. */
function isPlainJson(value) {
  if (typeof value === 'string' || (typeof value === 'number' && Number.isFinite(value))) {
    return true
  }
  if (Array.isArray(value)) {
    return value.every(isPlainJson)
  }
  if (typeof value === 'object' && value !== null && Object.getPrototypeOf(value) === Object.prototype) {
    return Object.values(value).every(isPlainJson)
  }
  return false
}

test('every variant creates a view of data URLs and a plain JSON solution kept out of the view', async () => {
  for (const [variant, generator] of Object.entries(VARIANTS)) {
    const { view, solution } = await generator.create()
    assert.match(view.image, /^data:image\/(png|jpeg|gif|svg\+xml)[;,]/, `${variant} image`)
    assert.ok(isPlainJson(solution), `${variant} solution is plain JSON`)
    assert.equal(JSON.stringify(view).includes(JSON.stringify(solution)), false, `${variant} view must not carry the solution`)
  }
})

test('solutions have the shapes the backend checks', async () => {
  for (const variant of ['jigsaw', 'dragdrop']) {
    const { solution } = await VARIANTS[variant].create()
    assert.deepEqual(Object.keys(solution).sort(), ['x', 'y'], variant)
  }
  const { solution: rotate } = await VARIANTS.rotate.create()
  assert.ok(rotate.angle >= 30 && rotate.angle <= 330)
  const { solution: click } = await VARIANTS.click.create()
  assert.ok(click.dots.length >= 4 && click.dots.length <= 5)
  for (const dot of click.dots) {
    assert.deepEqual(Object.keys(dot).sort(), ['height', 'width', 'x', 'y'])
  }
  const { solution: maths } = await VARIANTS.maths.create()
  assert.match(maths.text, /^\d+$/)
  const { solution: text } = await VARIANTS.text.create()
  assert.match(text.text, /^[a-z]{5}$/)
})

test('maths sums never go below zero and match their result', () => {
  for (let runs = 0; runs < 500; runs += 1) {
    const { expression, result } = randomSum()
    assert.match(expression, /^[1-9][+-][1-9][+-][1-9]$/)
    assert.equal(evaluate(expression), result)
    assert.ok(result >= 0)
  }
})

test('the click hint fix replaces the one buggy call and refuses changed sources', () => {
  assert.equal(patchClickSource(`a; ${SEEPINE_THUMB_BUG}; b`, 'test'), `a; ${SEEPINE_THUMB_FIX}; b`)
  assert.throws(() => patchClickSource('a; b', 'test'), /found it 0 times/)
  assert.throws(() => patchClickSource(`${SEEPINE_THUMB_BUG}${SEEPINE_THUMB_BUG}`, 'test'), /found it 2 times/)
})

test('variant names are recognised exactly', () => {
  assert.equal(isVariant('click'), true)
  assert.equal(isVariant('toString'), false)
  assert.equal(isVariant(undefined), false)
})

test('the command prints one JSON object with a view and a solution', async () => {
  const { stdout } = await run(process.execPath, [GENERATE_SCRIPT, 'maths'], { maxBuffer: 8 * 1024 * 1024 })
  const printed = JSON.parse(stdout)
  assert.deepEqual(Object.keys(printed).sort(), ['solution', 'view'])
  assert.match(printed.solution.text, /^\d+$/)
})

test('the command fails with a short message for an unknown variant or no variant', async () => {
  for (const args of [['nope'], []]) {
    await assert.rejects(run(process.execPath, [GENERATE_SCRIPT, ...args]), (error) => {
      assert.equal(error.code, 1)
      assert.match(error.stderr, /usage: node src\/generate\.js/)
      assert.equal(error.stdout, '')
      return true
    })
  }
})
