// Same color cycle as the "epilepsie" animation of the gitgud.fr home page.
const PERIOD = 3
const KEYFRAMES = [
  [0, [255, 255, 255], [0, 0, 0]],
  [0.15, [255, 0, 0], [0, 255, 255]],
  [0.3, [0, 255, 0], [255, 0, 255]],
  [0.45, [0, 0, 255], [255, 255, 0]],
  [0.6, [255, 255, 0], [0, 0, 255]],
  [0.75, [0, 255, 255], [255, 0, 0]],
  [0.9, [255, 0, 255], [0, 255, 0]],
  [1, [255, 255, 255], [0, 0, 0]],
]

const mix = (a, b, p) => a.map((v, i) => Math.round(v + (b[i] - v) * p))

export function backgroundAt(t) {
  const phase = (((t % PERIOD) + PERIOD) % PERIOD) / PERIOD
  let i = 0
  while (i < KEYFRAMES.length - 2 && phase >= KEYFRAMES[i + 1][0]) i++
  const [p0, bg0, fg0] = KEYFRAMES[i]
  const [p1, bg1, fg1] = KEYFRAMES[i + 1]
  const p = (phase - p0) / (p1 - p0)
  const bg = mix(bg0, bg1, p)
  const fg = mix(fg0, fg1, p)
  const luminance = (0.2126 * fg[0] + 0.7152 * fg[1] + 0.0722 * fg[2]) / 255
  return { bg, fg, outline: luminance > 0.5 ? 'rgb(0,0,0)' : 'rgb(255,255,255)' }
}
