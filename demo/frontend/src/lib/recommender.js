// Client-side port of the scoring rules agreed in the project (cells H/J/K), used with mock data
// until the FastAPI backend exists. Formulas: see project notes "cold-start formulas".
//   u0        = clip(0.45 q1 + 0.25 (1 + 2 q2) + 0.30 q3, 1, 3)
//   lambda(n) = max(0.15, 0.85 e^{-0.25 n})
//   S_depth   = exp(-(L - u_eff)^2 / (2 * 0.65^2))
//   Score     = [lambda * S_prior + (1 - lambda) * S_depth] * exp(p_type) - gamma_div * I[type shown]

export const clip = (x, lo, hi) => Math.min(hi, Math.max(lo, x))
export const lambdaN = (n) => Math.max(0.15, 0.85 * Math.exp(-0.25 * n))
export const sDepth = (L, u) => Math.exp(-((L - u) ** 2) / (2 * 0.65 ** 2))
export const GAMMA_DIV = 0.15

export function initialUser({ q1, q2, q3 }) {
  const u0 = clip(0.45 * q1 + 0.25 * (1 + 2 * q2) + 0.3 * q3, 1, 3)
  return { u0, uGlobal: u0, delta: {}, pType: {}, n: 0, seen: [], history: [{ n: 0, u: u0 }], log: [] }
}

export const movementOf = (art) => art.cards?.find((c) => c.type === 'ArtMovement')?.label ?? art.movement ?? 'unknown'
export const uEff = (user, art) => clip(user.uGlobal + (user.delta[movementOf(art)] ?? 0), 1, 3)

export function scoreCard(card, user, art, shownTypes = new Set()) {
  const lam = lambdaN(user.n)
  const u = uEff(user, art)
  const depth = sDepth(card.layer, u)
  const base = lam * card.prior + (1 - lam) * depth
  const pref = Math.exp(user.pType[card.type] ?? 0)
  const penalty = shownTypes.has(card.type) ? GAMMA_DIV : 0
  return { score: base * pref - penalty, prior: card.prior, depth, lam, u, pref, penalty }
}

// Greedy MMR over the cards this user has not seen yet.
export function recommend(art, user) {
  const left = art.cards.filter((c) => !user.seen.includes(c.code))
  const shown = new Set(art.cards.filter((c) => user.seen.includes(c.code)).map((c) => c.type))
  const out = []
  while (left.length) {
    let best = -1, bestS = null
    left.forEach((c, i) => {
      const s = scoreCard(c, user, art, shown)
      if (!bestS || s.score > bestS.score) { best = i; bestS = s }
    })
    const [c] = left.splice(best, 1)
    out.push({ ...c, why: bestS })
    shown.add(c.type)
  }
  return out
}

// Feedback options shown on each card.
export const FEEDBACK = {
  just_right:  { tr: 'Good fit',      key: 'ArrowRight' },
  deep_dive:   { tr: 'More detail',   key: 'ArrowUp' },
  too_basic:   { tr: 'Too basic',     key: '1' },
  need_basics: { tr: 'Basics first',  key: '2' },
  pass:        { tr: 'Not interested',          key: 'ArrowLeft' },
  skip_artwork:{ tr: 'Artwork skipped', key: 'n' },
}

// ---------------------------------------------------------------------------------------------
// STUB: the feedback update rule is still being decided (options A/B/C in the feedback design doc).
// This follows option B (depth + per-type preference) so the demo moves visibly. Replace this one
// function, or have it call POST /feedback, once the design is chosen.
// ---------------------------------------------------------------------------------------------
const ETA_GLOBAL = 0.05, ETA_LOCAL = 0.35
const TARGET = { just_right: (L) => L, deep_dive: (L) => L + 0.5, too_basic: (L) => L + 1, need_basics: (L) => L - 1 }
const P_TYPE = { deep_dive: 0.3, pass: -0.2 }

export function applyFeedback(user, art, card, kind) {
  const m = movementOf(art)
  const u = uEff(user, art)
  const delta = { ...user.delta }
  let uGlobal = user.uGlobal
  if (TARGET[kind]) {
    const t = clip(TARGET[kind](card.layer), 1, 3)
    uGlobal = clip(uGlobal + ETA_GLOBAL * (t - u), 1, 3)
    delta[m] = (delta[m] ?? 0) + ETA_LOCAL * (t - u)
  }
  const pType = { ...user.pType }
  if (P_TYPE[kind]) pType[card.type] = clip((pType[card.type] ?? 0) + P_TYPE[kind], -1, 1)
  const n = user.n + 1
  const next = { ...user, uGlobal, delta, pType, n, seen: [...user.seen, card.code] }
  const uAfter = uEff(next, art)
  return {
    ...next,
    history: [...user.history, { n, u: uAfter }],
    log: [{ n, card: card.label, type: card.type, layer: card.layer, kind, before: u, after: uAfter }, ...user.log].slice(0, 30),
  }
}

// Next artwork to suggest: the one with the most cards left, preferring a different movement.
export function nextArtwork(data, progress, idx) {
  const cur = movementOf(data.artworks[idx])
  let best = (idx + 1) % data.artworks.length, bestS = -Infinity
  data.artworks.forEach((a, i) => {
    if (i === idx) return
    const p = progress?.[a.qid] ?? { shown: 0, total: 1 }
    const s = (p.total - p.shown) / Math.max(1, p.total) + (movementOf(a) !== cur ? 0.2 : 0) - i * 0.001
    if (s > bestS) { bestS = s; best = i }
  })
  return best
}
