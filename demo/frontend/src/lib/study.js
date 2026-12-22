// Real-user study mode (A/B test, feedback ON vs OFF). The server picks the group; the app looks the same
// for both. Turned on by building with VITE_STUDY=1 (the deployed version) or by opening the app with ?study=1.
// ?demo=1 always opens the normal demo.
import { API } from './engine'

const params = new URLSearchParams(location.search)
export const IS_STUDY = !params.has('demo') && (params.has('study') || import.meta.env.VITE_STUDY === '1')
const KEY = 'baglam_study_pid'

async function call(path, opts = {}) {
  const r = await fetch(API + path, { headers: { 'Content-Type': 'application/json' }, ...opts })
  if (!r.ok) throw new Error(`${path}: ${r.status} ${await r.text()}`)
  return r.json()
}
const post = (path, body) => call(path, { method: 'POST', body: JSON.stringify(body) })

const studyState = (s) => ({
  u0: s.u0, uGlobal: s.u_global, uEff: s.u_eff, n: s.n, progress: s.progress, visited: s.visited,
  next: s.next, study: s.study, log: [], history: s.history,
})

export function savedPid() {
  try { return JSON.parse(localStorage.getItem(KEY) ?? 'null') } catch { return null }
}

// Same interface as the live engine (onboard / recommend / feedback) plus skip and finish.
export function studyEngine(nickname, resume = null) {
  let pid = resume?.pid ?? null
  let started = null            // React StrictMode runs effects twice in dev: start only once
  let shownAt = Date.now()
  const remember = (extra = {}) => localStorage.setItem(KEY, JSON.stringify({ pid, nickname, ...extra }))
  const withCards = (r) => { shownAt = Date.now(); return { cards: r.cards, state: studyState(r.state) } }
  return {
    mode: 'live',
    get pid() { return pid },
    start: resume?.start ?? null,
    async artworks() { return (await call('/artworks')).artworks },
    async onboard(answers) {
      const force = new URLSearchParams(location.search).get('group')   // tests only: ?group=on or ?group=off
      started ??= post('/study/start', { nickname, ...(answers ?? {}), ...(force === 'on' || force === 'off' ? { force_group: force } : {}) }).then((r) => {
        pid = r.pid
        this.start = r.start
        remember({ start: r.start })
        return studyState(r.state)
      })
      return started
    },
    async recommend(art) {
      remember({ start: this.start, current: art.qid })
      return withCards(await call(`/study/recommend?pid=${pid}&artwork=${art.qid}`))
    },
    async feedback(art, card, kind) {
      const ms = Date.now() - shownAt
      return withCards(await post('/study/feedback', { pid, artwork: art.qid, row: card.row, event: kind, ms }))
    },
    skip: (art) => post('/study/skip', { pid, artwork: art.qid }),
    wiki: (art, card) => post('/study/wiki', { pid, artwork: art.qid, row: card?.row ?? null }),
    async finish(usefulness, comment) {
      const r = await post('/study/finish', { pid, usefulness, comment })
      localStorage.removeItem(KEY)
      return r
    },
  }
}
