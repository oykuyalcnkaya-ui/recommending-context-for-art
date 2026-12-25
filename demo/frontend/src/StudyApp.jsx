import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import data from './data/mock.json'
import Onboarding from './components/Onboarding'
import ArtworkPage from './components/ArtworkPage'
import { probe, API } from './lib/engine'
import { studyEngine, savedPid } from './lib/study'

// Real-user study: intro (consent + nickname) -> 3 questions -> 10 artworks -> optional rating -> thanks.
// No gallery, graph or user panel, and no "why" explanations, so both groups see exactly the same app.
export default function StudyApp() {
  const [server, setServer] = useState(null)
  const [artworks, setArtworks] = useState(null)
  const [engine, setEngine] = useState(null)
  const [phase, setPhase] = useState('intro')         // intro | onboarding | task | finish | done
  const [state, setState] = useState(null)
  const [cur, setCur] = useState(null)
  const [cards, setCards] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const req = useRef(0)

  useEffect(() => {
    let stop = false
    const tick = async () => {
      const p = await probe(8000)
      if (stop) return
      setServer(p)
      if (!p.ok) { setTimeout(tick, 4000); return }
      fetch(API + '/artworks').then((r) => r.json()).then((d) => !stop && setArtworks(d.artworks))
    }
    tick()
    return () => { stop = true }
  }, [])

  const byQid = useMemo(() => Object.fromEntries((artworks ?? []).map((a) => [a.qid, a])), [artworks])
  const art = byQid[cur]

  useEffect(() => {
    if (phase !== 'task' || !engine || !art) return
    const id = ++req.current
    setBusy(true)
    engine.recommend(art).then((r) => { if (id === req.current) { setCards(r.cards); setState(r.state); setError(null) } })
      .catch((e) => setError(e.message)).finally(() => id === req.current && setBusy(false))
  }, [phase, engine, art])

  const onFeedback = useCallback((card, kind) => {
    if (busy) return
    setCards((cs) => cs.filter((c) => c.code !== card.code))
    setBusy(true)
    const id = ++req.current
    engine.feedback(art, card, kind).then((r) => { if (id === req.current) { setCards(r.cards); setState(r.state); setError(null) } })
      .catch((e) => setError(e.message)).finally(() => id === req.current && setBusy(false))
  }, [engine, art, busy])

  const study = state?.study
  const progress = state?.progress?.[cur] ?? { shown: 0, total: art?.total ?? 5 }
  const onSkip = () => {
    if (busy) return
    if (progress.shown < progress.total) engine.skip(art).catch(() => {})
    if (study && study.index >= study.total) { setPhase('finish'); return }
    if (state?.next?.qid) setCur(state.next.qid)
  }
  useEffect(() => { window.scrollTo(0, 0) }, [cur, phase])

  if (!server?.ok || !artworks)
    return (
      <Shell>
        <p className="text-mute">{server && !server.ok ? 'Waking up the server, this can take a minute…' : 'Loading…'}</p>
      </Shell>
    )

  if (phase === 'intro')
    return (
      <Intro
        saved={savedPid()}
        onStart={(nick) => { setEngine(studyEngine(nick)); setPhase('onboarding') }}
        onResume={(s) => { const e = studyEngine(s.nickname, s); setEngine(e); setCur(s.current ?? s.start); setState({}); setPhase('task') }}
      />
    )
  if (phase === 'onboarding')
    return (
      <div className="h-full overflow-y-auto">
        <Onboarding data={data} engine={engine} study={{ total: 10 }} onDone={(s) => { setState(s); setCur(engine.start); setPhase('task') }} />
      </div>
    )
  if (phase === 'finish') return <Finish engine={engine} onDone={() => setPhase('done')} />
  if (phase === 'done')
    return (
      <Shell>
        <h1 className="font-display text-4xl font-semibold">Thank you!</h1>
        <p className="mt-3 text-mute">Your answers are saved. You can close this tab now.</p>
        <p className="mt-6 text-xs text-mute">Your participant code: <span className="font-mono text-ivory">{engine.pid}</span></p>
      </Shell>
    )

  if (!art) return <Shell><p className="text-mute">Loading…</p></Shell>
  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-3 border-b border-line px-4 py-3 sm:px-8">
        <span className="font-display text-xl font-semibold sm:text-2xl">ArtContext</span>
        {study && (
          <div className="ml-auto flex items-center gap-3 text-sm text-mute">
            <span className="hidden sm:inline">Artwork {study.index} / {study.total}</span>
            <div className="flex gap-1">
              {Array.from({ length: study.total }, (_, i) => (
                <span key={i} className={`h-1.5 w-4 rounded-full ${i < study.index ? 'bg-ivory' : 'bg-line'}`} />
              ))}
            </div>
          </div>
        )}
      </header>
      {error && <div className="bg-[#e9866a]/15 px-6 py-2 text-sm text-[#e9866a]">Connection problem, please try again: {error}</div>}
      <main className="flex min-h-0 min-w-0 flex-1 flex-col overflow-x-hidden overflow-y-auto lg:overflow-hidden">
        <ArtworkPage art={art} cards={cards} progress={progress} busy={busy} onFeedback={onFeedback}
          next={byQid[state?.next?.qid]} nextReason={state?.next?.reason} onSkip={onSkip} study={study ?? { index: 1, total: 10 }}
          onWiki={(a, c) => engine.wiki(a, c).catch(() => {})} />
      </main>
    </div>
  )
}

