import { useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import ArtImage from './ArtImage'
import { LAYERS } from '../lib/theme'

const Q1 = [
  { v: 1, t: 'New to it', d: 'I rarely look at art or read about it' },
  { v: 2, t: 'Somewhat', d: 'I sometimes visit museums or read about art' },
  { v: 3, t: 'Very', d: 'I studied art or follow it closely' },
]
const Q3 = [
  { v: 1, t: 'The basics', d: 'Who made the work and what it shows' },
  { v: 2, t: 'The context', d: 'The art movement and the historical period it comes from' },
  { v: 3, t: 'The details', d: 'Technique, materials and influences' },
]

function Choice({ active, onClick, title, desc }) {
  return (
    <button
      onClick={onClick}
      className={`w-full rounded-2xl border px-5 py-4 text-left transition ${active ? 'border-ivory bg-ivory text-wall' : 'border-line bg-wall-2 hover:border-mute'}`}
    >
      <div className="font-medium">{title}</div>
      {desc && <div className={`mt-0.5 text-sm ${active ? 'text-wall/70' : 'text-mute'}`}>{desc}</div>}
    </button>
  )
}

// Broad kinds of art for the "what do you want to see first?" choice (only picks the first artwork).
const yr = (a) => Number(String(a.year).slice(0, 4)) || 0
const NOT_FIRST = /Origine du monde/   // too explicit as an unchosen first artwork
const GENRES = [
  ['renaissance', 'Renaissance', 'Italy and the North, 1400s–1500s', (a) => /Renaissance|Mannerism|Venetian|Sienese|Gothic|Netherlandish/.test(a.movement)],
  ['baroque', 'Baroque & Dutch Golden Age', 'Rembrandt, Vermeer, Rubens, 1600s', (a) => /Baroque|Golden Age|Caravagg|Rococo|^Classicism/.test(a.movement) && yr(a) < 1760],
  ['romantic', 'Romanticism & Realism', 'Revolutions, landscapes, everyday life, 1750–1880', (a) => /Neoclassic|Romantic|[Rr]ealism|academic|Pre-Raphaelite|Hudson|Orientalism|English painting|Baroque/.test(a.movement) && yr(a) >= 1750 && yr(a) < 1900],
  ['impressionism', 'Impressionism & after', 'Monet, Degas, Van Gogh, 1860–1900', (a) => /[Ii]mpression|pointillism|Pont-Aven|Japonisme|Symbolism/.test(a.movement) && yr(a) < 1910],
  ['modern', 'Modern art', 'The 20th century', (a) => yr(a) >= 1900],
]

// First artwork for a genre: one of the best-connected works with a free image, picked at random.
export function pickStart(artworks, genre, user) {
  const withImg = (artworks ?? []).filter((a) => (a.image || a.local) && !NOT_FIRST.test(a.title_en ?? a.title))
  const g = GENRES.find((x) => x[0] === genre)
  if (!g) {
    // "Not sure": beginners start with The Starry Night; others with a random survey artwork.
    const starry = withImg.find((a) => /Starry Night/.test(a.title_en ?? a.title))
    const curated = withImg.filter((a) => a.curated)
    if ((user?.u0 ?? 1) < 1.5 || !curated.length) return (starry ?? withImg[0])?.qid
    return curated[Math.floor(Math.random() * curated.length)].qid
  }
  const pool = withImg.filter(g[3]).sort((a, b) => (b.curated - a.curated) || (b.n_context - a.n_context)).slice(0, 12)
  return pool.length ? pool[Math.floor(Math.random() * pool.length)].qid : withImg[0]?.qid
}

export default function Onboarding({ data, engine, onDone, study = false, artworks = null }) {
  const [step, setStep] = useState(0)
  const [a, setA] = useState({ q1: null, q2: null, q3: null })
  const hero = data.artworks[0]
  const quizArt = { qid: 'quiz', local: true, title: 'Impression, Sunrise', artist: 'Claude Monet', image: data.quiz.image }
  const [skipped, setSkipped] = useState(false)
  const [user, setUser] = useState(null)
  const [slow, setSlow] = useState(false)
  // The start level comes from the engine (live model: FINAL start_level, i.e. the formula squeezed into 1..2).
  useEffect(() => {
    if (step !== 3) return
    setUser(null)
    setSlow(false)
    let alive = true
    const answers = skipped ? null : { q1: a.q1, q2: a.q2 === data.quiz.correct ? 1 : 0, q3: a.q3 }
    // The free server can take up to a minute to wake up: retry instead of waiting forever on one failed request.
    const tryOnce = (left) => engine.onboard(answers).then((u) => alive && setUser(u)).catch(() => {
      if (!alive) return
      setSlow(true)
      if (left > 0) setTimeout(() => tryOnce(left - 1), 4000)
    })
    tryOnce(15)
    return () => { alive = false }
  }, [step, skipped]) // eslint-disable-line
  const steps = [
    {
      q: 'How familiar are you with art history?',
      body: Q1.map((o) => <Choice key={o.v} active={a.q1 === o.v} onClick={() => setA({ ...a, q1: o.v })} title={o.t} desc={o.d} />),
      ok: a.q1,
    },
    {
      q: 'Which art movement does this painting belong to?',
      body: (
        <>
          <ArtImage art={quizArt} className="mb-2 h-44 w-full rounded-2xl object-cover" />
          <div className="grid grid-cols-2 gap-2">
            {[...data.quiz.choices, "I don't know"].map((c) => (
              <Choice key={c} active={a.q2 === c} onClick={() => setA({ ...a, q2: c })} title={c} />
            ))}
          </div>
        </>
      ),
      ok: a.q2,
    },
    {
      q: 'When you look at an artwork, what do you want to learn first?',
      body: Q3.map((o) => <Choice key={o.v} active={a.q3 === o.v} onClick={() => setA({ ...a, q3: o.v })} title={o.t} desc={o.d} />),
      ok: a.q3,
    },
  ]

  return (
    <div className="grid min-h-full lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden overflow-hidden lg:block">
        <ArtImage art={hero} className="absolute inset-0 h-full w-full scale-105 object-cover" />
        <div className="absolute inset-0 bg-gradient-to-r from-transparent via-wall/30 to-wall" />
        <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-wall/90 to-transparent p-10">
          <p className="text-sm text-ivory/70">{hero.title} · {hero.artist}, {hero.year}</p>
        </div>
      </div>

      <div className="flex flex-col justify-center px-6 py-10 sm:px-12">
        <div className="mx-auto w-full max-w-md">
          <h1 className="font-display text-5xl leading-[1.05] font-semibold">ArtContext</h1>
          <p className="mt-3 text-mute">What do you want to know when you look at a painting? Three questions give us your starting level; then teach the app by swiping cards.</p>

          <div className="mt-8 flex gap-1.5">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className={`h-1 flex-1 rounded-full ${i <= step ? 'bg-ivory' : 'bg-line'}`} />
            ))}
          </div>

          <AnimatePresence mode="wait">
            <motion.div key={step} initial={{ opacity: 0, x: 24 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -24 }} transition={{ duration: 0.25 }} className="mt-8">
              {step < 3 ? (
                <>
                  <p className="text-sm text-mute">Question {step + 1} / 3</p>
                  <h2 className="mt-1 mb-5 font-display text-2xl">{steps[step].q}</h2>
                  <div className="space-y-2">{steps[step].body}</div>
                  <div className="mt-6 flex justify-between">
                    {step === 0 && study
                      ? <span />
                      : step === 0
                      ? <button onClick={() => { setSkipped(true); setStep(3) }} className="rounded-full px-1 py-3 text-sm text-mute underline decoration-line underline-offset-4 hover:text-ivory">Skip the questions</button>
                      : <button onClick={() => setStep(step - 1)} className="rounded-full px-5 py-3 text-mute">Back</button>}
                    <button disabled={!steps[step].ok} onClick={() => setStep(step + 1)} className="rounded-full bg-ivory px-6 py-3 font-medium text-wall disabled:opacity-30">Continue</button>
                  </div>
                </>
              ) : (
                user ? <Result user={user} skipped={skipped} study={study} artworks={artworks} onStart={(start) => onDone(user, start)} onBack={() => { setSkipped(false); setStep(skipped ? 0 : 2) }} /> : <p className="text-mute">{slow ? 'The server is waking up, this can take up to a minute…' : 'Working out your level…'}</p>
              )}
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </div>
  )
}

