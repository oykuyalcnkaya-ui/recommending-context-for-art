// One interface, two engines:
//   live    -> the FastAPI backend (FINAL model + graph-motif feedback Session), see demo/backend
//   offline -> the small client-side port in recommender.js (used when no backend is running,
//              e.g. in the published preview)
// Both return the same shapes: { cards, state } where state is the normalised user model below.
import { initialUser, recommend, applyFeedback, uEff, lambdaN, movementOf } from './recommender'

// dev server: /api is proxied to the backend (vite.config.js); a built copy is served by the backend (same address).
export const API = import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? '/api' : '')   // built copy: served by the backend itself

async function call(path, opts = {}) {
  const r = await fetch(API + path, { headers: { 'Content-Type': 'application/json' }, ...opts })
  if (!r.ok) throw new Error(`${path}: ${r.status} ${await r.text()}`)
  return r.json()
}

function liveState(s) {
  return {
    u0: s.u0, uGlobal: s.u_global, uEff: s.u_eff, movement: s.movement, local: s.local, lam: s.lam,
    n: s.n, nFeedback: s.n_feedback, pType: s.p_type, motifs: s.motifs, history: s.history, log: s.log,
    progress: s.progress, seenContexts: s.seen_contexts, visited: s.visited, next: s.next,
  }
}

function liveEngine() {
  let sid = null
  let answers = null
  // The server keeps demo sessions in memory, so a restart (redeploy, or the free plan waking up) forgets them.
  // Then start a new session with the same onboarding answers and carry on (what was learned so far is lost).
  const lost = (e) => /: 404 .*Unknown session/.test(String(e?.message))
  const renew = async () => { sid = (await call('/onboard', { method: 'POST', body: JSON.stringify(answers ?? {}) })).session_id }
  const withSession = async (fn) => { try { return await fn() } catch (e) { if (!lost(e)) throw e; await renew(); return fn() } }
  return {
    mode: 'live',
    async artworks() { return (await call('/artworks')).artworks },
    graph: (art) => call(`/graph?artwork=${art.qid}`),
    collection: () => call('/collection'),
    favorites: (qids) => (qids.length ? call(`/favorites/suggest?q=${qids.join(',')}`) : Promise.resolve({ artist: [], movement: [], history: [] })),
    async onboard(a) {
      answers = a ?? null
      const r = await call('/onboard', { method: 'POST', body: JSON.stringify(answers ?? {}) })
      sid = r.session_id
      return liveState(r.state)
    },
    async recommend(art) {
      const r = await withSession(() => call(`/recommend?session_id=${sid}&artwork=${art.qid}`))
      return { cards: r.cards, state: liveState(r.state) }
    },
    async more(art) {
      const r = await withSession(() => call('/more', { method: 'POST', body: JSON.stringify({ session_id: sid, artwork: art.qid }) }))
      return { cards: r.cards, state: liveState(r.state) }
    },
    async feedback(art, card, kind) {
      const r = await withSession(() => call('/feedback', { method: 'POST', body: JSON.stringify({ session_id: sid, artwork: art.qid, row: card.row, event: kind }) }))
      return { cards: r.cards, state: liveState(r.state) }
    },
  }
}

function offlineEngine(data) {
  let user = null
  const state = (art) => ({
    u0: user.u0, uGlobal: user.uGlobal, uEff: uEff(user, art), movement: movementOf(art),
    local: user.delta[movementOf(art)] ?? 0, lam: lambdaN(user.n), n: user.n, nFeedback: user.n,
    pType: user.pType, motifs: [], history: user.history, log: user.log,
    progress: Object.fromEntries(data.artworks.map((a) => [a.qid, { shown: a.cards.filter((c) => user.seen.includes(c.code)).length, total: a.cards.length }])),
    seenContexts: Object.fromEntries(data.artworks.map((a) => [a.qid, a.cards.filter((c) => user.seen.includes(c.code)).map((c) => c.context_qid)])),
  })
  const cards = (art) => recommend(art, user).map((c) => ({ ...c, wiki: wiki(c.context_qid), lang: 'en', why: { ...c.why, taste: 0, motif: 0, repeat: -c.why.penalty } }))
  const wiki = (q) => `https://www.wikidata.org/wiki/Special:GoToLinkedPage/enwiki/${q}`
  const arts = data.artworks.map((a) => ({ ...a, wiki: wiki(a.qid), local: true, curated: true, total: a.cards.length, movement: movementOf(a) }))
  return {
    mode: 'offline',
    async artworks() { return arts },
    async graph() { return offlineGraph(data) },
    async collection() { return offlineCollection(data) },
    async onboard(answers) {
      user = initialUser(answers ?? { q1: 1, q2: 0, q3: 1 })
      return state(data.artworks[0])
    },
    async recommend(art) { return { cards: cards(art), state: state(art) } },
    favorites: async () => ({ artist: [], movement: [], history: [] }),
    async feedback(art, card, kind) {
      user = applyFeedback(user, art, card, kind)
      return { cards: cards(art), state: state(art) }
    },
  }
}

// Is the backend there? Returns { ok, reason, info }.
export async function probe(timeoutMs = 6000) {
  try {
    const ctl = new AbortController()
    const t = setTimeout(() => ctl.abort(), timeoutMs)
    const r = await fetch(API + '/health', { signal: ctl.signal })
    clearTimeout(t)
    if (r.status === 502 || r.status === 503 || r.status === 504) return { ok: false, reason: 'The backend is not running, or not on port 8000.' }
    if (!r.ok) return { ok: false, reason: `The server returned error ${r.status} (${API}/health).` }
    const info = await r.json().catch(() => null)
    if (!info?.ok) return { ok: false, reason: `${API}/health did not answer as expected. Is another program using port 8000?` }
    return { ok: true, info }
  } catch (e) {
    return { ok: false, reason: e.name === 'AbortError' ? `${API} did not answer in time.` : `Could not connect to ${API} (the server may not be running).` }
  }
}

export async function createEngine(data) {
  const p = await probe()
  if (p.ok) return Object.assign(liveEngine(), { info: p.info })
  return Object.assign(offlineEngine(data), { reason: p.reason })
}
