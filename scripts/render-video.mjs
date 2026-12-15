import { mkdirSync, rmSync, writeFileSync } from 'node:fs'
import { execFileSync, spawn } from 'node:child_process'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'
import { chromium } from 'playwright'
import { loadSong } from '../src/song.mjs'
import { computeFrame } from '../src/frame.mjs'
import { sceneHtml, pageHtml } from '../src/scene-html.mjs'
import { planFrames, frameFileName, splitRanges, parseDuration, ffmpegArgs } from '../src/video-plan.mjs'

const FPS = Number(process.env.FPS ?? 30)
const WORKERS = Number(process.env.WORKERS ?? 4)
const AUDIO = 'assets/gitgud.mp3'
const outDir = resolve('out')
const framesDir = `${outDir}/frames`
const videoDir = `${outDir}/video`
const output = `${videoDir}/gitgud-karaoke.mp4`

const audioDuration = parseDuration(
  execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', AUDIO], {
    encoding: 'utf8',
  }),
)
// RENDER_SECONDS limits the render to the first N seconds (quick smoke tests).
const duration = process.env.RENDER_SECONDS ? Math.min(Number(process.env.RENDER_SECONDS), audioDuration) : audioDuration

const song = loadSong({ duration: audioDuration })
const plan = planFrames(duration, FPS)
console.log(`Rendering ${plan.frameCount} frames (${duration.toFixed(2)}s at ${FPS} fps) with ${WORKERS} workers`)

rmSync(outDir, { recursive: true, force: true })
mkdirSync(framesDir, { recursive: true })
mkdirSync(videoDir, { recursive: true })

const shellFile = `${outDir}/shell.html`
writeFileSync(shellFile, pageHtml('<div id="root"></div>'))

const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined })
let done = 0

async function renderRange({ start, end }) {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  await page.goto(pathToFileURL(shellFile).href)
  await page.evaluate(() => document.fonts.ready)
  for (let i = start; i < end; i++) {
    const html = sceneHtml(computeFrame(song, plan.timeOf(i)))
    await page.evaluate((h) => {
      document.getElementById('root').innerHTML = h
    }, html)
    await page.screenshot({ path: `${framesDir}/${frameFileName(i)}`, type: 'jpeg', quality: 95 })
    if (++done % 300 === 0) console.log(`  ${done}/${plan.frameCount} frames`)
  }
  await page.close()
}

await Promise.all(splitRanges(plan.frameCount, WORKERS).map(renderRange))
await browser.close()
console.log('Encoding video with ffmpeg')

await new Promise((resolvePromise, reject) => {
  const ffmpeg = spawn('ffmpeg', ffmpegArgs({ fps: FPS, framesDir, audio: AUDIO, output, duration }), {
    stdio: 'inherit',
  })
  ffmpeg.on('error', reject)
  ffmpeg.on('exit', (code) => (code === 0 ? resolvePromise() : reject(new Error(`ffmpeg exited with code ${code}`))))
})
rmSync(framesDir, { recursive: true, force: true })
console.log(`Done: ${output}`)