function Result({ user, skipped, onStart, onBack, study, artworks }) {
  const [genre, setGenre] = useState(null)
  const ask = !study && artworks?.length > 0
  const pct = ((user.u0 - 1) / 2) * 100
  const layer = Math.round(user.u0)
  return (
    <div>
      <p className="text-sm text-mute">{skipped ? 'You skipped the questions, so we start at the beginner level' : 'Your starting level'}</p>
      <div className="mt-1 flex items-baseline gap-3">
        <span className="font-display text-6xl font-semibold">{user.u0.toFixed(2)}</span>
        <span className="text-xl text-ivory/80">{LAYERS[layer].tr}</span>
      </div>
      <div className="relative mt-6 h-2 rounded-full bg-gradient-to-r from-[#8cc084] via-[#6fa3e0] to-[#4fbdb0]">
        <motion.div initial={{ left: 0 }} animate={{ left: `${pct}%` }} transition={{ type: 'spring', stiffness: 80, damping: 14 }} className="absolute -top-1.5 h-5 w-5 -translate-x-1/2 rounded-full border-4 border-wall bg-ivory" />
      </div>
      <div className="mt-2 flex justify-between text-xs text-mute"><span>L1 Basics</span><span>L2 Context</span><span>L3 Deep</span></div>
      <p className="mt-6 text-sm leading-relaxed text-mute">
        {study
          ? `You will now see ${study.total ?? 10} artworks. For each one, swipe through its context cards and say whether each card suits you. You can move on to the next artwork at any time.`
          : "At first the cards mostly follow the artwork's strongest links in the knowledge graph. With every swipe the system learns a little more about you and re-ranks the cards for your level."}
      </p>
      {ask && (
        <div className="mt-8">
          <p className="text-sm font-medium">What would you like to see first?</p>
          <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
            {GENRES.map(([k, t, d]) => <Choice key={k} active={genre === k} onClick={() => setGenre(k)} title={t} desc={d} />)}
            <Choice active={genre === 'any'} onClick={() => setGenre('any')} title="Not sure, you pick" desc="We choose a good first artwork for your level" />
          </div>
        </div>
      )}
      <div className="mt-8 flex justify-between">
        <button onClick={onBack} className="rounded-full px-5 py-3 text-mute">Back</button>
        <button disabled={ask && !genre} onClick={() => onStart(ask ? pickStart(artworks, genre, user) : null)} className="rounded-full bg-ivory px-6 py-3 font-medium text-wall disabled:opacity-30">Start exploring</button>
      </div>
    </div>
  )
}
