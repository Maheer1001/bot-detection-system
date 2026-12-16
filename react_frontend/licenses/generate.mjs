
import { readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { build } from 'vite'

const LICENSES_DIRECTORY = dirname(fileURLToPath(import.meta.url))
const FRONTEND_DIRECTORY = dirname(LICENSES_DIRECTORY)
const OUTPUT_FILE = join(LICENSES_DIRECTORY, 'THIRD_PARTY_LICENSES.md')
const LICENCE_FILE_PATTERN = /^(licen[cs]e|copying)(\.(md|txt|markdown))?$/i
const README_FILE_PATTERN = /^readme(\.(md|markdown|txt))?$/i
const LICENCE_HEADING_PATTERN = /^#{1,6}\s*licen[cs]e\b.*$/im
const PATH_SEPARATOR = String.fromCharCode(92)

const BUNDLED_ASSETS = [
  {
    name: 'go-captcha-resources',
    usage: 'Background photos, puzzle tiles and hint-strip images bundled in @seepine/captcha (byte-identical copies)',
    source: 'https://github.com/wenlng/go-captcha-resources',
    file: 'assets/go-captcha-resources.txt',
  },
  {
    name: 'DejaVu Sans font',
    usage: 'Font bundled in @seepine/captcha, used for the click-in-order characters',
    source: 'https://github.com/dejavu-fonts/dejavu-fonts',
    file: 'assets/dejavu-sans.txt',
  },
  {
    name: 'Rock Salt font',
    usage: 'Font used by svg-captcha-browser for the Easy sum (vendored in src/assets/fonts)',
    source: 'https://github.com/google/fonts/tree/main/apache/rocksalt',
    file: 'assets/rock-salt.txt',
  },
]

/** Every module id that a production build of the app includes. */
async function bundledModuleIds() {
  const ids = new Set()
  await build({
    root: FRONTEND_DIRECTORY,
    configFile: join(FRONTEND_DIRECTORY, 'vite.config.ts'),
    logLevel: 'silent',
    build: { write: false },
    plugins: [
      {
        name: 'collect-bundled-modules',
        generateBundle() {
          for (const id of this.getModuleIds()) {
            ids.add(id)
          }
        },
      },
    ],
  })
  return ids
}

/** The innermost package directory of a module id inside node_modules, or null. */
function packageDirectoryOf(moduleId) {
  const path = moduleId.split(PATH_SEPARATOR).join('/').split('?')[0].replace(/^\0/, '')
  const marker = '/node_modules/'
  const start = path.lastIndexOf(marker)
  if (start === -1) {
    return null
  }
  const rest = path.slice(start + marker.length).split('/')
  const nameParts = rest[0].startsWith('@') ? rest.slice(0, 2) : rest.slice(0, 1)
  return path.slice(0, start + marker.length) + nameParts.join('/')
}

/** The licence section of a package's README, for packages without a licence file. */
function readmeLicenceSection(directory) {
  const readme = readdirSync(directory).find((file) => README_FILE_PATTERN.test(file))
  if (!readme) {
    return null
  }
  const text = readFileSync(join(directory, readme), 'utf8')
  const heading = LICENCE_HEADING_PATTERN.exec(text)
  return heading ? text.slice(heading.index).trim() : null
}

/** The licence text of an installed package: its licence file, else its README licence section. */
function licenceTextOf(directory) {
  const licenceFile = readdirSync(directory).find((file) => LICENCE_FILE_PATTERN.test(file))
  return licenceFile ? readFileSync(join(directory, licenceFile), 'utf8').trim() : readmeLicenceSection(directory)
}

/** A browsable https URL for a package's repository field (git+, ssh and git: forms included). */
function repositoryUrl(repository) {
  if (!repository) {
    return ''
  }
  return repository
    .replace(/^git\+/, '')
    .replace(/^(ssh:\/\/)?git@github\.com[:/]/, 'https://github.com/')
    .replace(/^git:\/\//, 'https://')
    .replace(/\.git$/, '')
}

/** Name, version, licence, repository and licence text of an installed package. */
function describePackage(directory) {
  const manifest = JSON.parse(readFileSync(join(directory, 'package.json'), 'utf8'))
  const repository = typeof manifest.repository === 'string' ? manifest.repository : manifest.repository?.url
  return {
    name: manifest.name,
    version: manifest.version,
    licence: typeof manifest.license === 'string' ? manifest.license : JSON.stringify(manifest.license ?? manifest.licenses),
    repository: repositoryUrl(repository),
    text: licenceTextOf(directory),
  }
}

/** A Markdown section holding one licence text in a fenced block. */
function licenceSection(heading, details, text) {
  const body = text ?? 'No licence file is included in the package; the licence named above applies.'
  return [`### ${heading}`, '', ...details, '', '``text', body, '``', ''].join('\n')
}

const directories = new Set()
for (const id of await bundledModuleIds()) {
  const directory = packageDirectoryOf(id)
  if (directory) {
    directories.add(directory)
  }
}

const packagesById = new Map()
for (const pkg of [...directories].map(describePackage)) {
  packagesById.set(`${pkg.name}@${pkg.version}`, pkg)
}
const packages = [...packagesById.values()].sort(
  (a, b) => a.name.localeCompare(b.name) || a.version.localeCompare(b.version, undefined, { numeric: true }),
)

const lines = [
  '# Third-party licences',
  '',
  'Open-source software and assets included in the built captcha page. This file',
  'is generated by `npm run licenses` (`licenses/generate.mjs`) from',
  'a production build, so it lists exactly what ships; regenerate it after',
  'changing dependencies.',
  '',
  '## npm packages in the bundle',
  '',
  '| Package | Version | Licence |',
  '| --- | --- | --- |',
  ...packages.map((pkg) => `| ${pkg.name} | ${pkg.version} | ${pkg.licence} |`),
  '',
  '## Bundled assets',
  '',
  ...BUNDLED_ASSETS.map((asset) => `- **${asset.name}**: ${asset.usage}. Source: ${asset.source}`),
  '',
  '## Licence texts',
  '',
  ...packages.map((pkg) =>
    licenceSection(`${pkg.name} ${pkg.version}`, [`Licence: ${pkg.licence}`, pkg.repository ? `Source: ${pkg.repository}` : ''].filter(Boolean), pkg.text),
  ),
  ...BUNDLED_ASSETS.map((asset) =>
    licenceSection(asset.name, [`Source: ${asset.source}`], readFileSync(join(LICENSES_DIRECTORY, asset.file), 'utf8').trim()),
  ),
]

writeFileSync(OUTPUT_FILE, lines.join('\n'))
console.log(`licenses/THIRD_PARTY_LICENSES.md: ${packages.length} packages, ${BUNDLED_ASSETS.length} bundled assets`)
