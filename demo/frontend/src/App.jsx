import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import data from './data/mock.json'
import Onboarding from './components/Onboarding'
import Gallery from './components/Gallery'
import ArtworkPage from './components/ArtworkPage'
import GraphView from './components/GraphView'
import UserPanel from './components/UserPanel'
import { nextArtwork } from './lib/recommender'
import { createEngine, probe } from './lib/engine'
import { useFavorites } from './lib/favorites'

// Plain state routing: onboarding -> gallery / artwork / graph.
// All artworks, recommendations and user-model updates go through `engine`
// (live: FastAPI with the FINAL model over all 1,112 artworks; offline fallback: the 9 survey artworks).
export default function App() {
  const [engine, setEngine] = useState(null)
  const [artworks, setArtworks] = useState(null)
  const [state, setState] = useState(null)
  const [cards, setCards] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [skips, setSkips] = useState([])
  const [view, setView] = useState('artwork')
  const [cur, setCur] = useState(null)
  const [favs, toggleFav] = useFavorites()
  const [chosen, setChosen] = useState(false)   // false until the person opens an artwork (the app starts on the gallery)
  const [panel, setPanel] = useState(false)
  const req = useRef(0)
  const [server, setServer] = useState(null)      // latest /health answer (live) or probe result (offline)

  useEffect(() => {
    createEngine(data).then(async (e) => {
      const list = await e.artworks()
      setArtworks(list); setCur(list[0].qid); setEngine(e)
    })
  }, [])

  // Keep checking the backend: offline -> tell the user when it comes up; live -> metadata download progress.
  useEffect(() => {
    if (!engine) return
    let stop = false
    const tick = async () => {
      const p = await probe(4000)
      if (stop) return
      setServer(p)
      const again = engine.mode === 'offline' ? !p.ok : p.info?.metadata?.fetching
      if (again) setTimeout(tick, 5000)
    }
    tick()
    return () => { stop = true }
  }, [engine])

  const byQid = useMemo(() => Object.fromEntries((artworks ?? []).map((a) => [a.qid, a])), [artworks])
  const art = byQid[cur]
  const idx = artworks ? artworks.findIndex((a) => a.qid === cur) : 0

  // (Re)load the ranked cards whenever the artwork changes.
  const started = state !== null
  useEffect(() => {
    if (!engine || !started || !art || !chosen) return
    const id = ++req.current
    setBusy(true)
    engine.recommend(art).then((r) => { if (id === req.current) { setCards(r.cards); setState(r.state); setError(null) } })
      .catch((e) => setError(e.message)).finally(() => id === req.current && setBusy(false))
  }, [engine, started, art, chosen])

  const onFeedback = useCallback((card, kind) => {
    if (busy) return
    setCards((cs) => cs.filter((c) => c.code !== card.code))   // optimistic: the card flies away at once
    setBusy(true)
    const id = ++req.current
    engine.feedback(art, card, kind).then((r) => { if (id === req.current) { setCards(r.cards); setState(r.state); setError(null) } })
      .catch((e) => setError(e.message)).finally(() => id === req.current && setBusy(false))
  }, [engine, art, busy])

  const onMore = useCallback(() => {
    if (busy || !engine.more) return
    setBusy(true)
    const id = ++req.current
    engine.more(art).then((r) => { if (id === req.current) { setCards(r.cards); setState(r.state); setError(null) } })
      .catch((e) => setError(e.message)).finally(() => id === req.current && setBusy(false))
  }, [engine, art, busy])

  const progressOf = (a) => state?.progress?.[a.qid] ?? { shown: 0, total: a.total ?? 5 }
  const next = !state || !art ? null
    : state.next ? { art: byQid[state.next.qid], reason: state.next.reason }
    : { art: artworks[nextArtwork(data, state.progress, idx)], reason: null }
  const go = (qid) => { setCur(qid); setChosen(true) }
  // Artwork or Graph tab before any artwork was picked: a random artwork that has a free image.
  const openView = (k) => {
    if (k !== 'gallery' && !chosen) {
      const pool = artworks.filter((a) => a.image || a.local)
      go(pool[Math.floor(Math.random() * pool.length)].qid)
    }
    setView(k)
  }
  const onSkip = () => {
    const p = progressOf(art)
    if (p.shown < p.total) setSkips((s) => [{ n: `skip-${s.length}`, card: art.title, type: null, kind: 'skip_artwork', before: state.uEff, after: state.uEff }, ...s])
    if (next?.art) go(next.art.qid)
  }
  const step = (d) => go(artworks[(idx + d + artworks.length) % artworks.length].qid)

  useEffect(() => { window.scrollTo(0, 0) }, [view, cur])

  const banner = <ServerBanner engine={engine} server={server} />
  if (!engine || !art) return <div className="grid h-full place-items-center text-mute">Checking the server…</div>
  if (!state) return <div className="flex h-full flex-col">{banner}<div className="min-h-0 flex-1 overflow-y-auto"><Onboarding data={data} engine={engine} onDone={(u) => { setState(u); setView('gallery') }} /></div></div>

  const log = [...skips, ...state.log].slice(0, 30)
  const nav = [['gallery', 'Gallery'], ['artwork', 'Artwork'], ['graph', 'Graph']]
  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-2 border-b border-line px-4 py-3 sm:gap-4 sm:px-8">
        <span className="font-display text-xl font-semibold sm:text-2xl">ArtContext</span>
        <nav className="flex gap-1 rounded-full bg-wall-2 p-1 text-sm">
          {nav.map(([k, t]) => (
            <button key={k} onClick={() => openView(k)} className={`rounded-full px-3 py-1.5 sm:px-4 ${view === k ? 'bg-ivory text-wall' : 'text-mute hover:text-ivory'}`}>{t}</button>
          ))}
        </nav>
        <span title={engine.mode === 'live' ? 'Recommendations come from the final model on the FastAPI server' : 'No server found: using the simple in-browser model and the 9 survey artworks'}
          className={`hidden items-center gap-1.5 rounded-full px-3 py-1 text-xs md:inline-flex ${engine.mode === 'live' ? 'bg-[#8cc084]/15 text-[#8cc084]' : 'bg-wall-2 text-mute'}`}>
          <span className={`h-1.5 w-1.5 rounded-full ${engine.mode === 'live' ? 'bg-[#8cc084]' : 'bg-mute'}`} />
          {engine.mode === 'live' ? `Live model · ${artworks.length} artworks` : 'Offline demo · 9 artworks'}
        </span>
        {view !== 'gallery' && chosen && (
          <div className="ml-auto hidden items-center gap-2 text-sm sm:flex">
            <button onClick={() => step(-1)} className="rounded-full px-3 py-1.5 text-mute hover:text-ivory" aria-label="Previous artwork">←</button>
            <span className="text-mute">{idx + 1} / {artworks.length}</span>
            <button onClick={() => step(1)} className="rounded-full px-3 py-1.5 text-mute hover:text-ivory" aria-label="Next artwork">→</button>
          </div>
        )}
        <button onClick={() => setPanel(!panel)} className="ml-auto rounded-full border border-line px-3 py-1.5 text-sm lg:hidden">My level</button>
      </header>
      {banner}
      {error && <div className="bg-[#e9866a]/15 px-6 py-2 text-sm text-[#e9866a]">Server error: {error}</div>}

      <div className="flex min-h-0 flex-1">
        <main className="flex min-h-0 min-w-0 flex-1 flex-col overflow-x-hidden overflow-y-auto lg:overflow-hidden">
          {view === 'gallery' && <Gallery artworks={artworks} progress={state.progress} visited={state.visited} current={chosen ? cur : null} engine={engine} favs={favs} onFav={toggleFav} onPick={(q) => { go(q); setView('artwork') }} />}
          {view === 'artwork' && <ArtworkPage art={art} cards={cards} progress={progressOf(art)} busy={busy} onFeedback={onFeedback} next={next?.art} nextReason={next?.reason} onSkip={onSkip} onGraph={() => setView('graph')} fav={favs.includes(art.qid)} onFav={toggleFav} onMore={engine.more ? onMore : null} />}
          {view === 'graph' && <GraphView engine={engine} art={art} byQid={byQid} seenContexts={state.seenContexts} cards={cards} visited={state.visited} onPick={go} onOpen={(q) => { go(q); setView('artwork') }} onBack={() => setView('artwork')} />}
        </main>
        <div className={`${panel ? 'fixed inset-y-0 right-0 z-50 flex w-[320px] bg-wall shadow-2xl' : 'hidden'} lg:static lg:flex lg:w-[320px] lg:shadow-none`}>
          <UserPanel state={state} log={log} live={engine.mode === 'live'} showMovement={view !== 'gallery'} />
          {panel && <button onClick={() => setPanel(false)} className="absolute top-3 right-3 text-mute lg:hidden" aria-label="Close">✕</button>}
        </div>
      </div>
    </div>
  )
}

