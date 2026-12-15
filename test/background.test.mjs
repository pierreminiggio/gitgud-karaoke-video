import test from 'node:test'
import assert from 'node:assert/strict'
import { backgroundAt } from '../src/background.mjs'

test('starts white with black text, like the website', () => {
  const c = backgroundAt(0)
  assert.deepEqual(c.bg, [255, 255, 255])
  assert.deepEqual(c.fg, [0, 0, 0])
})

test('hits red/cyan at 15% of the 3s cycle', () => {
  const c = backgroundAt(0.45)
  assert.deepEqual(c.bg, [255, 0, 0])
  assert.deepEqual(c.fg, [0, 255, 255])
})

test('interpolates between keyframes', () => {
  const c = backgroundAt(0.3) // 2/3 of the way from white to red
  assert.deepEqual(c.bg, [255, 85, 85])
})

test('loops every 3 seconds', () => {
  assert.deepEqual(backgroundAt(3.0), backgroundAt(0))
  assert.deepEqual(backgroundAt(4.2), backgroundAt(1.2))
})

test('outline contrasts with the text color', () => {
  assert.equal(backgroundAt(0).outline, 'rgb(255,255,255)')
  assert.equal(backgroundAt(0.45).outline, 'rgb(0,0,0)')
})
