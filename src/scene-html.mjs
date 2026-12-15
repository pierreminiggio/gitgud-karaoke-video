import { pathToFileURL } from 'node:url'
import { fileURLToPath } from 'node:url'

const escapeHtml = (s) =>
  s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

const rgb = (c) => `rgb(${c.join(',')})`

function tokenHtml(token) {
  const { style } = token
  const css = [
    `font-size:${token.size}em`,
    `font-weight:${token.weight}`,
    `letter-spacing:${token.letterSpacing}em`,
  ]
  if (token.state !== 'ghost') {
    css.push(
      `opacity:${style.opacity.toFixed(3)}`,
      `transform:translate(${style.tx.toFixed(1)}px,${style.ty.toFixed(1)}px) rotate(${style.rot.toFixed(2)}deg) scale(${style.pop.toFixed(3)})`,
    )
  }
  if (token.state === 'singing') css.push(`--fill:${token.fill.toFixed(3)}`)
  const text = escapeHtml(token.text)
  const overlay = token.state === 'singing' ? `<span class="over" aria-hidden="true">${text}</span>` : ''
  return `<span class="tok ${token.state} ${token.delivery}" style="${css.join(';')}"><span class="base">${text}</span>${overlay}</span>`
}

function lineHtml(tokens) {
  const groups = []
  let current = []
  for (const token of tokens) {
    current.push(token)
    if (!token.joinNext) {
      groups.push(current)
      current = []
    }
  }
  if (current.length) groups.push(current)
  return groups.map((g) => `<span class="group">${g.map(tokenHtml).join('')}</span>`).join(' ')
}

function formatTime(t) {
  const m = Math.floor(t / 60)
  const s = (t % 60).toFixed(1).padStart(4, '0')
  return `${m}:${s}`
}

export function sceneHtml(frame) {
  const { bg, fg, outline } = frame.background
  const poops = frame.poops
    .map(
      (p) =>
        `<span class="poop" style="left:${p.x.toFixed(1)}px;top:${p.y.toFixed(1)}px;font-size:${p.size.toFixed(0)}px;transform:rotate(${p.rot.toFixed(1)}deg)">💩</span>`,
    )
    .join('')
  const prev = frame.prevText ? `<div class="side prev">${escapeHtml(frame.prevText)}</div>` : ''
  const next = frame.nextText ? `<div class="side next">${escapeHtml(frame.nextText)}</div>` : ''
  return `<div class="scene" style="--bg:${rgb(bg)};--fg:${rgb(fg)};--outline:${outline}">
  <div class="poops">${poops}</div>
  <div class="hud"><span class="chip">${escapeHtml(frame.section)}</span><span class="brand">GIT GUD · Pierre Miniggio</span></div>
  ${prev}
  <div class="stage"><div class="line" style="font-size:${frame.line.fontSize}px">${lineHtml(frame.line.tokens)}</div></div>
  ${next}
  <div class="progress"><div style="width:${(frame.progress * 100).toFixed(2)}%"></div></div>
  <div class="time">${formatTime(frame.time)}</div>
</div>`
}

export const SCENE_CSS = `
html,body{margin:0;background:#000}
.scene{position:relative;width:1920px;height:1080px;overflow:hidden;background:var(--bg);color:var(--fg);font-family:'Montserrat',sans-serif}
.poops{position:absolute;inset:0}
.poop{position:absolute;line-height:1;filter:drop-shadow(0 8px 10px rgba(0,0,0,.35))}
.hud{position:absolute;top:40px;left:56px;right:56px;display:flex;justify-content:space-between;align-items:center;font-weight:800}
.chip{padding:10px 28px;border-radius:999px;font-size:34px;letter-spacing:.12em;text-transform:uppercase;background:var(--fg);color:var(--bg)}
.brand{font-size:30px;letter-spacing:.08em;-webkit-text-stroke:.2em var(--outline);paint-order:stroke fill}
.stage{position:absolute;left:100px;right:100px;top:210px;bottom:240px;display:flex;align-items:center;justify-content:center;text-align:center}
.line{line-height:1.12}
.group{display:inline-block;white-space:nowrap;margin:0 .14em}
.tok{position:relative;display:inline-block;margin:0 .06em;transform-origin:50% 75%}
.tok .base,.tok .over{-webkit-text-stroke:.1em var(--outline);paint-order:stroke fill}
.tok.ghost .base,.tok.singing .base{color:transparent;-webkit-text-stroke:.03em var(--fg);opacity:.55}
.tok .over{position:absolute;left:0;top:0;clip-path:inset(-.2em calc((1 - var(--fill)) * 100%) -.2em -.2em)}
.side{position:absolute;left:100px;right:100px;text-align:center;font-weight:700;font-size:44px;opacity:.6;-webkit-text-stroke:.16em var(--outline);paint-order:stroke fill}
.prev{top:140px}
.next{bottom:140px}
.progress{position:absolute;left:56px;right:56px;bottom:64px;height:14px;border-radius:7px;background:rgba(0,0,0,.28)}
.progress>div{height:100%;border-radius:7px;background:var(--fg);box-shadow:0 0 0 3px var(--outline)}
.time{position:absolute;right:56px;bottom:20px;font-size:26px;font-weight:700;-webkit-text-stroke:.2em var(--outline);paint-order:stroke fill}
.sheet{display:grid;grid-template-columns:960px 960px;grid-template-rows:540px 540px;width:1920px;height:1080px}
.cell{position:relative;width:960px;height:540px;overflow:hidden}
.cell .scene{transform:scale(.5);transform-origin:0 0}
.cell .label{position:absolute;left:14px;bottom:14px;z-index:5;padding:6px 14px;border-radius:8px;background:#000;color:#fff;font:700 22px/1 'Montserrat',sans-serif}
`

export function fontFaceCss(
  fontDir = fileURLToPath(new URL('../node_modules/@fontsource/montserrat/files/', import.meta.url)),
) {
  return [300, 700, 800, 900]
    .map((w) => {
      const url = pathToFileURL(`${fontDir}montserrat-latin-${w}-normal.woff2`).href
      return `@font-face{font-family:'Montserrat';font-weight:${w};src:url('${url}') format('woff2')}`
    })
    .join('\n')
}

export function pageHtml(body, { fonts = fontFaceCss() } = {}) {
  return `<!DOCTYPE html><html><head><meta charset="utf-8"><style>${fonts}\n${SCENE_CSS}</style></head><body>${body}</body></html>`
}

export function sheetHtml(frames) {
  const cells = frames.map(({ frame, label }) => `<div class="cell"><div class="label">${escapeHtml(label)}</div>${sceneHtml(frame)}</div>`)
  return `<div class="sheet">${cells.join('')}</div>`
}