function Shell({ children }) {
  return <div className="grid h-full place-items-center px-6"><div className="w-full max-w-md text-center">{children}</div></div>
}

function Intro({ saved, onStart, onResume }) {
  const [nick, setNick] = useState('')
  const [ok, setOk] = useState(false)
  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto flex min-h-full max-w-lg flex-col justify-center px-6 py-10">
        <h1 className="font-display text-5xl leading-[1.05] font-semibold">ArtContext</h1>
        <p className="mt-2 text-lg text-ivory/80">Context recommendations for understanding art</p>
        <div className="mt-6 space-y-3 text-[15px] leading-relaxed text-mute">
          <p>This short study is part of a course project for VBA343E Recommender Systems. It takes about <b className="text-ivory">10 minutes</b>.</p>
          <p>First there are 3 short questions, then you will see <b className="text-ivory">10 paintings</b>. Each painting comes with a few context cards (the painter, the movement, history, technique…). Swipe each card or rate it with the buttons: <i>Good fit</i>, <i>More detail</i>, <i>Not interested</i>, <i>Too basic</i>, <i>Basics first</i>. If you get bored, you can move on to the next painting before finishing its cards.</p>
          <p>No name, email or login is needed. Only your answers and which card you rated when are saved, anonymously under a random code, and used only for this course project. You can stop at any time.</p>
        </div>
        <label className="mt-6 block text-sm text-mute">Nickname (optional, don't use your real name)
          <input value={nick} onChange={(e) => setNick(e.target.value)} maxLength={40} placeholder="e.g. blue-cat"
            className="mt-1.5 w-full rounded-2xl border border-line bg-wall-2 px-4 py-3 text-ivory outline-none focus:border-mute" />
        </label>
        <label className="mt-4 flex items-start gap-3 text-sm text-ivory/90">
          <input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} className="mt-1 h-4 w-4 accent-[#8cc084]" />
          I am 18 or older, I have read the information above, and I agree to take part.
        </label>
        <button disabled={!ok} onClick={() => onStart(nick.trim() || null)} className="mt-6 rounded-full bg-ivory px-6 py-3 font-medium text-wall disabled:opacity-30">Start</button>
        {saved?.pid && saved?.start && (
          <button onClick={() => onResume(saved)} className="mt-3 text-sm text-mute underline decoration-line underline-offset-4 hover:text-ivory">
            Continue where you left off
          </button>
        )}
      </div>
    </div>
  )
}

function Finish({ engine, onDone }) {
  const [u, setU] = useState(null)
  const [comment, setComment] = useState('')
  const [sending, setSending] = useState(false)
  const [err, setErr] = useState(null)
  const send = () => {
    setSending(true)
    engine.finish(u, comment).then(onDone).catch((e) => { setErr(e.message); setSending(false) })
  }
  return (
    <Shell>
      <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="text-left">
        <p className="text-sm text-mute">Last step (optional)</p>
        <h1 className="mt-1 font-display text-3xl">How useful were the cards?</h1>
        <div className="mt-6 grid grid-cols-5 gap-2">
          {[1, 2, 3, 4, 5].map((v) => (
            <button key={v} onClick={() => setU(v)} className={`rounded-2xl border py-4 text-lg font-medium ${u === v ? 'border-ivory bg-ivory text-wall' : 'border-line bg-wall-2 hover:border-mute'}`}>{v}</button>
          ))}
        </div>
        <div className="mt-2 flex justify-between text-xs text-mute"><span>Not useful at all</span><span>Very useful</span></div>
        <label className="mt-6 block text-sm text-mute">Any comments? (optional)
          <textarea value={comment} onChange={(e) => setComment(e.target.value)} rows={3} maxLength={2000}
            className="mt-1.5 w-full rounded-2xl border border-line bg-wall-2 px-4 py-3 text-ivory outline-none focus:border-mute" />
        </label>
        {err && <p className="mt-3 text-sm text-[#e9866a]">Could not send, please try again. ({err})</p>}
        <button disabled={sending} onClick={send} className="mt-6 w-full rounded-full bg-ivory px-6 py-3 font-medium text-wall disabled:opacity-40">{sending ? 'Sending…' : 'Finish'}</button>
      </motion.div>
    </Shell>
  )
}
