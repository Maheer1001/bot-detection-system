import { randomInt } from 'node:crypto'
import { createRequire } from 'node:module'
import { dirname, join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { assertClickHintFixApplied } from './seepine_click_hint_fix.js'

const ASSETS_FOLDER = join(
  dirname(createRequire(import.meta.url).resolve('@seepine/captcha/package.json')),
  'dist',
  'assets',
)

const BACKGROUND_FILES = Array.from({ length: 16 }, (_, index) => `slide/backgrounds/image_v2_${index + 1}.mjs`)

const THUMB_FILES = Array.from({ length: 5 }, (_, index) => `slide/backgrounds/thumb_${index + 1}.mjs`)

const TILE_NUMBERS = [1, 2, 3, 4]

const FONT_FILE = 'fonts/dejavu-sans.mjs'

let loading = null

/** One asset module from the package's `dist/assets` folder. */
function importAsset(relativePath) {
  return import(pathToFileURL(join(ASSETS_FOLDER, relativePath)).href)
}

/** The base64 data of each asset module. */
async function importAssetData(relativePaths) {
  const modules = await Promise.all(relativePaths.map(importAsset))
  return modules.map((module) => module.data)
}

/** The mask, shadow and overlay of one puzzle-piece shape. */
async function importTile(tileNumber) {
  const [maskImage, shadowImage, overlayImage] = await importAssetData([
    `slide/tiles/${tileNumber}-mask.mjs`,
    `slide/tiles/${tileNumber}-shadow.mjs`,
    `slide/tiles/${tileNumber}-overlay.mjs`,
  ])
  return { maskImage, shadowImage, overlayImage }
}

/** The library, its images and its registered DejaVu Sans font. */
async function loadLibraryAndAssets() {
  const library = await import('@seepine/captcha')
  assertClickHintFixApplied()
  const [backgrounds, thumbs, tiles, font] = await Promise.all([
    importAssetData(BACKGROUND_FILES),
    importAssetData(THUMB_FILES),
    Promise.all(TILE_NUMBERS.map(importTile)),
    importAsset(FONT_FILE),
  ])
  library.registerFont(font.family, font.data)
  return { library, assets: { backgrounds, thumbs, tiles }, fontFamily: font.family }
}

/** The seepine library and assets, loaded once and shared by every challenge. */
export function loadSeepine() {
  loading ??= loadLibraryAndAssets().catch((reason) => {
    loading = null
    throw reason
  })
  return loading
}

/** A data URL for image bytes returned by the library. */
export function toDataUrl(bytes, mime) {
  return `data:${mime};base64,${Buffer.from(bytes).toString('base64')}`
}

/** One item of a list at random, drawn with `crypto.randomInt`. */
export function pickOne(items) {
  return items[randomInt(items.length)]
}
