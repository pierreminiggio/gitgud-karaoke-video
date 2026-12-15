import test from 'node:test'
import assert from 'node:assert/strict'
import { tokenizeLine, buildSong, isPoopLine } from '../src/lyrics.mjs'

const raw = [
  { section: 'Intro', time: 0, text: 'Git-Good, Git' },
  { time: 10, text: 'Good' },
  { section: 'Chorus', time: 20, text: 'Tu pues le caca' },
]

test('tokenizeLine splits words and hyphenated syllables, keeping punctuation', () => {
  const tokens = tokenizeLine('Git-Good, Git-a')
  assert.deepEqual(tokens.map((t) => t.text), ['Git', 'Good,', 'Git', 'a'])
  assert.deepEqual(tokens.map((t) => t.joinNext), [true, false, true, false])
})

test('buildSong carries sections forward and computes line ends', () => {
  const song = buildSong(raw, {})
  assert.deepEqual(song.lines.map((l) => l.section), ['Intro', 'Intro', 'Chorus'])
  assert.equal(song.lines[0].end, 10)
  assert.equal(song.lines[1].end, 20)
  assert.equal(song.lines[2].end, 25)
  assert.equal(song.duration, 25)
})

test('buildSong spreads token onsets across the line, first onset = line time', () => {
  const song = buildSong(raw, {})
  const onsets = song.lines[0].tokens.map((t) => t.onset)
  assert.equal(onsets[0], 0)
  for (let i = 1; i < onsets.length; i++) assert.ok(onsets[i] > onsets[i - 1])
  assert.ok(onsets.at(-1) < song.lines[0].end)
})

test('delivery precedence: tokens > words > line.all > section > normal', () => {
  const config = {
    sections: { Intro: 'snappy' },
    lines: { 0: { all: 'vibrato', words: { good: 'yell' }, tokens: { 2: 'whisper' } } },
  }
  const song = buildSong(raw, config)
  assert.deepEqual(song.lines[0].tokens.map((t) => t.delivery), ['vibrato', 'yell', 'whisper'])
  assert.equal(song.lines[1].tokens[0].delivery, 'snappy')
  assert.equal(song.lines[2].tokens[0].delivery, 'normal')
})

test('isPoopLine detects the smelly lines', () => {
  assert.equal(isPoopLine('Tu pues le caca'), true)
  assert.equal(isPoopLine('Tu pues la merde'), true)
  assert.equal(isPoopLine('Git (pue la merde), Good, Git'), true)
  assert.equal(isPoopLine('Git-Good, Git-Good'), false)
})

test('poopAt is the onset of the first smelly word, null otherwise', () => {
  const song = buildSong(raw, {})
  assert.equal(song.lines[0].poopAt, null)
  const pues = song.lines[2].tokens[1]
  assert.equal(pues.text, 'pues')
  assert.equal(song.lines[2].poopAt, pues.onset)
})
