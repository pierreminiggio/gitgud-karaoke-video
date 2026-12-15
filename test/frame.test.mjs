import test from 'node:test'
import assert from 'node:assert/strict'
import { loadSong } from '../src/song.mjs'
import { computeFrame } from '../src/frame.mjs'

const song = loadSong()

test('real song data loads with all 35 lines and a plausible duration', () => {
  assert.equal(song.lines.length, 35)
  assert.ok(song.duration > 200)
})

test('active line follows the lyrics timing', () => {
  assert.equal(computeFrame(song, 0).lineIndex, 0)
  assert.equal(computeFrame(song, 138.0).lineIndex, 22)
  assert.equal(computeFrame(song, 138.0).line.text, 'Tu pues le caca')
})

test('words are outlines (ghost) until sung, fill while being sung, then stay filled', () => {
  const frame = computeFrame(song, 138.0)
  assert.deepEqual(frame.line.tokens.map((t) => t.state), ['sung', 'singing', 'ghost', 'ghost'])
})

test('fill progresses from 0 to 1 over the duration of the word', () => {
  const token = song.lines[22].tokens[1]
  const fillAt = (age) => computeFrame(song, token.onset + age).line.tokens[1].fill
  assert.equal(fillAt(0), 0)
  assert.ok(Math.abs(fillAt(token.duration / 2) - 0.5) < 1e-9)
  assert.equal(fillAt(token.duration + 0.1), 1)
  assert.equal(computeFrame(song, token.onset - 0.1).line.tokens[1].fill, 0)
})

test('frame exposes section, previous and next lines', () => {
  const frame = computeFrame(song, 138.0)
  assert.equal(frame.section, 'Bridge')
  assert.equal(frame.prevText, song.lines[21].text)
  assert.equal(frame.nextText, song.lines[23].text)
  assert.equal(computeFrame(song, 0).prevText, null)
})

test('font size shrinks for longer lines and stays within bounds', () => {
  const short = computeFrame(song, 138.0).line.fontSize
  const long = computeFrame(song, 47.5).line.fontSize
  assert.ok(short > long)
  assert.ok(long >= 54 && short <= 150)
})

test('poops rain on the smelly lines only', () => {
  const trigger = song.lines[22].poopAt
  assert.equal(computeFrame(song, 50).poops.length, 0)
  assert.equal(computeFrame(song, trigger - 0.1).poops.length, 0)
  assert.ok(computeFrame(song, trigger + 1.5).poops.length > 5)
  assert.ok(computeFrame(song, song.lines[34].poopAt + 1.5).poops.length > 5)
})

test('poops fall over time', () => {
  const trigger = song.lines[22].poopAt
  const early = computeFrame(song, trigger + 0.3).poops[0]
  const later = computeFrame(song, trigger + 0.8).poops[0]
  assert.ok(later.y > early.y)
})

test('frames are deterministic', () => {
  assert.deepEqual(computeFrame(song, 133.6), computeFrame(song, 133.6))
})

test('background comes from the website color cycle', () => {
  assert.deepEqual(computeFrame(song, 0).background.bg, [255, 255, 255])
})
