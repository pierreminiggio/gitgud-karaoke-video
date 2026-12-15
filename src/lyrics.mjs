const POOP_WORD = /^(pues?|caca|merde)$/i
const POOP_LINE = /\b(pues?|caca|merde)\b/i

export function normalizeWord(text) {
  return text.replace(/[^\p{L}\p{N}]/gu, '').toLowerCase()
}

export function tokenizeLine(text) {
  const tokens = []
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const syllables = word.split('-').filter(Boolean)
    syllables.forEach((syllable, i) => {
      tokens.push({ text: syllable, joinNext: i < syllables.length - 1 })
    })
  }
  return tokens
}

export function isPoopLine(text) {
  return POOP_LINE.test(text)
}

function resolveDelivery(config, section, lineIndex, token, tokenIndex) {
  const line = config.lines?.[lineIndex] ?? {}
  return (
    line.tokens?.[tokenIndex] ??
    line.words?.[normalizeWord(token.text)] ??
    line.all ??
    config.sections?.[section] ??
    'normal'
  )
}

export function buildSong(rawLyrics, deliveryConfig = {}, { lineFill = 0.85, lastLineSeconds = 5 } = {}) {
  let section = ''
  const lines = rawLyrics.map((raw, index) => {
    if (raw.section) section = raw.section
    const next = rawLyrics[index + 1]
    const end = next ? next.time : raw.time + lastLineSeconds
    const tokens = tokenizeLine(raw.text)
    const slot = ((end - raw.time) * lineFill) / tokens.length
    const built = tokens.map((token, i) => ({
      ...token,
      onset: raw.time + i * slot,
      duration: slot,
      delivery: resolveDelivery(deliveryConfig, section, index, token, i),
    }))
    const poopToken = isPoopLine(raw.text)
      ? (built.find((t) => POOP_WORD.test(normalizeWord(t.text))) ?? built[0])
      : null
    return {
      index,
      section,
      time: raw.time,
      end,
      text: raw.text,
      tokens: built,
      poopAt: poopToken ? poopToken.onset : null,
    }
  })
  return { lines, duration: lines.at(-1)?.end ?? 0 }
}
