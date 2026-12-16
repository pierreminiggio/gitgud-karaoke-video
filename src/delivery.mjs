export const DELIVERIES = ['normal', 'snappy', 'vibrato', 'whisper', 'yell']
export const VIBRATO_HZ = 6

const LOOKS = {
  normal: { size: 1, weight: 800, letterSpacing: 0 },
  snappy: { size: 1.05, weight: 800, letterSpacing: 0 },
  vibrato: { size: 1.1, weight: 700, letterSpacing: 0 },
  whisper: { size: 0.55, weight: 300, letterSpacing: 0.12 },
  yell: { size: 1.7, weight: 900, letterSpacing: -0.02 },
}

export function deliveryLook(delivery) {
  return LOOKS[delivery] ?? LOOKS.normal
}

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v))
const lerp = (a, b, p) => a + (b - a) * p
const TAU = Math.PI * 2

function easeOutBack(p) {
  const c1 = 1.70158
  const c3 = c1 + 1
  return 1 + c3 * Math.pow(p - 1, 3) + c1 * Math.pow(p - 1, 2)
}

const REST = { visible: true, pop: 1, opacity: 1, tx: 0, ty: 0, rot: 0 }

const STYLES = {
  normal(age) {
    const p = clamp(age / 0.18, 0, 1)
    return { ...REST, pop: 0.6 + 0.4 * easeOutBack(p), opacity: clamp(age / 0.08, 0, 1) }
  },

  // Fast, stepped hop: drops in from below with an overshoot, then settles.
  snappy(age) {
    const hop = 0.09
    const settle = 0.12
    if (age < hop) {
      const q = Math.ceil((age / hop) * 3) / 3
      return { ...REST, pop: lerp(0.4, 1.35, q), ty: lerp(80, -20, q) }
    }
    if (age < hop + settle) {
      const p = (age - hop) / settle
      return { ...REST, pop: lerp(1.35, 1, p), ty: lerp(-20, 0, p) }
    }
    return { ...REST }
  },

  // Eases in, then wobbles at the measured vibrato rate and depth (defaults if not measured).
  vibrato(age, wobble) {
    const env = clamp((age - 0.1) / 0.3, 0, 1)
    const phase = TAU * (wobble?.hz ?? VIBRATO_HZ) * age
    const strength = wobble ? clamp(wobble.depth / 0.25, 0.6, 1.6) : 1
    return {
      ...REST,
      pop: 0.9 + 0.1 * clamp(age / 0.2, 0, 1),
      opacity: clamp(age / 0.2, 0, 1),
      tx: 3 * strength * env * Math.sin(phase + Math.PI / 3),
      ty: 12 * strength * env * Math.sin(phase),
      rot: 3.5 * strength * env * Math.sin(phase + Math.PI / 2),
    }
  },

  // Small, translucent, drifts up gently.
  whisper(age) {
    const p = clamp(age / 0.35, 0, 1)
    return { ...REST, opacity: 0.75 * p, ty: 14 * (1 - p) }
  },

  // Slams in huge, then shakes fast.
  yell(age) {
    const pop = age < 0.12 ? lerp(2.6, 1, age / 0.12) : 1
    return {
      ...REST,
      pop,
      opacity: clamp(age / 0.03, 0, 1),
      tx: 7 * Math.sin(TAU * 28 * age) + 3 * Math.sin(TAU * 17 * age + 1),
      ty: 6 * Math.sin(TAU * 23 * age + 2),
      rot: 2.2 * Math.sin(TAU * 19 * age),
    }
  },
}

export function wordStyle(delivery, age, wobble = null) {
  if (age < 0) return { visible: false, pop: 1, opacity: 1, tx: 0, ty: 0, rot: 0 }
  return (STYLES[delivery] ?? STYLES.normal)(age, wobble)
}
