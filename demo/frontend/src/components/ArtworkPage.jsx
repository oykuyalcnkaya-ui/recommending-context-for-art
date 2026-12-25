import { useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import ArtImage from './ArtImage'
import SwipeCard from './SwipeCard'
import { FEEDBACK } from '../lib/recommender'
import { typeColor, typeName } from '../lib/theme'

// `cards` = the engine's current ranking of this artwork's remaining cards (best first).
// `study` (real-user test): { index, total } -> no graph, no scores, no 'learned' wording, same for both groups.
export default function ArtworkPage({ art, cards: ranked, progress = { shown: 0, total: 5 }, busy, onFeedback, next, nextReason, onSkip, onGraph, study, onWiki, fav, onFav, onMore }) {
  const top = ranked[0]
  const last = study && study.index >= study.total

  useEffect(() => {
    const h = (e) => {
      if (e.target.tagName === 'INPUT') return
      if (e.key === 'n' || e.key === 'N') { e.preventDefault(); onSkip(); return }
      if (!top) return
      const k = Object.entries(FEEDBACK).find(([kind, f]) => kind !== 'skip_artwork' && f.key === e.key)
      if (k) { e.preventDefault(); onFeedback(top, k[0]) }
    }
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [top, onFeedback, onSkip])

  return (
    <div className="grid shrink-0 grid-cols-[minmax(0,1fr)] lg:min-h-0 lg:flex-1 lg:shrink lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
      <section className="relative min-h-[42vh] overflow-hidden bg-black lg:min-h-0">
        <AnimatePresence initial={false}>
          <motion.div key={art.qid} className="absolute inset-0" initial={{ opacity: 0, scale: 1.03 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.5 }}>
            <ArtImage art={art} className="h-full w-full object-contain" />
          </motion.div>
        </AnimatePresence>
        {next && !last && <NextChip next={next} reason={nextReason} onSkip={onSkip} />}
        <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/90 via-black/50 to-transparent px-6 pt-20 pb-6 sm:px-8">
          <h2 className="font-display text-[clamp(30px,4vw,48px)] leading-[1.05] font-semibold">{art.title}</h2>
          <p className="mt-1 text-ivory/75">{[art.artist, art.year].filter(Boolean).join(', ')}</p>
          <div className="mt-4 flex flex-wrap gap-2 text-sm">
            {!study && <button onClick={onGraph} className="rounded-full bg-ivory/10 px-4 py-2 backdrop-blur hover:bg-ivory/20">Explore the knowledge graph</button>}
            {onFav && <button onClick={() => onFav(art.qid)} className={`rounded-full px-4 py-2 backdrop-blur ${fav ? 'bg-[#e57aa8]/30 text-[#f3b5cf]' : 'bg-ivory/10 hover:bg-ivory/20'}`}>{fav ? '♥ In your favourites' : '♡ Add to favourites'}</button>}
            {art.wiki && <a href={art.wiki} target="_blank" rel="noopener noreferrer" onClick={() => onWiki?.(art, null)} className="rounded-full bg-ivory/10 px-4 py-2 backdrop-blur hover:bg-ivory/20">Read on Wikipedia ↗</a>}
            <span className="rounded-full px-1 py-2 text-ivory/50">{progress.available ?? art.n_context} context cards in total</span>
          </div>
        </div>
      </section>

      <section className="flex flex-col px-5 lg:min-h-0 lg:overflow-y-auto scrollbar-thin py-6 sm:px-8">
        <div className="flex items-center justify-between text-sm text-mute">
          <span>{progress.shown} / {progress.total} cards for this artwork</span>
          <div className="flex gap-1">
            {Array.from({ length: progress.total }, (_, i) => (
              <span key={i} className={`h-1.5 w-5 rounded-full ${i < progress.shown ? 'bg-ivory' : 'bg-line'}`} />
            ))}
          </div>
        </div>

        <div className="relative mx-auto mt-5 h-[min(560px,62vh)] min-h-[440px] w-full max-w-[480px] shrink-0">
          <AnimatePresence>
            {top ? (
              <>
                {ranked.slice(1, 3).map((c, i) => <SwipeCard key={c.code + 'b'} card={c} depth={i + 1} />)}
                <SwipeCard key={top.code} card={top} study={!!study} onWiki={(c) => onWiki?.(art, c)} onFeedback={(k) => onFeedback(top, k)} />
              </>
            ) : busy ? (
              <div className="absolute inset-0 grid place-items-center rounded-[28px] border border-line bg-wall-2 text-mute">Ranking the cards…</div>
            ) : (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="absolute inset-0 grid place-items-center rounded-[28px] border border-dashed border-line p-8 text-center">
                <div>
                  <p className="font-display text-3xl">No more cards for this artwork</p>
                  {!study && <p className="mt-2 text-mute">What we learned (your level, the card types and contexts you like) carries over to the next artworks.</p>}
                  {!study && onMore && progress.available > progress.total && (
                    <button onClick={onMore} className="mt-6 mr-2 rounded-full border border-ivory px-6 py-3 font-medium">
                      Show {Math.min(5, progress.available - progress.total)} more cards ({progress.available - progress.total} left)
                    </button>
                  )}
                  <button onClick={onSkip} className="mt-6 rounded-full bg-ivory px-6 py-3 font-medium text-wall">{last ? 'Finish and rate →' : `Next: ${next?.title ?? 'artwork'} →`}</button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {top && (
          <div className="mx-auto mt-6 w-full max-w-[480px]">
            <div className="grid grid-cols-3 gap-2">
              <FbButton onClick={() => onFeedback(top, 'pass')} label="Not interested" hint="←" />
              <FbButton onClick={() => onFeedback(top, 'deep_dive')} label="More detail" hint="↑" accent="#6fa3e0" />
              <FbButton onClick={() => onFeedback(top, 'just_right')} label="Good fit" hint="→" accent="#8cc084" />
            </div>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <FbButton small onClick={() => onFeedback(top, 'too_basic')} label="Too basic" hint="1" />
              <FbButton small onClick={() => onFeedback(top, 'need_basics')} label="Basics first" hint="2" />
            </div>
            <button onClick={onSkip} className="mt-3 w-full rounded-2xl border border-dashed border-line py-2.5 text-sm text-mute transition hover:border-mute hover:text-ivory">
              {last ? <>Had enough of this artwork? <span className="text-ivory">Finish</span></> : <>Had enough of this artwork? Go to <span className="text-ivory">{next?.title}</span></>} <kbd className="ml-1 hidden rounded-md border border-line px-1.5 text-[11px] sm:inline">N</kbd>
            </button>
          </div>
        )}

        {!study && ranked.length > 1 && (
          <div className="mx-auto mt-6 w-full max-w-[480px]">
            <p className="text-xs text-mute">Next cards (re-ranked after every swipe)</p>
            <ol className="mt-2 space-y-1">
              {ranked.slice(1).map((c) => (
                <motion.li layout key={c.code} className="flex items-center gap-3 rounded-xl px-3 py-2 text-sm odd:bg-wall-2">
                  <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: typeColor(c.type) }} />
                  <span className="truncate">{c.label}</span>
                  <span className="ml-auto shrink-0 text-xs text-mute">{typeName(c.type)} · L{c.layer}</span>
                  <span className="w-12 shrink-0 text-right font-mono text-xs text-ivory/70">{c.why.score.toFixed(2)}</span>
                </motion.li>
              ))}
            </ol>
          </div>
        )}
      </section>
    </div>
  )
}

function FbButton({ onClick, label, hint, accent, small }) {
  return (
    <button
      onClick={onClick}
      className={`flex items-center justify-center gap-2 rounded-2xl border border-line bg-wall-2 font-medium transition hover:border-mute ${small ? 'py-2.5 text-sm text-mute hover:text-ivory' : 'py-3.5'}`}
      style={accent ? { color: accent } : undefined}
    >
      {label}
      <kbd className="hidden rounded-md sm:inline border border-line px-1.5 text-[11px] text-mute">{hint}</kbd>
    </button>
  )
}

function NextChip({ next, reason, onSkip }) {
  return (
    <motion.button
      key={next.qid}
      onClick={onSkip}
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ x: 3 }}
      className="absolute top-3 right-3 z-10 flex max-w-[calc(100%-1.5rem)] items-center gap-3 rounded-2xl border border-ivory/10 bg-black/55 py-2 pr-4 pl-2 text-left backdrop-blur-md hover:bg-black/70"
    >
      <ArtImage art={next} compact className="h-12 w-12 shrink-0 rounded-xl object-cover" />
      <span>
        <span className="block max-w-[110px] truncate text-[11px] text-ivory/60 sm:max-w-[180px]">{reason ? `Shared context: ${reason}` : 'Next artwork'}</span>
        <span className="block max-w-[110px] truncate sm:max-w-[180px] text-sm font-medium">{next.title}</span>
      </span>
      <span className="ml-1 rounded-full bg-ivory px-3 py-1 text-xs font-medium text-wall">Next →</span>
    </motion.button>
  )
}
