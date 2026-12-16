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
    for (const t of computeFrame(song, s.time).line.tokens) if (t.state !== 'ghost') seen.add(t.delivery)
  }
  for (const d of DELIVERIES) assert.ok(seen.has(d), `no still shows "${d}"`)
})

test('delivery stills really show the delivery they are named after', () => {
  for (const name of ['vibrato', 'snappy', 'whisper', 'yell']) {
    const still = plan.stills.find((s) => s.name.includes(`-${name}`))
    assert.ok(still, `no ${name} still`)
    const deliveries = computeFrame(song, still.time).line.tokens.filter((t) => t.state === 'singing').map((t) => t.delivery)
    assert.ok(deliveries.includes(name), `${still.name} does not show a ${name} word being sung`)
  }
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

test('a still shows outline, half-filled and filled words side by side', () => {
  const wipe = plan.stills.find((s) => s.name.includes('fill'))
  assert.ok(wipe, 'no fill still')
  const tokens = computeFrame(song, wipe.time).line.tokens
  const states = new Set(tokens.map((t) => t.state))
  for (const state of ['ghost', 'singing', 'sung']) assert.ok(states.has(state), `missing ${state}`)
  const singing = tokens.find((t) => t.state === 'singing')
  assert.ok(singing.fill > 0.3 && singing.fill < 0.7)
})
