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

// Precedence: manual tokens > manual words > manual line.all > audio analysis > section default > normal.
function resolveDelivery(config, section, lineIndex, token, tokenIndex, analysed) {
  const line = config.lines?.[lineIndex] ?? {}
  return (
    line.tokens?.[tokenIndex] ??
    line.words?.[normalizeWord(token.text)] ??
    line.all ??
    analysed ??
    config.sections?.[section] ??
    'normal'
  )
}

/**
 * rawLyrics: [{ section?, time, text }]. With `analysis` (data/timing.json, from the vocal analysis),
 * token onsets, durations, delivery and wobble come from the audio; otherwise tokens are spread evenly
 * over each line's authored time span.
 */
export function buildSong(
  rawLyrics,
  deliveryConfig = {},
  { lineFill = 0.85, lastLineSeconds = 5, duration, lead = 0.6 } = {},
  analysis = null,
) {
  const tokenized = rawLyrics.map((raw) => tokenizeLine(raw.text))
  if (analysis) {
    tokenized.forEach((tokens, i) => {
      if (analysis.lines[i]?.tokens.length !== tokens.length) {
        throw new Error(`Analysis token count mismatch on line ${i}: lyrics have ${tokens.length}, analysis has ${analysis.lines[i]?.tokens.length}`)
      }
    })
  }

  // Display start of each line: authored time, or (analysis) shortly before the first word is sung.
  const starts = rawLyrics.map((raw, i) => {
    if (!analysis) return raw.time
    const first = analysis.lines[i].tokens[0].onset
    const previousEnd = i > 0 ? analysis.lines[i - 1].tokens.at(-1).end : 0
    return Math.min(first, Math.max(previousEnd, first - lead))
  })

  let section = ''
  const lines = rawLyrics.map((raw, index) => {
    if (raw.section) section = raw.section
    const isLast = index === rawLyrics.length - 1
    const lastTokenEnd = analysis ? analysis.lines[index].tokens.at(-1).end : 0
    const end = !isLast
      ? starts[index + 1]
      : (duration ?? (analysis ? lastTokenEnd + 1 : raw.time + lastLineSeconds))
    const slot = ((end - raw.time) * lineFill) / tokenized[index].length
    const built = tokenized[index].map((token, i) => {
      const heard = analysis?.lines[index].tokens[i]
      return {
        ...token,
        onset: heard ? heard.onset : raw.time + i * slot,
        duration: heard ? heard.end - heard.onset : slot,
        wobble: heard?.wobble ?? null,
        delivery: resolveDelivery(deliveryConfig, section, index, token, i, heard?.delivery),
      }
    })
    const poopToken = isPoopLine(raw.text)
      ? (built.find((t) => POOP_WORD.test(normalizeWord(t.text))) ?? built[0])
      : null
    return {
      index,
      section,
      time: starts[index],
      end,
      text: raw.text,
      tokens: built,
      poopAt: poopToken ? poopToken.onset : null,
    }
  })
  return { lines, duration: lines.at(-1)?.end ?? 0 }
}
