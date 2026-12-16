import test from 'node:test'
import assert from 'node:assert/strict'
import { loadSong } from '../src/song.mjs'

test('loadSong stretches the last line to the real audio duration', () => {
  const song = loadSong({ duration: 215.5 })
  assert.equal(song.duration, 215.5)
  assert.equal(song.lines.at(-1).end, 215.5)
})

test('loadSong rejects an audio duration shorter than the lyrics', () => {
  assert.throws(() => loadSong({ duration: 100 }), /duration/i)
})

test('loadSong uses the analysed audio timing: first word starts when the voice starts', () => {
  const song = loadSong()
  assert.ok(song.lines[0].tokens[0].onset > 1.5) // the intro is silent until about 1.8 s
  assert.ok(song.lines.every((l) => l.tokens.every((t) => t.duration > 0)))
})
