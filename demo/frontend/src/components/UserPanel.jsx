import { motion } from 'framer-motion'
import { FEEDBACK } from '../lib/recommender'
import { LAYERS, TYPES, typeColor } from '../lib/theme'

// Live view of the user model (from the engine): u_eff, how much the ranking is personalised (1 - lambda),
// type taste and, with the live model, the graph motifs learned from deep_dive / pass.
export default function UserPanel({ state, log, live, showMovement = true }) {
  const user = state
  const u = showMovement ? state.uEff : state.uGlobal
  const lam = state.lam
  const movement = showMovement && state.movement !== 'unknown' ? state.movement : null
  const local = movement ? state.local : 0
  const pct = ((u - 1) / 2) * 100

  return (
    <aside className="scrollbar-thin flex flex-col gap-6 overflow-y-auto border-line bg-wall-2/60 p-6 lg:border-l">
      <div>
        <p className="text-xs text-mute">Your level{movement ? ` · ${movement}` : ''}</p>
        <div className="mt-1 flex items-baseline gap-2">
          <motion.span key={u.toFixed(2)} initial={{ opacity: 0.3, y: -6 }} animate={{ opacity: 1, y: 0 }} className="font-display text-5xl font-semibold">{u.toFixed(2)}</motion.span>
          <span className="text-ivory/70">{LAYERS[Math.round(u)].tr}</span>
        </div>
        <div className="relative mt-4 h-2 rounded-full bg-gradient-to-r from-[#8cc084] via-[#6fa3e0] to-[#4fbdb0]">
          <motion.div animate={{ left: `${pct}%` }} transition={{ type: 'spring', stiffness: 120, damping: 16 }} className="absolute -top-1.5 h-5 w-5 -translate-x-1/2 rounded-full border-4 border-wall bg-ivory" />
          <div className="absolute -top-1 h-4 w-0.5 bg-wall/70" style={{ left: `${((user.u0 - 1) / 2) * 100}%` }} title="Start" />
        </div>
        <div className="mt-2 flex justify-between text-[11px] text-mute"><span>L1</span><span>L2</span><span>L3</span></div>
        <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
          <Stat k="Start" v={user.u0.toFixed(2)} />
          <Stat k="Overall" v={user.uGlobal.toFixed(2)} />
          <Stat k="In this movement" v={(local >= 0 ? '+' : '') + local.toFixed(2)} />
        </div>
      </div>

      <Spark history={user.history} />

      <div>
        <div className="flex justify-between text-xs text-mute"><span>Personalisation</span><span className="text-ivory">{Math.round((1 - lam) * 100)}%</span></div>
        <div className="mt-2 h-1.5 rounded-full bg-line">
          <motion.div className="h-full rounded-full bg-ivory" animate={{ width: `${(1 - lam) * 100}%` }} />
        </div>
        <p className="mt-2 text-xs leading-relaxed text-mute">{user.nFeedback} feedback{live ? `, ${user.n} artworks` : ''}. At first the ranking follows the graph; the more {live ? 'artworks you see' : 'feedback you give'}, the more it fits your level (λ = {lam.toFixed(2)}).</p>
      </div>

      <div>
        <p className="text-xs text-mute">Your card-type taste</p>
        <div className="mt-2 space-y-1.5">
          {Object.keys(TYPES).map((t) => {
            const p = user.pType[t] ?? 0
            return (
              <div key={t} className="flex items-center gap-2 text-xs">
                <span className="w-28 shrink-0 truncate text-ivory/80">{TYPES[t].tr}</span>
                <div className="relative h-1.5 flex-1 rounded-full bg-line">
                  <div className="absolute top-0 left-1/2 h-full w-px bg-mute/50" />
                  <motion.div className="absolute top-0 h-full rounded-full" style={{ background: typeColor(t) }}
                    animate={{ left: p >= 0 ? '50%' : `${50 + p * 50}%`, width: `${Math.abs(p) * 50}%` }} />
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {user.motifs?.length > 0 && (
        <div>
          <p className="text-xs text-mute">Contexts you discovered (graph motifs)</p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {user.motifs.slice(0, 8).map((m, i) => (
              <span key={m.label} className="rounded-full bg-wall-3 px-2.5 py-1 text-xs" style={{ opacity: 1 - i * 0.08 }}>{m.label}</span>
            ))}
          </div>
          <p className="mt-2 text-xs leading-relaxed text-mute">Cards close in the graph to contexts you marked "More detail" move up on later artworks.</p>
        </div>
      )}

      {log.length > 0 && (
        <div>
          <p className="text-xs text-mute">Recent feedback</p>
          <ul className="mt-2 space-y-1.5">
            {log.slice(0, 6).map((l) => (
              <motion.li key={l.n} initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} className="flex items-center gap-2 text-xs">
                <span className="h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: typeColor(l.type) }} />
                <span className="truncate text-ivory/80">{l.card}</span>
                <span className="ml-auto shrink-0 text-mute">{FEEDBACK[l.kind].tr}</span>
                <span className={`w-10 shrink-0 text-right font-mono ${l.after > l.before ? 'text-[#8cc084]' : l.after < l.before ? 'text-[#e9866a]' : 'text-mute'}`}>
                  {(l.after - l.before >= 0 ? '+' : '') + (l.after - l.before).toFixed(2)}
                </span>
              </motion.li>
            ))}
          </ul>
        </div>
      )}
    </aside>
  )
}

function Stat({ k, v }) {
  return (
    <div className="rounded-xl bg-wall-3 px-2 py-2">
      <div className="text-mute">{k}</div>
      <div className="mt-0.5 font-medium text-ivory">{v}</div>
    </div>
  )
}

function Spark({ history }) {
  const W = 260, H = 64
  const pts = history.slice(-20)
  const xs = (i) => (pts.length < 2 ? W / 2 : (i / (pts.length - 1)) * W)
  const ys = (u) => H - ((u - 1) / 2) * H
  const d = pts.map((p, i) => `${i ? 'L' : 'M'}${xs(i).toFixed(1)},${ys(p.u).toFixed(1)}`).join('')
  return (
    <div>
      <p className="text-xs text-mute">Level history</p>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 h-16 w-full overflow-visible" preserveAspectRatio="none">
        {[1, 2, 3].map((l) => <line key={l} x1="0" x2={W} y1={ys(l)} y2={ys(l)} stroke="#2b353e" strokeDasharray="3 4" vectorEffect="non-scaling-stroke" />)}
        <motion.path d={d} fill="none" stroke="#f3efe7" strokeWidth="2" vectorEffect="non-scaling-stroke" initial={false} animate={{ d }} />
      </svg>
    </div>
  )
}
