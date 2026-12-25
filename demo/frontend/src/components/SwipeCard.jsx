import { useRef, useState } from 'react'
import { motion, useMotionValue, useTransform, animate } from 'framer-motion'
import { TypeChip, LayerBadge } from './Badges'
import { typeColor } from '../lib/theme'

// Short preview: whole sentences until about 30 words. A full stop after an abbreviation ("bapt.", "c.",
// "abbr.", "St.", an initial like "J.") does not end a sentence, so names and dates are not cut in half.
const ABBR = /(?:\b(?:bapt|abbr|c|ca|fl|b|d|St|Mt|Dr|Mr|Mrs|Jr|Sr|no|vol|ed|cf|e\.g|i\.e|approx)|\b[A-Z])\.$/
const firstSentences = (text, minWords = 30) => {
  const parts = text.split(/(?<=[.!?])\s+/)
  let out = ''
  for (const p of parts) {
    out += (out ? ' ' : '') + p
    const t = out.trim()
    if (ABBR.test(t)) continue
    if (t.split(/\s+/).length >= minWords) break
  }
  return out.trim()
}

// Top card of the deck. Drag right = just_right, left = pass, up = deep_dive.
export default function SwipeCard({ card, onFeedback, depth = 0, study = false, onWiki }) {
  const [open, setOpen] = useState(false)
  const scroller = useRef(null)
  const overflow = () => !!scroller.current && scroller.current.scrollHeight > scroller.current.clientHeight + 4
  const [why, setWhy] = useState(false)
  const x = useMotionValue(0)
  const y = useMotionValue(0)
  const rotate = useTransform(x, [-300, 300], [-12, 12])
  const likeO = useTransform(x, [40, 140], [0, 1])
  const passO = useTransform(x, [-140, -40], [1, 0])
  const deepO = useTransform(y, [-140, -40], [1, 0])
  const c = typeColor(card.type)
  const short = firstSentences(card.summary)
  const hasMore = short.length < card.summary.length

  const fly = (kind) => {
    const to = { just_right: { x: 600 }, pass: { x: -600 }, deep_dive: { y: -700 } }[kind] ?? { y: 700 }
    if (to.x) animate(x, to.x, { duration: 0.3 })
    if (to.y) animate(y, to.y, { duration: 0.3 })
    setTimeout(() => onFeedback(kind), 220)
  }

  if (depth > 0)
    return (
      <motion.div
        className="absolute inset-0 rounded-[28px] border border-line bg-wall-2"
        animate={{ scale: 1 - depth * 0.04, y: depth * 14, opacity: 1 - depth * 0.3 }}
        style={{ zIndex: 10 - depth }}
      />
    )

  return (
    <motion.article
      key={card.code}
      className="absolute inset-0 flex cursor-grab flex-col overflow-hidden rounded-[28px] border border-line bg-wall-2 shadow-2xl shadow-black/40 active:cursor-grabbing"
      style={{ x, y, rotate, zIndex: 20 }}
      drag
      dragSnapToOrigin
      dragElastic={0.6}
      onDragEnd={(_, i) => {
        if (i.offset.x > 120 || i.velocity.x > 600) fly('just_right')
        else if (i.offset.x < -120 || i.velocity.x < -600) fly('pass')
        else if (i.offset.y < -120 || i.velocity.y < -600) fly('deep_dive')
      }}
      initial={{ scale: 0.95, opacity: 0, y: 20 }}
      animate={{ scale: 1, opacity: 1, y: 0 }}
      transition={{ type: 'spring', stiffness: 260, damping: 24 }}
    >
      <div className="pointer-events-none absolute inset-0" style={{ background: `radial-gradient(120% 60% at 0% 0%, ${c}26, transparent 60%)` }} />
      <Stamp o={likeO} text="Good fit" cls="left-6 top-6 -rotate-6 border-[#8cc084] text-[#8cc084]" />
      <Stamp o={passO} text="Not interested" cls="right-6 top-6 rotate-6 border-mute text-mute" />
      <Stamp o={deepO} text="More detail" cls="left-1/2 bottom-8 -translate-x-1/2 border-[#6fa3e0] text-[#6fa3e0]" />

      <div className="relative flex min-h-0 flex-1 flex-col pt-7">
        <div className="flex flex-wrap items-center gap-2 px-7">
          <TypeChip type={card.type} />
          <LayerBadge layer={card.layer} />
        </div>
        {/* everything below the chips scrolls together, so a long "why" line never hides the summary;
            while the text overflows, dragging inside it scrolls instead of swiping (use the buttons) */}
        <div ref={scroller} className="scrollbar-thin mt-5 min-h-0 flex-1 overflow-y-auto px-7 pb-7"
          onPointerDownCapture={(e) => (open || why || overflow()) && e.stopPropagation()}>
          <h3 className="font-display text-[clamp(28px,3.4vw,40px)] leading-[1.05] font-semibold">{card.label}</h3>

          <div className="mt-5 rounded-2xl px-4 py-3" style={{ background: c + '14' }}>
            <p className="text-xs font-medium" style={{ color: c }}>Why it's here</p>
            <p className="mt-1 text-[15px] leading-snug text-ivory/90">{card.relation}</p>
            {card.because && !study && (
              <p className="mt-2 text-[13px] leading-snug text-ivory/70">
                For you: shown because you were interested in <span className="font-medium text-ivory">{card.because}</span> earlier.
              </p>
            )}
          </div>

          <p className="mt-5 text-[16px] leading-relaxed text-ivory/80" lang="en">{open ? card.summary : short}</p>
          <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
            {hasMore && (
              <button onClick={() => setOpen(!open)} className="font-medium underline decoration-line underline-offset-4 hover:decoration-ivory">
                {open ? 'Show less' : 'Read more'}
              </button>
            )}
            {card.wiki && (
              <a href={card.wiki} target="_blank" rel="noopener noreferrer" onClick={() => onWiki?.(card)}
                className="text-mute underline decoration-line underline-offset-4 hover:text-ivory">Read on Wikipedia ↗</a>
            )}
          </div>
          {!study && <div>
          <button onClick={() => setWhy(!why)} className="mt-4 self-start text-xs text-mute hover:text-ivory">
            {why ? 'Hide' : 'Why was this card recommended?'}
          </button>
          {why && <WhyPanel w={card.why} />}
          </div>}
        </div>
      </div>
    </motion.article>
  )
}

