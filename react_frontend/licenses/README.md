# Licences

Everything about the licences of the open-source code and assets in the
captcha page is kept in this folder.

| Path | Contents |
| --- | --- |
| [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md) | Generated. A table of every npm package in the built page (name, version, licence), followed by each package's full licence text and source link, then the bundled assets below. |
| [`assets/go-captcha-resources.txt`](assets/go-captcha-resources.txt) | MIT. Background photos, puzzle tiles and hint-strip images bundled inside @seepine/captcha (byte-identical copies of [go-captcha-resources](https://github.com/wenlng/go-captcha-resources)). |
| [`assets/dejavu-sans.txt`](assets/dejavu-sans.txt) | Bitstream Vera licence. DejaVu Sans font bundled inside @seepine/captcha, used for the click-in-order characters ([dejavu-fonts](https://github.com/dejavu-fonts/dejavu-fonts)). |
| [`assets/rock-salt.txt`](assets/rock-salt.txt) | Apache-2.0. Rock Salt font vendored at `src/assets/fonts/RockSalt-Regular.ttf`, used for the Easy sum ([google/fonts](https://github.com/google/fonts/tree/main/apache/rocksalt)). |
| [`generate.mjs`](generate.mjs) | Writes `THIRD_PARTY_LICENSES.md`. |

## Regenerating

```bash
npm run licenses
```

The generator runs a production build in memory with the project's Vite
config and lists every package that ends up in the page. The list therefore
includes the browser polyfills Vite injects for captcha.gif (crypto-browserify
and its dependencies), and excludes tools that are only used during
development. A package's licence text is taken from its `LICENSE` file, or from
the licence section of its README when it has no separate file. Run it after
adding, removing or upgrading a dependency.

The asset licences in `assets/` are copied from the upstream repositories
linked above; they change only when an asset is replaced.

## Summary

All shipped code and assets are under MIT, BSD-2-Clause, BSD-3-Clause, ISC,
Apache-2.0, Zlib or the Bitstream Vera font licence.
