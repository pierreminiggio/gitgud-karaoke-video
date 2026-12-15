import { mkdirSync, writeFileSync, rmSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'
import { chromium } from 'playwright'
import { loadSong } from '../src/song.mjs'
import { computeFrame } from '../src/frame.mjs'
import { planStills } from '../src/stills.mjs'
import { sceneHtml, sheetHtml, pageHtml } from '../src/scene-html.mjs'

const outDir = resolve('out')
const htmlDir = `${outDir}/html`
const stillsDir = `${outDir}/stills`
rmSync(outDir, { recursive: true, force: true })
mkdirSync(htmlDir, { recursive: true })
mkdirSync(stillsDir, { recursive: true })

const song = loadSong()
const plan = planStills(song)

const pages = [
  ...plan.stills.map((s) => ({ name: s.name, body: sceneHtml(computeFrame(song, s.time)) })),
  ...plan.sheets.map((s) => ({
    name: s.name,
    body: sheetHtml(s.frames.map((f) => ({ frame: computeFrame(song, f.time), label: f.label }))),
  })),
]

const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined })
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
for (const { name, body } of pages) {
  const file = `${htmlDir}/${name}.html`
  writeFileSync(file, pageHtml(body))
  await page.goto(pathToFileURL(file).href)
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({ path: `${stillsDir}/${name}.png` })
  console.log(`rendered ${name}.png`)
}
await browser.close()
