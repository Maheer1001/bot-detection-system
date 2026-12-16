import type { Captcha, Color } from 'captcha.gif'
import type { LocalVariant } from './variant.ts'

const PICTURE_WIDTH = 200
const PICTURE_HEIGHT = 70

const LETTER_COUNT = 5

const INK_COLOUR: Color = 0

const SPECK_COUNT = 70

let generator: Promise<Captcha> | null = null

/** Load captcha.gif once and build its generator with the edge filter switched on. */
function loadGenerator(): Promise<Captcha> {
  generator ??= import('captcha.gif').then(({ Captcha }) => new Captcha({ filter: true, numberOfDots: SPECK_COUNT }))
  return generator
}

export const textVariant: LocalVariant<'text', string> = {
  async create() {
    const loaded = await loadGenerator()
    const { buffer, token } = loaded.generate(LETTER_COUNT, INK_COLOUR)
    return {
      view: {
        image: `data:image/gif;base64,${buffer.toString('base64')}`,
        width: PICTURE_WIDTH,
        height: PICTURE_HEIGHT,
      },
      solution: token,
    }
  },

  isCorrect(solution, answer) {
    return answer.text.trim().toLowerCase() === solution.toLowerCase()
  },
}
