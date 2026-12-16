/** The `@seepine/captcha` module, which draws and checks the picture challenges. */

type SeepineLibrary = typeof import('@seepine/captcha')

/** A puzzle-piece shape: the mask that cuts it, its shadow and its overlay. */
export type TileImages = {
  maskImage: string
  shadowImage: string
  overlayImage: string
}

/** The bundled images every picture challenge draws from. */
export type SeepineAssets = {
  backgrounds: string[]
  thumbs: string[]
  tiles: TileImages[]
}

export type Seepine = {
  library: SeepineLibrary
  assets: SeepineAssets
  fontFamily: string
}

let loading: Promise<Seepine> | null = null

async function loadAssets(library: SeepineLibrary): Promise<{ assets: SeepineAssets; fontFamily: string }> {
  const {
    bg1, bg2, bg3, bg4, bg5, bg6, bg7, bg8, bg9, bg10, bg11, bg12, bg13, bg14, bg15, bg16,
    thumb1, thumb2, thumb3, thumb4, thumb5,
    tile1Mask, tile1Shadow, tile1Overlay,
    tile2Mask, tile2Shadow, tile2Overlay,
    tile3Mask, tile3Shadow, tile3Overlay,
    tile4Mask, tile4Shadow, tile4Overlay,
    dejavuSansFontFamily, dejavuSansFontData,
  } = await import('@seepine/captcha/assets')
  library.registerFont(dejavuSansFontFamily, dejavuSansFontData)
  return {
    fontFamily: dejavuSansFontFamily,
    assets: {
      backgrounds: [bg1, bg2, bg3, bg4, bg5, bg6, bg7, bg8, bg9, bg10, bg11, bg12, bg13, bg14, bg15, bg16],
      thumbs: [thumb1, thumb2, thumb3, thumb4, thumb5],
      tiles: [
        { maskImage: tile1Mask, shadowImage: tile1Shadow, overlayImage: tile1Overlay },
        { maskImage: tile2Mask, shadowImage: tile2Shadow, overlayImage: tile2Overlay },
        { maskImage: tile3Mask, shadowImage: tile3Shadow, overlayImage: tile3Overlay },
        { maskImage: tile4Mask, shadowImage: tile4Shadow, overlayImage: tile4Overlay },
      ],
    },
  }
}

/** The seepine library and assets, loaded once and shared by every challenge. */
export function loadSeepine(): Promise<Seepine> {
  loading ??= import('@seepine/captcha').then(async (library) => ({ library, ...(await loadAssets(library)) }))
  return loading
}

/** A data URL for image bytes returned by the library. */
export function toDataUrl(bytes: Uint8Array, mime: 'image/jpeg' | 'image/png'): string {
  let binary = ''
  for (let offset = 0; offset < bytes.length; offset += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(offset, offset + 0x8000))
  }
  return `data:${mime};base64,${btoa(binary)}`
}

/** One item of `items` at random. */
export function pickOne<T>(items: readonly T[]): T {
  return items[Math.floor(Math.random() * items.length)]
}
