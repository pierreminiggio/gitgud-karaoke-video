const COUNT = 24
const STAGGER = 0.08

function mulberry32(seed) {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

// Poop emojis rain down from the moment the smelly word is sung.
export function poopsAt(song, t, { width = 1920, height = 1080 } = {}) {
  const poops = []
  for (const line of song.lines) {
    if (line.poopAt === null || t < line.poopAt) continue
    const rand = mulberry32(line.index * 7919 + 13)
    for (let i = 0; i < COUNT; i++) {
      const size = 90 + rand() * 110
      const x = 40 + rand() * (width - 80 - size)
      const vy = 520 + rand() * 300
      const rot0 = rand() * 360
      const spin = (rand() - 0.5) * 480
      const age = t - (line.poopAt + i * STAGGER)
      if (age < 0) continue
      const y = -size - 40 + vy * age
      if (y > height + 40) continue
      poops.push({ x, y, size, rot: rot0 + spin * age })
    }
  }
  return poops
}
