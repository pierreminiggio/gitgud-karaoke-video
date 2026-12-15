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
