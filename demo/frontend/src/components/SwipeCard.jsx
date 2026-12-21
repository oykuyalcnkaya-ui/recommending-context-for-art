import { useState } from 'react'
import { motion, useMotionValue, useTransform, animate } from 'framer-motion'
import { TypeChip, LayerBadge } from './Badges'
import { typeColor } from '../lib/theme'

const firstSentences = (text, n = 2) => {
  const parts = text.match(/[^.!?]+[.!?]+(\s|$)/g) ?? [text]
  return parts.slice(0, n).join('').trim()
}

// Top card of the deck. Drag right = just_right, left = pass, up = deep_dive.
export default function SwipeCard({ card, onFeedback, depth = 0, study = false }) {
  const [open, setOpen] = useState(false)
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
      <Stamp o={likeO} text="Tam bana göre" cls="left-6 top-6 -rotate-6 border-[#8cc084] text-[#8cc084]" />
      <Stamp o={passO} text="Geç" cls="right-6 top-6 rotate-6 border-mute text-mute" />
      <Stamp o={deepO} text="Daha derine" cls="left-1/2 bottom-8 -translate-x-1/2 border-[#6fa3e0] text-[#6fa3e0]" />

      <div className="relative flex min-h-0 flex-1 flex-col p-7">
        <div className="flex flex-wrap items-center gap-2">
          <TypeChip type={card.type} />
          <LayerBadge layer={card.layer} />
        </div>
        <h3 className="mt-5 font-display text-[clamp(28px,3.4vw,40px)] leading-[1.05] font-semibold">{card.label}</h3>

        <div className="mt-5 rounded-2xl px-4 py-3" style={{ background: c + '14' }}>
          <p className="text-xs font-medium" style={{ color: c }}>Neden burada</p>
          <p className="mt-1 text-[15px] leading-snug text-ivory/90">{card.relation}</p>
          {card.because && !study && (
            <p className="mt-2 text-[13px] leading-snug text-ivory/70">
              Sana özel: daha önce <span className="font-medium text-ivory">{card.because}</span> ile ilgilendiğin için öne çıktı.
            </p>
          )}
        </div>

        <div className="scrollbar-thin mt-5 min-h-0 flex-1 overflow-y-auto pr-1" onPointerDownCapture={(e) => (open || why) && e.stopPropagation()}>
          <p className="text-[16px] leading-relaxed text-ivory/80" lang={card.lang ?? 'tr'}>{open ? card.summary : short}</p>
          {card.lang === 'en' && <p className="mt-1 text-xs text-mute">Özet Wikipedia'dan, İngilizce.</p>}
          {hasMore && (
            <button onClick={() => setOpen(!open)} className="mt-2 text-sm font-medium underline decoration-line underline-offset-4 hover:decoration-ivory">
              {open ? 'Daha az göster' : 'Devamını oku'}
            </button>
          )}
          {!study && <div>
          <button onClick={() => setWhy(!why)} className="mt-4 self-start text-xs text-mute hover:text-ivory">
            {why ? 'Gizle' : 'Neden bu kart önerildi?'}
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
    ['Grafik önceliği (S_prior)', w.prior, w.lam],
    ['Seviye uyumu (S_depth)', w.depth, 1 - w.lam],
  ]
  const extra = [
    ['Tür tercihi', w.taste],
    ['Bağlam motifi', w.motif],
    ['Tekrar / çeşitlilik', w.repeat],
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
        <span>Seviyen {w.u.toFixed(2)} · λ = {w.lam.toFixed(2)}</span>
        <span className="text-ivory">Skor {w.score.toFixed(3)}</span>
      </div>
    </div>
  )
}
