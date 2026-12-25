import { useEffect, useMemo, useRef, useState } from 'react'
import ForceGraph3D from 'react-force-graph-3d'
import SpriteText from 'three-spritetext'
import * as THREE from 'three'
import { typeColor } from '../lib/theme'

// Link colour when filtering: the first chosen card type the two artworks share.
const linkColorOf = (l, types) => typeColor((l.types ?? []).find((t) => types.has(t)) ?? '')

const PALETTE = ['#e8b04b', '#6fa3e0', '#e9866a', '#8cc084', '#b996e6', '#4fbdb0', '#e57aa8', '#d9c27a', '#7fb3c9', '#c98f6b', '#a3c46b', '#9b8fd9']

// Whole collection in 3D: one point per artwork (1,112 with the live model), coloured by its movement
// (12 biggest movements; the rest grey), linked to its most related artworks by shared contexts.
export default function CollectionMap({ engine, cur, byQid, visited, size, onOpen, types = new Set() }) {
  const filtering = types.size > 0
  const linkOn = (l) => !filtering || (l.types ?? []).some((t) => types.has(t))
  // Click = fly to the artwork; double-click (second click within 450 ms) = open its cards.
  const lastClick = useRef({ id: null, t: 0 })
  const click = (n) => {
    const now = Date.now(), l = lastClick.current
    lastClick.current = { id: n.id, t: now }
    if (l.id === n.id && now - l.t < 450 && byQid[n.id]) onOpen(n.id); else flyTo(n.id, 1200)
  }
  const fg = useRef(null)
  const [data, setData] = useState(null)
  const [sel, setSel] = useState(null)
  const [q, setQ] = useState('')

  useEffect(() => { engine.collection().then(setData) }, [engine])

  const color = useMemo(() => {
    const top = (data?.movements ?? []).filter((m) => m.name !== 'unknown').slice(0, PALETTE.length)
    return Object.fromEntries(top.map((m, i) => [m.name, PALETTE[i]]))
  }, [data])

  const flyTo = (id, ms = 1500) => {
    const n = data?.nodes.find((x) => x.id === id)
    if (!n || n.x === undefined || !fg.current) return
    const d = Math.hypot(n.x, n.y, n.z) || 1
    const r = 1 + 160 / d
    fg.current.cameraPosition({ x: n.x * r, y: n.y * r, z: n.z * r }, n, ms)
    setSel(n)
  }

  const nodeObject = (n) => {
    if (n.id !== cur && n.id !== sel?.id) return undefined
    const t = new SpriteText(n.title.length > 40 ? n.title.slice(0, 39) + '…' : n.title, 5, '#f3efe7')
    t.fontFace = 'Fraunces Variable, Georgia, serif'; t.fontWeight = '600'
    t.backgroundColor = 'rgba(16,20,24,0.75)'; t.padding = 2; t.borderRadius = 3
    t.position.y = 9
    const g = new THREE.Group()
    g.add(new THREE.Mesh(new THREE.SphereGeometry(n.id === cur ? 5 : 4, 20, 20), new THREE.MeshBasicMaterial({ color: '#f3efe7' })))
    g.add(t)
    return g
  }

  const matches = q.trim().length > 1 && data
    ? data.nodes.filter((n) => `${n.title} ${n.artist}`.toLocaleLowerCase('tr').includes(q.toLocaleLowerCase('tr'))).slice(0, 6) : []

  if (!data) return <div className="grid h-full place-items-center text-mute">Loading the collection map…</div>
  return (
    <div className="relative h-full w-full">
      <ForceGraph3D
        ref={fg}
        width={size.w}
        height={size.h}
        graphData={data}
        backgroundColor="#101418"
        showNavInfo={false}
        controlType="orbit"
        nodeThreeObject={nodeObject}
        nodeColor={(n) => (visited.has(n.id) ? '#f3efe7' : color[n.movement] ?? '#4a5560')}
        nodeVal={(n) => (visited.has(n.id) ? 2.5 : 1)}
        nodeOpacity={0.95}
        nodeResolution={8}
        nodeLabel={(n) => `<div style="font:13px Inter Variable,sans-serif;background:#171d23;color:#f3efe7;padding:6px 10px;border-radius:10px">${n.title.replace(/[&<>"']/g, '')}<br><span style="color:#9aa5ae">${(n.artist || '').replace(/[&<>"']/g, '')}${n.movement !== 'unknown' ? ' · ' + n.movement.replace(/[&<>"']/g, '') : ''}</span></div>`}
        linkColor={(l) => (filtering ? (linkOn(l) ? linkColorOf(l, types) : '#161b20') : '#3a4650')}
        linkOpacity={filtering ? 0.6 : 0.25}
        linkWidth={(l) => (filtering && linkOn(l) ? 1.2 : 0)}
        onNodeClick={click}
        cooldownTicks={250}
        onEngineStop={() => { if (!sel) flyTo(cur, 2000) }}
      />
      <div className="absolute top-4 left-4 w-[min(320px,calc(100%-2rem))]">
        <input id="map-search" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find an artwork on the map"
          className="w-full rounded-full border border-line bg-wall-2/90 px-4 py-2 text-[16px] backdrop-blur placeholder:text-mute focus:border-mute focus:outline-none" />
        {matches.length > 0 && (
          <div className="mt-2 overflow-hidden rounded-2xl border border-line bg-wall-2/95 backdrop-blur">
            {matches.map((n) => (
              <button key={n.id} onClick={() => { flyTo(n.id); setQ('') }} className="block w-full px-4 py-2 text-left text-sm hover:bg-wall-3">
                {n.title}<span className="text-mute"> · {n.artist}</span>
              </button>
            ))}
          </div>
        )}
      </div>
      {(() => {
        const t = sel ?? data.nodes.find((x) => x.id === cur)
        return t && byQid[t.id] ? (
          <button onClick={() => onOpen(t.id)} className="absolute bottom-4 left-4 rounded-full bg-ivory px-5 py-2.5 text-sm font-medium text-wall shadow-xl hover:bg-white">
            Open the cards of {t.title.length > 32 ? t.title.slice(0, 31) + '…' : t.title} →
          </button>
        ) : null
      })()}
      <div className="pointer-events-none absolute bottom-16 left-4 hidden max-w-[50%] flex-wrap gap-1.5 md:flex">
        {Object.entries(color).map(([m, c]) => (
          <span key={m} className="inline-flex items-center gap-1.5 rounded-full bg-wall-2/80 px-2.5 py-0.5 text-xs" style={{ color: c }}>
            <span className="h-1.5 w-1.5 rounded-full" style={{ background: c }} />{m}
          </span>
        ))}
        <span className="inline-flex items-center gap-1.5 rounded-full bg-wall-2/80 px-2.5 py-0.5 text-xs text-ivory">
          <span className="h-1.5 w-1.5 rounded-full bg-ivory" />Visited
        </span>
      </div>
      {sel && (
        <div className="absolute right-4 bottom-4 w-[min(340px,calc(100%-2rem))] rounded-3xl border border-line bg-wall-2/95 p-5 shadow-2xl backdrop-blur">
          <p className="text-xs text-mute">{sel.movement !== 'unknown' ? sel.movement : 'Movement unknown'}</p>
          <h3 className="mt-1 font-display text-2xl leading-tight">{sel.title}</h3>
          <p className="mt-1 text-sm text-mute">{sel.artist}</p>
          <div className="mt-4 flex gap-2">
            {byQid[sel.id] && <button onClick={() => onOpen(sel.id)} className="rounded-full bg-ivory px-4 py-2 text-sm font-medium text-wall">Go to this artwork →</button>}
            <button onClick={() => setSel(null)} className="rounded-full px-3 py-2 text-sm text-mute hover:text-ivory">Close</button>
          </div>
        </div>
      )}
    </div>
  )
}
