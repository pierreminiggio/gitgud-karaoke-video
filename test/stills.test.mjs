import test from 'node:test'
import assert from 'node:assert/strict'
import { loadSong } from '../src/song.mjs'
import { computeFrame } from '../src/frame.mjs'
import { planStills } from '../src/stills.mjs'
import { DELIVERIES } from '../src/delivery.mjs'

const song = loadSong()
const plan = planStills(song)

test('stills have unique kebab-case names and times inside the song', () => {
  const names = plan.stills.map((s) => s.name)
  assert.equal(new Set(names).size, names.length)
  for (const s of plan.stills) {
    assert.match(s.name, /^[0-9]{2}-[a-z0-9-]+$/)
    assert.ok(s.time >= 0 && s.time <= song.duration)
  }
})

test('stills showcase every delivery style', () => {
  const seen = new Set()
  for (const s of plan.stills) {
    for (const t of computeFrame(song, s.time).line.tokens) if (t.state === 'sung') seen.add(t.delivery)
  }
  for (const d of DELIVERIES) assert.ok(seen.has(d), `no still shows "${d}"`)
})

test('at least two stills show poops', () => {
  const withPoops = plan.stills.filter((s) => computeFrame(song, s.time).poops.length > 0)
  assert.ok(withPoops.length >= 2)
})

test('motion sheets have 4 ascending frames', () => {
  assert.ok(plan.sheets.length >= 3)
  for (const sheet of plan.sheets) {
    assert.equal(sheet.frames.length, 4)
    for (let i = 1; i < 4; i++) assert.ok(sheet.frames[i].time > sheet.frames[i - 1].time)
  }
})
