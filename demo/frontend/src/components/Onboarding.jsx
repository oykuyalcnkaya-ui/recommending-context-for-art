import { useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import ArtImage from './ArtImage'
import { LAYERS } from '../lib/theme'

const Q1 = [
  { v: 1, t: 'Yeniyim', d: 'Sanat eserlerine nadiren bakar, sanat hakkında nadiren okurum' },
  { v: 2, t: 'Biraz', d: 'Ara sıra müze gezer ya da sanat hakkında okurum' },
  { v: 3, t: 'Çok', d: 'Sanat eğitimi aldım ya da sanatı yakından takip ediyorum' },
]
const Q3 = [
  { v: 1, t: 'Temel bilgiler', d: 'Eseri kimin yaptığı ve neyi gösterdiği' },
  { v: 2, t: 'Bağlam', d: 'Sanat akımı ve eserin ortaya çıktığı tarihsel dönem' },
  { v: 3, t: 'Ayrıntılar', d: 'Teknik, malzemeler ve etkiler' },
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

export default function Onboarding({ data, engine, onDone, study = false }) {
  const [step, setStep] = useState(0)
  const [a, setA] = useState({ q1: null, q2: null, q3: null })
  const hero = data.artworks[0]
  const quizArt = { qid: 'quiz', local: true, title: 'Gün Doğumu, İzlenim', artist: 'Claude Monet', image: data.quiz.image }
  const [skipped, setSkipped] = useState(false)
  const [user, setUser] = useState(null)
  // The start level comes from the engine (live model: FINAL start_level, i.e. the formula squeezed into 1..2).
  useEffect(() => {
    if (step !== 3) return
    setUser(null)
    engine.onboard(skipped ? null : { q1: a.q1, q2: a.q2 === data.quiz.correct ? 1 : 0, q3: a.q3 }).then(setUser)
  }, [step, skipped]) // eslint-disable-line
  const steps = [
    {
      q: 'Sanat tarihine ne kadar aşinasınız?',
      body: Q1.map((o) => <Choice key={o.v} active={a.q1 === o.v} onClick={() => setA({ ...a, q1: o.v })} title={o.t} desc={o.d} />),
      ok: a.q1,
    },
    {
      q: 'Bu tablo hangi sanat akımına aittir?',
      body: (
        <>
          <ArtImage art={quizArt} className="mb-2 h-44 w-full rounded-2xl object-cover" />
          <div className="grid grid-cols-2 gap-2">
            {[...data.quiz.choices, 'Bilmiyorum'].map((c) => (
              <Choice key={c} active={a.q2 === c} onClick={() => setA({ ...a, q2: c })} title={c} />
            ))}
          </div>
        </>
      ),
      ok: a.q2,
    },
    {
      q: 'Bir sanat eserine baktığınızda önce ne öğrenmek istersiniz?',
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
          <h1 className="font-display text-5xl leading-[1.05] font-semibold">Bağlam</h1>
          <p className="mt-3 text-mute">Bir tabloya bakarken neyi bilmek istersin? Üç soruyla başlangıç seviyeni tahmin edelim, sonra kartları kaydırarak öğret.</p>

          <div className="mt-8 flex gap-1.5">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className={`h-1 flex-1 rounded-full ${i <= step ? 'bg-ivory' : 'bg-line'}`} />
            ))}
          </div>

          <AnimatePresence mode="wait">
            <motion.div key={step} initial={{ opacity: 0, x: 24 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -24 }} transition={{ duration: 0.25 }} className="mt-8">
              {step < 3 ? (
                <>
                  <p className="text-sm text-mute">Soru {step + 1} / 3</p>
                  <h2 className="mt-1 mb-5 font-display text-2xl">{steps[step].q}</h2>
                  <div className="space-y-2">{steps[step].body}</div>
                  <div className="mt-6 flex justify-between">
                    {step === 0 && study
                      ? <span />
                      : step === 0
                      ? <button onClick={() => { setSkipped(true); setStep(3) }} className="rounded-full px-1 py-3 text-sm text-mute underline decoration-line underline-offset-4 hover:text-ivory">Soruları atla</button>
                      : <button onClick={() => setStep(step - 1)} className="rounded-full px-5 py-3 text-mute">Geri</button>}
                    <button disabled={!steps[step].ok} onClick={() => setStep(step + 1)} className="rounded-full bg-ivory px-6 py-3 font-medium text-wall disabled:opacity-30">Devam</button>
                  </div>
                </>
              ) : (
                user ? <Result user={user} skipped={skipped} study={study} onStart={() => onDone(user)} onBack={() => { setSkipped(false); setStep(skipped ? 0 : 2) }} /> : <p className="text-mute">Seviyen hesaplanıyor…</p>
              )}
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </div>
  )
}

function Result({ user, skipped, onStart, onBack, study }) {
  const pct = ((user.u0 - 1) / 2) * 100
  const layer = Math.round(user.u0)
  return (
    <div>
      <p className="text-sm text-mute">{skipped ? 'Soruları atladın, yeni başlayan seviyesinden başlıyoruz' : 'Başlangıç seviyen'}</p>
      <div className="mt-1 flex items-baseline gap-3">
        <span className="font-display text-6xl font-semibold">{user.u0.toFixed(2)}</span>
        <span className="text-xl text-ivory/80">{LAYERS[layer].tr}</span>
      </div>
      <div className="relative mt-6 h-2 rounded-full bg-gradient-to-r from-[#8cc084] via-[#6fa3e0] to-[#4fbdb0]">
        <motion.div initial={{ left: 0 }} animate={{ left: `${pct}%` }} transition={{ type: 'spring', stiffness: 80, damping: 14 }} className="absolute -top-1.5 h-5 w-5 -translate-x-1/2 rounded-full border-4 border-wall bg-ivory" />
      </div>
      <div className="mt-2 flex justify-between text-xs text-mute"><span>L1 Temel</span><span>L2 Bağlam</span><span>L3 Derin</span></div>
      <p className="mt-6 text-sm leading-relaxed text-mute">
        {study
          ? `Şimdi ${study.total ?? 10} eser göreceksin. Her eser için bağlam kartlarını kaydır ve her kart için sana uygun olup olmadığını söyle. İstediğin an sıradaki esere geçebilirsin.`
          : 'İlk kartlarda öneriler çoğunlukla eserin bilgi grafındaki güçlü bağlantılarına dayanır. Her kaydırmada sistem seni biraz daha tanır ve kartları senin seviyene göre yeniden sıralar.'}
      </p>
      <div className="mt-8 flex justify-between">
        <button onClick={onBack} className="rounded-full px-5 py-3 text-mute">Geri</button>
        <button onClick={onStart} className="rounded-full bg-ivory px-6 py-3 font-medium text-wall">Keşfe başla</button>
      </div>
    </div>
  )
}
