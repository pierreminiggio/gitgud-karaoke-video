import test from 'node:test'
import assert from 'node:assert/strict'
import { DELIVERIES, deliveryLook, wordStyle, VIBRATO_HZ } from '../src/delivery.mjs'

test('whispered words are smaller and yelled words are bigger', () => {
  assert.ok(deliveryLook('whisper').size < deliveryLook('normal').size)
  assert.ok(deliveryLook('yell').size > deliveryLook('normal').size)
})

test('a word is not visible (ghost) before its onset', () => {
  for (const d of DELIVERIES) assert.equal(wordStyle(d, -0.1).visible, false)
})

test('snappy words jump in fast: overshoot at the end of the hop, settled after', () => {
  assert.ok(wordStyle('snappy', 0.09).pop > 1.2)
  const settled = wordStyle('snappy', 0.4)
  assert.equal(settled.pop, 1)
  assert.equal(settled.ty, 0)
})

test('snappy entry is stepped (jumpy), not smooth', () => {
  const values = new Set()
  for (let a = 0; a < 0.09; a += 0.001) values.add(wordStyle('snappy', a).pop)
  assert.ok(values.size <= 4)
})

test('vibrato shakes at the vibrato frequency', () => {
  const period = 1 / VIBRATO_HZ
  const a = wordStyle('vibrato', 1.0)
  const b = wordStyle('vibrato', 1.0 + period)
  assert.ok(Math.abs(a.ty - b.ty) < 1e-9)
  let min = Infinity
  let max = -Infinity
  for (let t = 1; t < 1 + period; t += period / 50) {
    const ty = wordStyle('vibrato', t).ty
    min = Math.min(min, ty)
    max = Math.max(max, ty)
  }
  assert.ok(max > 5 && min < -5)
})

test('yell slams in big then shakes fast', () => {
  assert.ok(wordStyle('yell', 0.01).pop > 2)
  assert.equal(wordStyle('yell', 0.5).pop, 1)
  let maxTx = 0
  for (let t = 0.5; t < 0.6; t += 0.002) maxTx = Math.max(maxTx, Math.abs(wordStyle('yell', t).tx))
  assert.ok(maxTx > 3)
})

test('whisper fades in gently and stays translucent', () => {
  assert.ok(wordStyle('whisper', 0.05).opacity < wordStyle('whisper', 0.5).opacity)
  assert.ok(wordStyle('whisper', 1).opacity < 1)
})

test('unknown delivery falls back to normal', () => {
  assert.deepEqual(deliveryLook('???'), deliveryLook('normal'))
})

test('vibrato follows the measured wobble frequency and depth', () => {
  const wobble = { hz: 5, depth: 0.25 }
  const a = wordStyle('vibrato', 1.0, wobble)
  const b = wordStyle('vibrato', 1.2, wobble) // one period at 5 Hz
  assert.ok(Math.abs(a.ty - b.ty) < 1e-9)
  const amplitude = (w) => {
    let max = 0
    for (let t = 1; t < 1.5; t += 0.005) max = Math.max(max, Math.abs(wordStyle('vibrato', t, w).ty))
    return max
  }
  assert.ok(amplitude({ hz: 5, depth: 0.5 }) > amplitude({ hz: 5, depth: 0.2 }))
})

test('vibrato without measurements keeps the default frequency', () => {
  assert.deepEqual(wordStyle('vibrato', 1.0, null), wordStyle('vibrato', 1.0))
})
