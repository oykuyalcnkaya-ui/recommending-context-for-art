import { useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import ArtImage from './ArtImage'

const PAGE = 60
const norm = (s) => (s ?? '').toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g, '')

// Every artwork the engine serves (1,112 with the live model), with search, movement filter and paging.
export default function Gallery({ artworks, progress = {}, visited = [], current, onPick, engine, favs = [], onFav }) {
  const [q, setQ] = useState('')
  const [mov, setMov] = useState('')
  const [only, setOnly] = useState('all')
  const [shown, setShown] = useState(PAGE)

  const movements = useMemo(() => {
    const c = {}
    artworks.forEach((a) => { if (a.movement && a.movement !== 'unknown') c[a.movement] = (c[a.movement] ?? 0) + 1 })
    return Object.entries(c).sort((a, b) => b[1] - a[1])
  }, [artworks])

  const list = useMemo(() => {
    const t = norm(q.trim())
    const seen = new Set(visited)
    return artworks.filter((a) =>
      (!t || norm(`${a.title} ${a.title_en ?? ''} ${a.artist} ${a.movement}`).includes(t)) &&
      (!mov || a.movement === mov) &&
      (only === 'all' || (only === 'favorites' ? favs.includes(a.qid) : only === 'visited' ? seen.has(a.qid) || progress[a.qid] : a.curated)))
      .sort((a, b) => (!a.image && !a.local) - (!b.image && !b.local))   // works without a free image go last
  }, [artworks, q, mov, only, visited, progress, favs])

  return (
    <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto px-6 py-8 sm:px-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="font-display text-[clamp(30px,4vw,48px)] leading-[1.05] font-semibold">Gallery</h2>
          <p className="mt-2 max-w-xl text-mute">{artworks.length} artworks. Pick one: its cards are ranked for your level, and what the app learns carries over to the next artworks.</p>
        </div>
        <input
          id="gallery-search" type="search" value={q} placeholder="Search artworks, artists or movements"
          onChange={(e) => { setQ(e.target.value); setShown(PAGE) }}
          className="w-full max-w-sm rounded-full border border-line bg-wall-2 px-5 py-3 text-[16px] placeholder:text-mute focus:border-mute focus:outline-none"
        />
      </div>

      <div className="mt-6 flex flex-wrap items-center gap-2 text-sm">
        {[['all', 'All'], ['favorites', `♥ Favourites${favs.length ? ` (${favs.length})` : ''}`], ['visited', 'Visited'], ['curated', 'Survey artworks']].map(([k, t]) => (
          <button key={k} onClick={() => { setOnly(k); setShown(PAGE) }} className={`rounded-full px-4 py-1.5 ${only === k ? 'bg-ivory text-wall' : 'bg-wall-2 text-mute hover:text-ivory'}`}>{t}</button>
        ))}
        <select id="gallery-movement" value={mov} onChange={(e) => { setMov(e.target.value); setShown(PAGE) }}
          className="rounded-full border border-line bg-wall-2 px-4 py-1.5 text-[16px] text-ivory sm:text-sm">
          <option value="">All movements</option>
          {movements.map(([m, n]) => <option key={m} value={m}>{m} ({n})</option>)}
        </select>
        <span className="ml-auto text-mute">{list.length} results</span>
      </div>

      {only === 'favorites' && <ForYou engine={engine} favs={favs} onPick={onPick} />}
      {only === 'favorites' && favs.length === 0 && <p className="mt-8 text-mute">No favourites yet. Press ♡ on an artwork (here or on its page) to add it, and you'll get suggestions by artist, movement and historical context.</p>}
      {only === 'favorites' && favs.length > 0 && <p className="mt-8 text-sm text-mute">Your favourites</p>}
      <div className="mt-6 grid grid-cols-[repeat(auto-fill,minmax(220px,1fr))] gap-5">
        {list.slice(0, shown).map((a, i) => {
          const pr = progress[a.qid] ?? { shown: 0, total: a.total ?? 5 }
          return (
            <motion.button
              key={a.qid}
              onClick={() => onPick(a.qid)}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: Math.min(i, 24) * 0.02 }}
              whileHover={{ y: -4 }}
              className={`group overflow-hidden rounded-3xl bg-wall-2 text-left ${a.qid === current ? 'ring-2 ring-ivory' : ''}`}
            >
              <div className="relative aspect-[4/3] overflow-hidden bg-black">
                {onFav && (
                  <span role="button" tabIndex={0} aria-label={favs.includes(a.qid) ? 'Remove from favourites' : 'Add to favourites'}
                    onClick={(e) => { e.stopPropagation(); onFav(a.qid) }}
                    onKeyDown={(e) => { if (e.key === 'Enter') { e.stopPropagation(); onFav(a.qid) } }}
                    className={`absolute top-3 right-3 z-10 grid h-9 w-9 place-items-center rounded-full text-lg backdrop-blur transition ${favs.includes(a.qid) ? 'bg-[#e57aa8]/80 text-white' : 'bg-black/40 text-ivory/80 opacity-70 hover:opacity-100'}`}>
                    {favs.includes(a.qid) ? '♥' : '♡'}
                  </span>
                )}
                <ArtImage art={a} className="h-full w-full object-cover transition duration-500 group-hover:scale-105" />
              </div>
              <div className="p-4">
                <p className="line-clamp-2 font-display text-lg leading-tight">{a.title}</p>
                <p className="mt-1 truncate text-sm text-mute">{[a.artist, a.year].filter(Boolean).join(', ')}</p>
                {a.movement && a.movement !== 'unknown' && <p className="mt-0.5 truncate text-xs text-mute/80">{a.movement}</p>}
                <div className="mt-3 h-1 rounded-full bg-line"><div className="h-full rounded-full bg-ivory" style={{ width: `${(pr.shown / Math.max(1, pr.total)) * 100}%` }} /></div>
              </div>
            </motion.button>
          )
        })}
      </div>
      {shown < list.length && (
        <div className="mt-8 text-center">
          <button onClick={() => setShown(shown + PAGE)} className="rounded-full border border-line px-6 py-3 hover:border-mute">Show more ({list.length - shown})</button>
        </div>
      )}
      <p className="mt-10 text-xs text-mute">Images: Wikimedia Commons. Data: Wikidata and Wikipedia.</p>
    </div>
  )
}