// Says plainly which mode the app is in and why, so "only 9 artworks" is never a silent fallback.
function ServerBanner({ engine, server }) {
  if (!engine) return null
  if (engine.mode === 'offline') {
    const up = server?.ok
    return (
      <div className={`flex flex-wrap items-center gap-x-4 gap-y-2 px-6 py-3 text-sm ${up ? 'bg-[#8cc084]/15 text-[#8cc084]' : 'bg-[#e9866a]/15 text-[#f0a48c]'}`}>
        {up ? (
          <>
            <span>The server is running now ({server.info.artworks} artworks).</span>
            <button onClick={() => location.reload()} className="rounded-full bg-[#8cc084] px-4 py-1.5 font-medium text-wall">Switch to the live model</button>
          </>
        ) : (
          <>
            <span>
              <b>Offline demo: only the 9 survey artworks.</b> Could not reach the live model: {server?.reason ?? engine.reason}{' '}
              Start the server: <code className="rounded bg-black/30 px-1.5 py-0.5">cd demo/backend && uvicorn app:app --port 8000</code> (retrying every 5 s)
            </span>
            {location.protocol === 'https:' && <span className="text-xs opacity-80">This preview page can't reach a local server; open the app on your computer with `npm run dev`.</span>}
          </>
        )}
      </div>
    )
  }
  const m = server?.info?.metadata
  if (m?.fetching)
    return (
      <div className="px-6 py-2 text-sm text-mute">
        Downloading artwork titles and images from Wikidata: {m.cached} / {server.info.artworks}. Reload the page when it's done.
      </div>
    )
  return null
}
