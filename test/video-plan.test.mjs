import test from 'node:test'
import assert from 'node:assert/strict'
import { planFrames, frameFileName, splitRanges, parseDuration, ffmpegArgs } from '../src/video-plan.mjs'

test('planFrames covers the whole duration, rounding up', () => {
  assert.equal(planFrames(10, 30).frameCount, 300)
  assert.equal(planFrames(10.01, 30).frameCount, 301)
})

test('planFrames maps frame index to time', () => {
  const plan = planFrames(10, 30)
  assert.equal(plan.timeOf(0), 0)
  assert.equal(plan.timeOf(30), 1)
  assert.ok(Math.abs(plan.timeOf(299) - 299 / 30) < 1e-12)
})

test('frame file names are 1-based and zero-padded for ffmpeg', () => {
  assert.equal(frameFileName(0), 'frame-000001.jpg')
  assert.equal(frameFileName(6419), 'frame-006420.jpg')
})

test('splitRanges gives contiguous, balanced, non-overlapping ranges', () => {
  const ranges = splitRanges(10, 3)
  assert.deepEqual(ranges, [
    { start: 0, end: 4 },
    { start: 4, end: 7 },
    { start: 7, end: 10 },
  ])
})

test('splitRanges never returns empty ranges', () => {
  assert.deepEqual(splitRanges(2, 4), [
    { start: 0, end: 1 },
    { start: 1, end: 2 },
  ])
})

test('parseDuration reads ffprobe output', () => {
  assert.equal(parseDuration('215.562449\n'), 215.562449)
  assert.throws(() => parseDuration('N/A'), /duration/i)
})

test('ffmpegArgs assembles frames and the song into an mp4', () => {
  const args = ffmpegArgs({
    fps: 30,
    framesDir: 'out/frames',
    audio: 'assets/gitgud.mp3',
    output: 'out/video/gitgud-karaoke.mp4',
    duration: 215.5624,
  })
  const joined = args.join(' ')
  assert.ok(joined.includes('-framerate 30 -i out/frames/frame-%06d.jpg'))
  assert.ok(joined.includes('-i assets/gitgud.mp3'))
  assert.ok(joined.includes('-c:v libx264'))
  assert.ok(joined.includes('-pix_fmt yuv420p'))
  assert.ok(joined.includes('-c:a aac'))
  assert.ok(joined.includes('-t 215.562'))
  assert.equal(args.at(-1), 'out/video/gitgud-karaoke.mp4')
  assert.ok(args.includes('-y'))
})