// Suggestions from the favourites: artworks that share an artist, a movement or a historical context with them.
function ForYou({ engine, favs, onPick }) {
  const [sug, setSug] = useState(null)
  const key = favs.join(',')
  useEffect(() => { let alive = true; setSug(null); engine?.favorites(favs).then((r) => alive && setSug(r)).catch(() => alive && setSug({})); return () => { alive = false } }, [engine, key]) // eslint-disable-line
  if (!favs.length) return null
  if (!sug) return <p className="mt-8 text-mute">Finding artworks like your favourites…</p>
  const rows = [['artist', 'Same artist'], ['movement', 'Same movement'], ['history', 'Same historical context']]
  return (
    <div className="mt-8 space-y-8">
      {rows.map(([k, t]) => (sug[k]?.length ? (
        <div key={k}>
          <p className="font-display text-2xl">{t}</p>
          <div className="scrollbar-thin mt-3 flex gap-4 overflow-x-auto pb-2">
            {sug[k].map((a) => (
              <button key={a.qid} onClick={() => onPick(a.qid)} className="w-[200px] shrink-0 overflow-hidden rounded-2xl bg-wall-2 text-left hover:ring-2 hover:ring-line">
                <div className="aspect-[4/3] overflow-hidden bg-black"><ArtImage art={a} compact className="h-full w-full object-cover" /></div>
                <div className="p-3">
                  <p className="line-clamp-2 font-display leading-tight">{a.title}</p>
                  <p className="mt-1 truncate text-xs text-mute">{a.artist}</p>
                  <p className="mt-1.5 line-clamp-2 text-xs text-[#f3b5cf]">{a.because} · like {a.liked}</p>
                </div>
              </button>
            ))}
          </div>
        </div>
      ) : null))}
    </div>
  )
}
