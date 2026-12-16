import test from 'node:test'
import assert from 'node:assert/strict'
import { loadSong } from '../src/song.mjs'
import { buildSong } from '../src/lyrics.mjs'
import { computeFrame } from '../src/frame.mjs'
import { sceneHtml } from '../src/scene-html.mjs'

const song = loadSong()
const mid = (line, token) => {
  const t = song.lines[line].tokens[token]
  return t.onset + t.duration / 2
}

test('scene contains the lyric words and the section name', () => {
  const html = sceneHtml(computeFrame(song, mid(22, 1)))
  assert.ok(html.includes('pues'))
  assert.ok(html.includes('Bridge'))
})

test('scene renders one poop emoji per poop', () => {
  const frame = computeFrame(song, song.lines[22].poopAt + 1.5)
  const html = sceneHtml(frame)
  assert.equal(html.split('💩').length - 1, frame.poops.length)
  assert.equal(sceneHtml(computeFrame(song, mid(5, 1))).includes('💩'), false)
})

test('ghost, singing and sung words get different classes', () => {
  const html = sceneHtml(computeFrame(song, mid(22, 1)))
  assert.ok(html.includes('tok sung'))
  assert.ok(html.includes('tok singing'))
  assert.ok(html.includes('tok ghost'))
})

test('a singing word carries its fill progress and a filled overlay', () => {
  const token = song.lines[22].tokens[1]
  const html = sceneHtml(computeFrame(song, token.onset + token.duration / 2))
  assert.ok(html.includes('--fill:0.500'))
  assert.ok(html.includes('class="over"'))
})

test('lyrics text is HTML-escaped', () => {
  const evil = buildSong([{ section: 'X', time: 0, text: '<b>&' }], {})
  const html = sceneHtml(computeFrame(evil, 0.1))
  assert.equal(html.includes('<b>'), false)
  assert.ok(html.includes('&lt;b&gt;'))
})
