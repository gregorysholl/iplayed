#!/usr/bin/env node
/**
 * Vendors @bruceblay/materia-ui-css into static/css/mako/.
 *
 * - copies the minified stylesheet
 * - copies the fonts referenced by @font-face (and their licenses)
 * - extracts the base64 sprite data: URLs into static/css/mako/sprites/ and
 *   rewrites the stylesheet to reference the self-hosted files, so the site's
 *   CSP (img-src 'self' ...) does not need to allow data: images
 * - writes VERSION and the upstream MIT LICENSE
 *
 * Run from iplayed_ssg/:  node scripts/vendor-materia-css.mjs
 */
import { createHash } from 'node:crypto'
import { mkdirSync, readFileSync, rmSync, writeFileSync, copyFileSync, existsSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = dirname(fileURLToPath(import.meta.url))
const ssgDir = resolve(__dirname, '..')
const pkgDir = resolve(ssgDir, 'node_modules', '@bruceblay', 'materia-ui-css')
const distDir = resolve(pkgDir, 'dist')
const outDir = resolve(ssgDir, 'static', 'css', 'mako')

if (!existsSync(resolve(distDir, 'mako.min.css'))) {
  console.error(`Missing ${distDir}/mako.min.css. Run "npm install" in iplayed_ssg/ first.`)
  process.exit(1)
}

const pkg = JSON.parse(readFileSync(resolve(pkgDir, 'package.json'), 'utf8'))
const fullCss = readFileSync(resolve(distDir, 'mako.css'), 'utf8')
let minCss = readFileSync(resolve(distDir, 'mako.min.css'), 'utf8')

// Build a map of sprite variable name -> base64 payload from the readable build.
const sprites = new Map()
const varRe = /--mako-([a-z-]+)-url:\s*url\("data:image\/png;base64,([^"]+)"\)/g
for (const match of fullCss.matchAll(varRe)) {
  sprites.set(match[2], `${match[1]}.png`)
}
if (sprites.size === 0) {
  console.error('No sprite data: URLs found in dist/mako.css')
  process.exit(1)
}

rmSync(resolve(outDir, 'sprites'), { recursive: true, force: true })
mkdirSync(resolve(outDir, 'sprites'), { recursive: true })
mkdirSync(resolve(outDir, 'fonts'), { recursive: true })

for (const [base64, filename] of sprites) {
  writeFileSync(resolve(outDir, 'sprites', filename), Buffer.from(base64, 'base64'))
  const dataUri = `data:image/png;base64,${base64}`
  if (!minCss.includes(dataUri)) {
    console.warn(`warning: sprite ${filename} not found verbatim in mako.min.css`)
  }
  minCss = minCss.split(dataUri).join(`sprites/${filename}`)
}

// Rewrite relative font URLs so they resolve from /css/mako/mako.min.css.
for (const font of [
  'Reactor7.woff',
  'silkscreen-700.woff2',
  'press-start-2p-400.woff2',
]) {
  minCss = minCss.split(`url(./fonts/${font})`).join(`url(fonts/${font})`)
  copyFileSync(resolve(distDir, 'fonts', font), resolve(outDir, 'fonts', font))
}
for (const license of ['OFL.txt', 'Reactor7-LICENSE.txt']) {
  copyFileSync(resolve(distDir, 'fonts', license), resolve(outDir, 'fonts', license))
}

writeFileSync(resolve(outDir, 'mako.min.css'), minCss)
copyFileSync(resolve(pkgDir, 'LICENSE'), resolve(outDir, 'LICENSE'))
writeFileSync(
  resolve(outDir, 'VERSION'),
  `@bruceblay/materia-ui-css ${pkg.version}\n` +
    `sha256(mako.min.css, post-vendoring): ${createHash('sha256').update(minCss).digest('hex')}\n` +
    'Source: https://github.com/bruceblay/materia-ui\n',
)

console.log(
  `Vendored @bruceblay/materia-ui-css ${pkg.version}: mako.min.css ` +
    `(${(minCss.length / 1024).toFixed(1)} kB), ${sprites.size} sprites`,
)
