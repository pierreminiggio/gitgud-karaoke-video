import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { buildSong } from './lyrics.mjs'

const dataDir = fileURLToPath(new URL('../data/', import.meta.url))

export function loadSong() {
  const lyrics = JSON.parse(readFileSync(dataDir + 'lyrics.json', 'utf8'))
  const delivery = JSON.parse(readFileSync(dataDir + 'delivery.json', 'utf8'))
  return buildSong(lyrics, delivery)
}
