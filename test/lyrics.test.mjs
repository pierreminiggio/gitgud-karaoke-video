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

// ---------- timing coming from the audio analysis ----------

const analysisRaw = [
  { section: 'Verse', time: 0, text: 'Git-Good, Git' },
  { time: 9, text: 'Good' },
  { section: 'Bridge', time: 20, text: 'Tu pues le caca' },
]
const tok = (onset, end, delivery = 'normal', wobble = null) => ({ onset, end, delivery, wobble })
const analysis = {
  lines: [
    { tokens: [tok(1.0, 1.4, 'snappy'), tok(2.0, 2.9, 'vibrato', { hz: 5.5, depth: 0.3 }), tok(3.0, 3.2, 'yell')] },
    { tokens: [tok(10, 10.5)] },
    { tokens: [tok(21, 21.2, 'whisper'), tok(21.5, 22), tok(22.5, 23, 'yell'), tok(23.5, 24)] },
  ],
}

test('with analysis, tokens take onset, duration, delivery and wobble from the audio', () => {
  const song = buildSong(analysisRaw, {}, {}, analysis)
  const tokens = song.lines[0].tokens
  assert.deepEqual(tokens.map((t) => t.onset), [1.0, 2.0, 3.0])
  assert.deepEqual(tokens.map((t) => Number(t.duration.toFixed(3))), [0.4, 0.9, 0.2])
  assert.deepEqual(tokens.map((t) => t.delivery), ['snappy', 'vibrato', 'yell'])
  assert.deepEqual(tokens[1].wobble, { hz: 5.5, depth: 0.3 })
  assert.equal(tokens[0].wobble, null)
})

test('with analysis, a line is shown shortly before it is sung, but not before the previous line ends', () => {
  const song = buildSong(analysisRaw, {}, {}, analysis)
  assert.deepEqual(song.lines.map((l) => Number(l.time.toFixed(2))), [0.4, 9.4, 20.4])
  assert.equal(song.lines[0].end, song.lines[1].time)
  assert.equal(song.lines[2].end, 25) // last token end + 1 s
  const tight = buildSong(
    [{ section: 'X', time: 0, text: 'A' }, { time: 5, text: 'B' }],
    {},
    {},
    { lines: [{ tokens: [tok(1, 5.0)] }, { tokens: [tok(5.2, 5.6)] }] },
  )
  assert.equal(tight.lines[1].time, 5.0)
})

test('with analysis, the audio duration ends the last line', () => {
  const song = buildSong(analysisRaw, {}, { duration: 30 }, analysis)
  assert.equal(song.duration, 30)
  assert.equal(song.lines[2].end, 30)
})

test('manual delivery overrides beat the analysis', () => {
  const config = { lines: { 1: { all: 'whisper' }, 2: { words: { pues: 'snappy' } } } }
  const song = buildSong(analysisRaw, config, {}, analysis)
  assert.equal(song.lines[1].tokens[0].delivery, 'whisper')
  assert.deepEqual(song.lines[2].tokens.map((t) => t.delivery), ['whisper', 'snappy', 'yell', 'normal'])
})

test('with analysis, poopAt is the analysed onset of the smelly word', () => {
  const song = buildSong(analysisRaw, {}, {}, analysis)
  assert.equal(song.lines[2].poopAt, 21.5)
})

test('analysis with the wrong token count is rejected', () => {
  const bad = { lines: [analysis.lines[0], analysis.lines[1], { tokens: [tok(21, 22)] }] }
  assert.throws(() => buildSong(analysisRaw, {}, {}, bad), /token count/i)
})
