import './seepine_click_hint_fix.js'
import { isVariant, VARIANTS } from './variants.js'

const USAGE = `usage: node src/generate.js <${Object.keys(VARIANTS).join('|')}>`

/** Prints a message on stderr and marks the process as failed. */
function fail(message) {
  process.stderr.write(`${message}\n`)
  process.exitCode = 1
}

/** Generates one challenge of a variant and prints it, or fails. */
async function generate(name) {
  if (!isVariant(name)) {
    fail(`unknown variant "${name}"; ${USAGE}`)
    return
  }
  try {
    const { view, solution } = await VARIANTS[name].create()
    process.stdout.write(`${JSON.stringify({ view, solution })}\n`)
  } catch (reason) {
    fail(`could not generate ${name}: ${reason?.message ?? reason}`)
  }
}

if (process.argv.length === 3) {
  await generate(process.argv[2])
} else {
  fail(USAGE)
}
