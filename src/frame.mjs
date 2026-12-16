import { backgroundAt } from './background.mjs'
import { deliveryLook, wordStyle } from './delivery.mjs'
import { poopsAt } from './poop.mjs'

const WIDTH = 1920
const HEIGHT = 1080
const MIN_FONT = 54
const MAX_FONT = 150
const USABLE_WIDTH = 1720

function fitFontSize(tokens) {
  const weighted = tokens.reduce((sum, t) => sum + (t.text.length + 0.5) * deliveryLook(t.delivery).size, 0)
  const rows = weighted <= 24 ? 1 : weighted <= 52 ? 2 : 3
  const size = (USABLE_WIDTH * rows) / (weighted * 0.85)
  return Math.round(Math.min(MAX_FONT, Math.max(MIN_FONT, size)))
}

export function activeLineIndex(song, t) {
  let active = 0
  for (const line of song.lines) if (t >= line.time) active = line.index
  return active
}

export function computeFrame(song, t) {
  const lineIndex = activeLineIndex(song, t)
  const line = song.lines[lineIndex]
  const tokens = line.tokens.map((token) => {
    const look = deliveryLook(token.delivery)
    const age = t - token.onset
    return {
      text: token.text,
      joinNext: token.joinNext,
      delivery: token.delivery,
      state: age < 0 ? 'ghost' : age < token.duration ? 'singing' : 'sung',
      fill: Math.min(1, Math.max(0, age / token.duration)),
      size: look.size,
      weight: look.weight,
      letterSpacing: look.letterSpacing,
      style: wordStyle(token.delivery, age, token.wobble),
    }
  })
  return {
    time: t,
    width: WIDTH,
    height: HEIGHT,
    background: backgroundAt(t),
    section: line.section,
    lineIndex,
    line: { text: line.text, tokens, fontSize: fitFontSize(line.tokens) },
    prevText: song.lines[lineIndex - 1]?.text ?? null,
    nextText: song.lines[lineIndex + 1]?.text ?? null,
    poops: poopsAt(song, t, { width: WIDTH, height: HEIGHT }),
    progress: Math.min(1, Math.max(0, t / song.duration)),
  }
}
