import { normalizeWord } from './lyrics.mjs'

// Where to look: a fixed token (line + token index or text), or the first word of a given delivery in a line range.
function findToken(song, spec) {
  if (spec.delivery) {
    for (let i = spec.from; i <= spec.to; i++) {
      const token = song.lines[i].tokens.find((t) => t.delivery === spec.delivery)
      if (token) return token
    }
    throw new Error(`No "${spec.delivery}" word between lines ${spec.from} and ${spec.to}`)
  }
  const tokens = song.lines[spec.line].tokens
  const found =
    typeof spec.token === 'number' ? tokens[spec.token] : tokens.find((t) => normalizeWord(t.text) === normalizeWord(spec.token))
  if (!found) throw new Error(`Token "${spec.token}" not found on line ${spec.line}`)
  return found
}

const STILLS = [
  { name: '01-intro-vibrato', delivery: 'vibrato', from: 0, to: 4, offset: 0.5 },
  { name: '02-verse1-snappy', delivery: 'snappy', from: 2, to: 8, offset: 0.1 },
  { name: '03-verse1-whisper', delivery: 'whisper', from: 5, to: 12, offset: 0.1 },
  { name: '04-chorus-yell', delivery: 'yell', from: 9, to: 10, offset: 0.15 },
  { name: '05-verse2-oops', line: 13, token: 'Oops', offset: 0.1 },
  { name: '06-bridge-pue-la-merde-poops', line: 21, token: '(pue', offset: 1.3 },
  { name: '07-bridge-tu-pues-le-caca', line: 22, token: 'caca', offset: 0.1 },
  { name: '08-bridge-tu-pues-le-caca-again', line: 24, token: 'caca', offset: 0.1 },
  { name: '09-outro-tu-pues-la-merde', line: 34, token: 'merde', offset: 0.1 },
  // fill: fraction of the word already sung (here: the word is half filled)
  { name: '10-karaoke-fill-outline-half-filled', line: 7, token: 2, fill: 0.5 },
]

const SHEETS = [
  { name: 'motion-snappy-onset', delivery: 'snappy', from: 2, to: 8, offsets: [0, 0.03, 0.06, 0.12] },
  { name: 'motion-vibrato-wobble', delivery: 'vibrato', from: 0, to: 4, offsets: [0.4, 0.45, 0.5, 0.55] },
  { name: 'motion-yell-shake', delivery: 'yell', from: 9, to: 10, offsets: [0.3, 0.31, 0.32, 0.33] },
]

export function planStills(song) {
  return {
    stills: STILLS.map((s) => {
      const token = findToken(song, s)
      return { name: s.name, time: token.onset + (s.fill !== undefined ? s.fill * token.duration : s.offset) }
    }),
    sheets: SHEETS.map((s) => {
      const token = findToken(song, s)
      return {
        name: s.name,
        frames: s.offsets.map((o) => ({ time: token.onset + o, label: `+${Math.round(o * 1000)} ms` })),
      }
    }),
  }
}
