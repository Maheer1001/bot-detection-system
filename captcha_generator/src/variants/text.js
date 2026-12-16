import { Captcha } from 'captcha.gif'

const PICTURE_WIDTH = 200
const PICTURE_HEIGHT = 70

const LETTER_COUNT = 5

const INK_COLOUR = 0

const SPECK_COUNT = 70

let generator = null

/** The captcha.gif generator with the edge filter switched on, built once. */
function loadGenerator() {
  generator ??= new Captcha({ filter: true, numberOfDots: SPECK_COUNT })
  return generator
}

export const textVariant = {
  async create() {
    const { buffer, token } = loadGenerator().generate(LETTER_COUNT, INK_COLOUR)
    return {
      view: {
        image: `data:image/gif;base64,${buffer.toString('base64')}`,
        width: PICTURE_WIDTH,
        height: PICTURE_HEIGHT,
      },
      solution: { text: token },
    }
  },
}
