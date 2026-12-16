import { existsSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { buildSong } from './lyrics.mjs'

const dataDir = fileURLToPath(new URL('../data/', import.meta.url))
const readJson = (name) => JSON.parse(readFileSync(dataDir + name, 'utf8'))

// `duration` (seconds) is the real length of the audio: the last line lasts until the end of the song.
// Word timing and delivery come from data/timing.json (vocal analysis) when it exists.
export function loadSong({ duration } = {}) {
  const lyrics = readJson('lyrics.json')
  const delivery = readJson('delivery.json')
  const timing = existsSync(dataDir + 'timing.json') ? readJson('timing.json') : null
  if (duration !== undefined) {
    const lastTime = lyrics.at(-1).time
    if (duration <= lastTime) {
      throw new RangeError(`Audio duration (${duration}s) is shorter than the lyrics (last line starts at ${lastTime}s)`)
    }
  }
  return buildSong(lyrics, delivery, { duration }, timing)
}
