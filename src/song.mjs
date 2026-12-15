import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { buildSong } from './lyrics.mjs'

const dataDir = fileURLToPath(new URL('../data/', import.meta.url))

// `duration` (seconds) is the real length of the audio: the last line lasts until the end of the song.
export function loadSong({ duration } = {}) {
  const lyrics = JSON.parse(readFileSync(dataDir + 'lyrics.json', 'utf8'))
  const delivery = JSON.parse(readFileSync(dataDir + 'delivery.json', 'utf8'))
  if (duration === undefined) return buildSong(lyrics, delivery)
  const lastTime = lyrics.at(-1).time
  if (duration <= lastTime) {
    throw new RangeError(`Audio duration (${duration}s) is shorter than the lyrics (last line starts at ${lastTime}s)`)
  }
  return buildSong(lyrics, delivery, { lastLineSeconds: duration - lastTime })
}
