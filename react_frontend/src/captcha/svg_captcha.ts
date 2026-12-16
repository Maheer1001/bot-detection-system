import * as svgCaptcha from 'svg-captcha-browser'
import { create, createMathExpr, loadFont } from 'svg-captcha-browser'
import fontUrl from '../assets/fonts/RockSalt-Regular.ttf?url'

/** Options accepted by every svg-captcha-browser generator. */
export type SvgCaptchaOptions = NonNullable<Parameters<typeof create>[0]>

/** The library's main export, which draws any given text as a captcha SVG. */
type DrawText = (text: string, options?: SvgCaptchaOptions) => string

const drawText = (svgCaptcha as unknown as { default: DrawText }).default

/** The generators svg-captcha-browser offers once its font is ready. */
export type SvgCaptcha = {
  create: typeof create
  createMathExpr: typeof createMathExpr
  drawText: DrawText
}

let fontLoading: Promise<unknown> | null = null

/** The svg-captcha-browser generators, once the shared font has loaded. */
export async function loadSvgCaptcha(): Promise<SvgCaptcha> {
  fontLoading ??= loadFont(fontUrl).catch((reason: unknown) => {
    fontLoading = null
    throw reason
  })
  await fontLoading
  return { create, createMathExpr, drawText }
}
