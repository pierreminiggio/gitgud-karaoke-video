import { normalizeWord } from './lyrics.mjs'

function findToken(song, lineIndex, token) {
  const tokens = song.lines[lineIndex].tokens
  const found =
    typeof token === 'number' ? tokens[token] : tokens.find((t) => normalizeWord(t.text) === normalizeWord(token))
  if (!found) throw new Error(`Token "${token}" not found on line ${lineIndex}`)
  return found
}

const tokenOnset = (song, lineIndex, token) => findToken(song, lineIndex, token).onset

const STILLS = [
  { name: '01-intro-vibrato', line: 0, token: 11, offset: 0.4 },
  { name: '02-verse1-snappy', line: 3, token: 3, offset: 0.25 },
  { name: '03-verse1-whisper', line: 6, token: 3, offset: 0.3 },
  { name: '04-chorus-yell', line: 9, token: 12, offset: 0.25 },
  { name: '05-verse2-oops-whisper', line: 13, token: 'Oops', offset: 0.3 },
  { name: '06-bridge-pue-la-merde-poops', line: 21, token: '(pue', offset: 1.3 },
  { name: '07-bridge-tu-pues-le-caca-vibrato', line: 22, token: 'caca', offset: 0.1 },
  { name: '08-bridge-tu-pues-le-caca-yell', line: 24, token: 'caca', offset: 0.2 },
  { name: '09-outro-tu-pues-la-merde-whisper', line: 34, token: 'merde', offset: 0.3 },
  // fill: fraction of the word already sung (here: the word is half filled)
  { name: '10-karaoke-fill-outline-half-filled', line: 7, token: 3, fill: 0.5 },
]

const SHEETS = [
  { name: 'motion-snappy-onset', line: 3, token: 3, offsets: [0, 0.03, 0.06, 0.12] },
  { name: 'motion-vibrato-wobble', line: 22, token: 'pues', offsets: [0.8, 0.85, 0.9, 0.95] },
  { name: 'motion-yell-shake', line: 24, token: 'caca', offsets: [0.3, 0.31, 0.32, 0.33] },
]

export function planStills(song) {
  return {
    stills: STILLS.map((s) => {
      const token = findToken(song, s.line, s.token)
      return { name: s.name, time: token.onset + (s.fill !== undefined ? s.fill * token.duration : s.offset) }
    }),
    sheets: SHEETS.map((s) => {
      const base = tokenOnset(song, s.line, s.token)
      return {
        name: s.name,
        frames: s.offsets.map((o) => ({ time: base + o, label: `+${Math.round(o * 1000)} ms` })),
      }
    }),
  }
}
