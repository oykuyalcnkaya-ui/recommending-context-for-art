import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import ForceGraph2D from 'react-force-graph-2d'
import { forceCollide } from 'd3-force'
import { TypeChip, LayerBadge } from './Badges'
import { TYPES, typeColor } from '../lib/theme'

// After a redeploy, a page that was already open asks for old file names that no longer exist:
// reload once to get the new version instead of leaving a dark screen.
const lazyReload = (load) => lazy(() => load().catch((e) => {
  if (!sessionStorage.getItem('reloaded-for-update')) { sessionStorage.setItem('reloaded-for-update', '1'); location.reload(); return new Promise(() => {}) }
  throw e
}))
const Graph3D = lazyReload(() => import('./Graph3D'))
const CollectionMap = lazyReload(() => import('./CollectionMap'))

const DIST = { 1: 70, 2: 110, 3: 150 }
const DIM = '#34404a'
const MAX_NODES = 600

const imgCache = new Map()
export function artImage(n) {
  if (!imgCache.has(n.id)) {
    const i = new Image()
    i.onerror = () => { i.onerror = null; if (n.image_fallback) i.src = n.image_fallback }
    i.src = n.local ? `./img/${n.id}.jpg` : n.image ?? ''
    imgCache.set(n.id, i)
  }
  return imgCache.get(n.id)
}

