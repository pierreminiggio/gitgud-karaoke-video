export function planFrames(duration, fps) {
  return {
    fps,
    frameCount: Math.ceil(duration * fps - 1e-9),
    timeOf: (index) => index / fps,
  }
}

// 1-based, because ffmpeg's image2 demuxer starts at 1 by default.
export function frameFileName(index) {
  return `frame-${String(index + 1).padStart(6, '0')}.jpg`
}

// Contiguous [start, end) ranges, sizes differing by at most 1, never empty.
export function splitRanges(count, parts) {
  const n = Math.min(parts, count)
  const base = Math.floor(count / n)
  const extra = count % n
  const ranges = []
  let start = 0
  for (let i = 0; i < n; i++) {
    const end = start + base + (i < extra ? 1 : 0)
    ranges.push({ start, end })
    start = end
  }
  return ranges
}

export function parseDuration(ffprobeOutput) {
  const value = Number.parseFloat(ffprobeOutput.trim())
  if (!Number.isFinite(value) || value <= 0) {
    throw new Error(`Could not read audio duration from ffprobe output: "${ffprobeOutput.trim()}"`)
  }
  return value
}

export function ffmpegArgs({ fps, framesDir, audio, output, duration }) {
  return [
    '-y',
    '-framerate', String(fps),
    '-i', `${framesDir}/frame-%06d.jpg`,
    '-i', audio,
    '-c:v', 'libx264',
    '-preset', 'medium',
    '-crf', '18',
    '-pix_fmt', 'yuv420p',
    '-c:a', 'aac',
    '-b:a', '192k',
    '-t', duration.toFixed(3),
    '-movflags', '+faststart',
    output,
  ]
}