function Stamp({ o, text, cls }) {
  return (
    <motion.div style={{ opacity: o }} className={`pointer-events-none absolute z-10 rounded-xl border-2 px-3 py-1 font-display text-xl font-semibold ${cls}`}>
      {text}
    </motion.div>
  )
}

function WhyPanel({ w }) {
  const rows = [
    ['Graph prior (S_prior)', w.prior, w.lam],
    ['Level fit (S_depth)', w.depth, 1 - w.lam],
  ]
  const extra = [
    ['Type taste', w.taste],
    ['Context motif', w.motif],
    ['Repeat / diversity', w.repeat],
  ].filter(([, v]) => v && Math.abs(v) > 0.0005)
  return (
    <div className="mt-3 space-y-2 rounded-2xl bg-wall-3 p-4 text-xs text-mute">
      {rows.map(([k, v, wt]) => (
        <div key={k}>
          <div className="flex justify-between"><span>{k}</span><span className="text-ivory">{v.toFixed(2)} × {wt.toFixed(2)}</span></div>
          <div className="mt-1 h-1.5 rounded-full bg-line"><div className="h-full rounded-full bg-ivory" style={{ width: `${Math.max(0, Math.min(1, v)) * 100}%` }} /></div>
        </div>
      ))}
      {extra.map(([k, v]) => (
        <div key={k} className="flex justify-between"><span>{k}</span><span className={v > 0 ? 'text-[#8cc084]' : 'text-[#e9866a]'}>{v > 0 ? '+' : ''}{v.toFixed(3)}</span></div>
      ))}
      <div className="flex justify-between border-t border-line pt-2">
        <span>Your level {w.u.toFixed(2)} · λ = {w.lam.toFixed(2)}</span>
        <span className="text-ivory">Score {w.score.toFixed(3)}</span>
      </div>
    </div>
  )
}