// Explore view. "Neighbourhood" (2D / 3D): the current artwork, its contexts and its most related artworks
// (shared contexts); every artwork you open is added, so the graph grows as you travel.
// "Collection": all artworks as one 3D map, linked to their most related artworks.
export default function GraphView({ engine, art, byQid, seenContexts = {}, cards = [], visited = [], onPick, onOpen, onBack }) {
  const wrap = useRef(null)
  const fg = useRef(null)
  const store = useRef({ nodes: new Map(), links: new Map() })
  const [graph, setGraph] = useState({ nodes: [], links: [] })
  const [size, setSize] = useState({ w: 800, h: 600 })
  const [sel, setSel] = useState(null)
  const [hover, setHover] = useState(null)
  const [mode, setMode] = useState('2d')
  const [tour, setTour] = useState(false)
  const [loading, setLoading] = useState(false)
  const [types, setTypes] = useState(() => new Set())   // legend filter: highlight these card types (empty = all normal)
  const toggleType = (t) => setTypes((old) => { const n = new Set(old); n.has(t) ? n.delete(t) : n.add(t); return n })
  // Click = move the graph to that artwork; double-click (or a second click on it) = open its cards.
  const lastClick = useRef({ id: null, t: 0 })
  const clickArt = (id) => {
    const now = Date.now(), l = lastClick.current
    lastClick.current = { id, t: now }
    if (l.id === id && now - l.t < 450) { setTour(false); onOpen(id) } else onPick(id)
  }
  const cur = art.qid

  // Load the neighbourhood of the current artwork and merge it into what is already on screen
  // (existing nodes keep their positions, so the layout does not jump).
  useEffect(() => {
    let alive = true
    setLoading(true)
    engine.graph(art).then((g) => {
      if (!alive) return
      const st = store.current
      if (st.nodes.size + g.nodes.length > MAX_NODES) { st.nodes.clear(); st.links.clear() }
      g.nodes.forEach((n) => {
        const old = st.nodes.get(n.id)
        if (old) { if (n.owners) old.owners = [...new Set([...(old.owners ?? []), ...n.owners])] }
        else st.nodes.set(n.id, { ...n, label: n.kind === 'art' ? n.title : n.label })
      })
      g.links.forEach((l) => { const k = `${l.source}|${l.target}`; if (!st.links.has(k)) st.links.set(k, { ...l }) })
      setGraph({ nodes: [...st.nodes.values()], links: [...st.links.values()] })
    }).finally(() => alive && setLoading(false))
    return () => { alive = false }
  }, [engine, art])

  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }))
    ro.observe(wrap.current)
    return () => ro.disconnect()
  }, [])

  useEffect(() => {
    const g = fg.current
    if (!g || mode !== '2d') return
    g.d3Force('collide', forceCollide((n) => (n.kind === 'art' ? 40 : 6 + n.prior * 8)))
    g.d3Force('link').distance((l) => (l.target.owners?.length > 1 ? 200 : DIST[l.layer])).strength((l) => (l.target.owners?.length > 1 ? 0.05 : 0.7))
    g.d3Force('charge').strength((n) => (n.kind === 'art' ? -700 : -40))
    g.d3ReheatSimulation()
  }, [graph, mode])

  // 2D: glide to the current artwork once the layout settles a little
  useEffect(() => {
    if (mode !== '2d') return
    const t = setTimeout(() => {
      const n = graph.nodes.find((x) => x.id === cur)
      if (n?.x !== undefined && fg.current) { fg.current.centerAt(n.x, n.y, 800); fg.current.zoom(1.1, 800) }
    }, 1200)
    return () => clearTimeout(t)
  }, [graph, cur, mode])

  useEffect(() => { setSel(null) }, [cur])
  useEffect(() => { if (mode === 'map') setTypes((o) => { if (!o.has('Artist')) return o; const n = new Set(o); n.delete('Artist'); return n }) }, [mode])
  useEffect(() => {
    if (!tour || mode !== '3d') return
    const t = setInterval(() => {
      const arts = graph.nodes.filter((n) => n.kind === 'art' && n.id !== cur && !visited.includes(n.id))
      if (arts.length) onPick(arts[0].id)
    }, 5000)
    return () => clearInterval(t)
  }, [tour, mode, graph, cur, visited, onPick])

  const seen = new Set(seenContexts[cur] ?? [])
  const hi = new Set([...seen, ...cards.map((c) => c.context_qid)])
  const isMine = (n) => n.kind === 'ctx' && (n.owners ?? []).includes(cur)
  const isCard = (n) => isMine(n) && hi.has(n.id)
  const wasVisited = new Set(visited)
  const filtering = types.size > 0
  const onType = (n) => !filtering || types.has(n.type)

  const drawArt = (n, ctx, k) => {
    const isCur = n.id === cur
    const r = isCur ? 46 : 24
    if (isCur && Number.isFinite(n.x)) {
      const g = ctx.createRadialGradient(n.x, n.y, r, n.x, n.y, r * 2.6)
      g.addColorStop(0, 'rgba(243,239,231,0.22)'); g.addColorStop(1, 'rgba(243,239,231,0)')
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(n.x, n.y, r * 2.6, 0, 2 * Math.PI); ctx.fill()
    }
    const img = artImage(n)
    ctx.save()
    ctx.globalAlpha = isCur || hover === n ? 1 : 0.6
    ctx.beginPath(); ctx.arc(n.x, n.y, r, 0, 2 * Math.PI); ctx.closePath(); ctx.clip()
    if (img.complete && img.naturalWidth) {
      const s = Math.max((2 * r) / img.naturalWidth, (2 * r) / img.naturalHeight)
      ctx.drawImage(img, n.x - (img.naturalWidth * s) / 2, n.y - (img.naturalHeight * s) / 2, img.naturalWidth * s, img.naturalHeight * s)
    } else { ctx.fillStyle = '#212a32'; ctx.fill() }
    ctx.restore()
    ctx.beginPath(); ctx.arc(n.x, n.y, r, 0, 2 * Math.PI)
    ctx.lineWidth = (isCur ? 3 : 1.5) / k; ctx.strokeStyle = isCur || wasVisited.has(n.id) ? '#f3efe7' : '#5d6a75'; ctx.stroke()
    const fs = Math.max((isCur ? 15 : 11) / k, 3)
    ctx.font = `${isCur ? 600 : 500} ${fs}px "Fraunces Variable", Georgia, serif`
    ctx.textAlign = 'center'; ctx.textBaseline = 'top'
    ctx.fillStyle = isCur ? '#f3efe7' : '#9aa5ae'
    const t = n.label.length > 34 ? n.label.slice(0, 33) + '…' : n.label
    ctx.fillText(t, n.x, n.y + r + 4 / k)
  }

  const draw = (n, ctx, k) => {
    if (n.kind === 'art') return drawArt(n, ctx, k)
    const mine = isMine(n)
    const card = isCard(n)
    const r = 3 + n.prior * 8 + ((n.owners?.length ?? 0) > 1 ? 2 : 0)
    const c = typeColor(n.type)
    const active = hover === n || sel === n
    ctx.beginPath(); ctx.arc(n.x, n.y, r, 0, 2 * Math.PI)
    ctx.save()
    if (!onType(n) && !active) ctx.globalAlpha = 0.15
    ctx.fillStyle = mine ? (card ? c : c + '88') : active ? c + '99' : filtering && onType(n) ? c + 'aa' : DIM
    ctx.fill()
    ctx.restore()
    if (card) { ctx.lineWidth = 2 / k; ctx.strokeStyle = seen.has(n.id) ? '#f3efe7' : c; ctx.stroke() }
    if (active) { ctx.beginPath(); ctx.arc(n.x, n.y, r + 4, 0, 2 * Math.PI); ctx.lineWidth = 1.5 / k; ctx.strokeStyle = '#f3efe7'; ctx.stroke() }
    if ((mine && ((card && k > 0.7) || k > 1.6)) || active || (n.owners?.length > 1 && k > 1.3)) {
      const fs = Math.max(11 / k, 2.5)
      ctx.font = `${card ? 600 : 400} ${fs}px "Inter Variable", sans-serif`
      ctx.textAlign = 'center'; ctx.textBaseline = 'top'
      ctx.fillStyle = card ? '#f3efe7' : '#9aa5ae'
      const label = n.label.length > 26 ? n.label.slice(0, 25) + '…' : n.label
      ctx.fillText(label, n.x, n.y + r + 3 / k)
    }
  }

  const selCard = sel && sel.kind === 'ctx' && cards.find((c) => c.context_qid === sel.id)
  const sharedWith = sel?.kind === 'ctx' ? (sel.owners ?? []).filter((o) => o !== cur).map((o) => byQid[o]).filter(Boolean) : []
  const focus = () => {
    const n = graph.nodes.find((x) => x.id === cur)
    if (n && fg.current) { fg.current.centerAt(n.x, n.y, 700); fg.current.zoom(2.2, 700) }
  }
  const nArts = graph.nodes.filter((n) => n.kind === 'art').length

  return (
    <div className="relative flex min-h-0 flex-1 flex-col">
      <div className="flex flex-wrap items-end justify-between gap-4 px-6 pt-6 sm:px-8">
        <div>
          <button onClick={onBack} className="text-sm text-mute hover:text-ivory">← Back to the cards</button>
          <h2 className="mt-2 font-display text-[clamp(28px,3.4vw,42px)] leading-[1.05] font-semibold">Knowledge graph</h2>
          <p className="mt-1 max-w-2xl text-sm text-mute">
            {mode === 'map'
              ? 'Every artwork in the collection, linked to the artworks it shares the most contexts with and coloured by movement. Drag to rotate; click an artwork to fly to it, double-click to open its cards. Links never count the shared artist, so the Artist type is not offered here.'
              : <><span className="text-ivory">{art.title}</span>, its contexts, and the artworks that share them. Click another artwork and the graph grows with its neighbours; {nArts} artworks are shown now.</>}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <div className="flex rounded-full bg-wall-2 p-1 text-sm">
            {[['2d', 'Neighbourhood 2D'], ['3d', 'Neighbourhood 3D'], ['map', 'Collection 3D']].map(([k, t]) => (
              <button key={k} onClick={() => setMode(k)} className={`rounded-full px-3 py-1 sm:px-4 ${mode === k ? 'bg-ivory text-wall' : 'text-mute hover:text-ivory'}`}>{t}</button>
            ))}
          </div>
          {mode === '3d' && <button onClick={() => setTour(!tour)} className={`rounded-full border px-4 py-1.5 text-sm ${tour ? 'border-ivory bg-ivory text-wall' : 'border-line hover:border-mute'}`}>{tour ? 'Stop the tour' : 'Tour the neighbours'}</button>}
          {mode === '2d' && <><button onClick={focus} className="rounded-full border border-line px-4 py-1.5 text-sm hover:border-mute">Zoom to this artwork</button>
            <button onClick={() => fg.current?.zoomToFit(700, 40)} className="rounded-full border border-line px-4 py-1.5 text-sm hover:border-mute">Show all</button></>}
        </div>
        {(
          <div className="flex w-full flex-wrap gap-1.5">
            {Object.keys(TYPES).filter((t) => mode !== 'map' || t !== 'Artist').map((t) => (
              <button key={t} onClick={() => toggleType(t)} title="Click to highlight these links; click more types to combine"
                className={`rounded-full transition ${types.has(t) ? 'ring-2 ring-ivory ring-offset-2 ring-offset-wall' : filtering ? 'opacity-40 hover:opacity-80' : 'hover:brightness-125'}`}>
                <TypeChip type={t} />
              </button>
            ))}
            {filtering && <button onClick={() => setTypes(new Set())} className="rounded-full px-2 text-xs text-mute underline underline-offset-4 hover:text-ivory">Clear</button>}
            <span className="ml-1 self-center text-xs text-mute">{mode === 'map' ? (filtering ? 'Highlighting links between artworks that share a context of these types' : 'Click a type to highlight links between artworks that share that kind of context') : filtering ? 'Highlighting the chosen link types' : 'Click a type to highlight its links'} · double-click an artwork to open its cards{mode !== 'map' ? ' · white rings mark visited artworks' : ''}{loading && mode !== 'map' ? ' · loading…' : ''}</span>
          </div>
        )}
      </div>
      <div ref={wrap} className="relative min-h-[420px] flex-1">
        {mode === '2d' ? (
          <ForceGraph2D
            ref={fg}
            width={size.w}
            height={size.h}
            graphData={graph}
            backgroundColor="rgba(0,0,0,0)"
            nodeCanvasObject={draw}
            nodePointerAreaPaint={(n, color, ctx) => { ctx.fillStyle = color; ctx.beginPath(); ctx.arc(n.x, n.y, n.kind === 'art' ? (n.id === cur ? 46 : 24) : 6 + n.prior * 8, 0, 2 * Math.PI); ctx.fill() }}
            linkColor={(l) => filtering
              ? (onType(l.target) ? typeColor(l.target.type) + (l.owner === cur ? 'ff' : '99') : '#1c232a')
              : (l.owner === cur ? typeColor(l.target.type) + (isCard(l.target) ? 'cc' : '55') : '#26303a')}
            linkWidth={(l) => filtering
              ? (onType(l.target) ? (l.owner === cur ? 3 : 1.4) : 0.3)
              : (l.owner === cur ? (isCard(l.target) ? 1.8 : 0.8) : 0.5)}
            onNodeHover={setHover}
            onNodeClick={(n) => (n.kind === 'art' ? clickArt(n.id) : setSel(n))}
            onBackgroundClick={() => setSel(null)}
            autoPauseRedraw={false}
            cooldownTicks={200}
          />
        ) : (
          <Suspense fallback={<div className="grid h-full place-items-center text-mute">Loading the 3D view…</div>}>
            {mode === '3d'
              ? <Graph3D graph={graph} cur={cur} size={size} seen={seen} isCard={isCard} visited={wasVisited} onPick={clickArt} onSelect={setSel} types={types} />
              : <CollectionMap engine={engine} cur={cur} byQid={byQid} visited={wasVisited} size={size} onOpen={onOpen} types={types} />}
          </Suspense>
        )}
        {mode !== 'map' && (
          <button onClick={() => { setTour(false); onOpen(cur) }}
            className="absolute bottom-4 left-4 rounded-full bg-ivory px-5 py-2.5 text-sm font-medium text-wall shadow-xl hover:bg-white">
            Open the cards of {art.title.length > 32 ? art.title.slice(0, 31) + '…' : art.title} →
          </button>
        )}
        {sel && mode !== 'map' && (
          <div className="absolute right-4 bottom-4 w-[min(360px,calc(100%-2rem))] rounded-3xl border border-line bg-wall-2/95 p-5 shadow-2xl backdrop-blur">
            <div className="flex flex-wrap gap-2"><TypeChip type={sel.type} /><LayerBadge layer={sel.layer} /></div>
            <h3 className="mt-3 font-display text-2xl leading-tight">{sel.label}</h3>
            {selCard ? <p className="mt-2 text-sm text-ivory/80">{selCard.relation}</p>
              : <p className="mt-2 text-sm text-mute">{isMine(sel) ? 'A context of this artwork.' : `Not directly linked to ${art.title}.`}</p>}
            {sharedWith.length > 0 && (
              <div className="mt-3 text-sm">
                <p className="text-xs text-mute">This context also appears in</p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {sharedWith.slice(0, 8).map((a) => (
                    <button key={a.qid} onClick={() => onPick(a.qid)} className="rounded-full bg-wall-3 px-3 py-1 hover:bg-line">{a.title}</button>
                  ))}
                </div>
              </div>
            )}
            <button onClick={() => setSel(null)} className="mt-4 text-xs text-mute hover:text-ivory">Close</button>
          </div>
        )}
      </div>
    </div>
  )
}
