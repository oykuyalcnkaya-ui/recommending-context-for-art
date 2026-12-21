import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import data from './data/mock.json'
import Onboarding from './components/Onboarding'
import ArtworkPage from './components/ArtworkPage'
import { probe, API } from './lib/engine'
import { studyEngine, savedPid } from './lib/study'

// Real-user study: intro (consent + nickname) -> 3 questions -> 10 artworks -> optional rating -> thanks.
// No gallery, graph or user panel, and no "why" explanations, so both groups see exactly the same app.
export default function StudyApp() {
  const [server, setServer] = useState(null)
  const [artworks, setArtworks] = useState(null)
  const [engine, setEngine] = useState(null)
  const [phase, setPhase] = useState('intro')         // intro | onboarding | task | finish | done
  const [state, setState] = useState(null)
  const [cur, setCur] = useState(null)
  const [cards, setCards] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const req = useRef(0)

  useEffect(() => {
    let stop = false
    const tick = async () => {
      const p = await probe(8000)
      if (stop) return
      setServer(p)
      if (!p.ok) { setTimeout(tick, 4000); return }
      fetch(API + '/artworks').then((r) => r.json()).then((d) => !stop && setArtworks(d.artworks))
    }
    tick()
    return () => { stop = true }
  }, [])

  const byQid = useMemo(() => Object.fromEntries((artworks ?? []).map((a) => [a.qid, a])), [artworks])
  const art = byQid[cur]

  useEffect(() => {
    if (phase !== 'task' || !engine || !art) return
    const id = ++req.current
    setBusy(true)
    engine.recommend(art).then((r) => { if (id === req.current) { setCards(r.cards); setState(r.state); setError(null) } })
      .catch((e) => setError(e.message)).finally(() => id === req.current && setBusy(false))
  }, [phase, engine, art])

  const onFeedback = useCallback((card, kind) => {
    if (busy) return
    setCards((cs) => cs.filter((c) => c.code !== card.code))
    setBusy(true)
    const id = ++req.current
    engine.feedback(art, card, kind).then((r) => { if (id === req.current) { setCards(r.cards); setState(r.state); setError(null) } })
      .catch((e) => setError(e.message)).finally(() => id === req.current && setBusy(false))
  }, [engine, art, busy])

  const study = state?.study
  const progress = state?.progress?.[cur] ?? { shown: 0, total: art?.total ?? 5 }
  const onSkip = () => {
    if (busy) return
    if (progress.shown < progress.total) engine.skip(art).catch(() => {})
    if (study && study.index >= study.total) { setPhase('finish'); return }
    if (state?.next?.qid) setCur(state.next.qid)
  }
  useEffect(() => { window.scrollTo(0, 0) }, [cur, phase])

  if (!server?.ok || !artworks)
    return (
      <Shell>
        <p className="text-mute">{server && !server.ok ? 'Sunucu uyanıyor, bu bir dakika sürebilir…' : 'Yükleniyor…'}</p>
      </Shell>
    )

  if (phase === 'intro')
    return (
      <Intro
        saved={savedPid()}
        onStart={(nick) => { setEngine(studyEngine(nick)); setPhase('onboarding') }}
        onResume={(s) => { const e = studyEngine(s.nickname, s); setEngine(e); setCur(s.current ?? s.start); setState({}); setPhase('task') }}
      />
    )
  if (phase === 'onboarding')
    return (
      <div className="h-full overflow-y-auto">
        <Onboarding data={data} engine={engine} study={{ total: 10 }} onDone={(s) => { setState(s); setCur(engine.start); setPhase('task') }} />
      </div>
    )
  if (phase === 'finish') return <Finish engine={engine} onDone={() => setPhase('done')} />
  if (phase === 'done')
    return (
      <Shell>
        <h1 className="font-display text-4xl font-semibold">Teşekkürler!</h1>
        <p className="mt-3 text-mute">Yanıtların kaydedildi. Bu sekmeyi kapatabilirsin.</p>
        <p className="mt-6 text-xs text-mute">Katılımcı kodun: <span className="font-mono text-ivory">{engine.pid}</span></p>
      </Shell>
    )

  if (!art) return <Shell><p className="text-mute">Yükleniyor…</p></Shell>
  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-3 border-b border-line px-4 py-3 sm:px-8">
        <span className="font-display text-xl font-semibold sm:text-2xl">Bağlam</span>
        {study && (
          <div className="ml-auto flex items-center gap-3 text-sm text-mute">
            <span className="hidden sm:inline">Eser {study.index} / {study.total}</span>
            <div className="flex gap-1">
              {Array.from({ length: study.total }, (_, i) => (
                <span key={i} className={`h-1.5 w-4 rounded-full ${i < study.index ? 'bg-ivory' : 'bg-line'}`} />
              ))}
            </div>
          </div>
        )}
      </header>
      {error && <div className="bg-[#e9866a]/15 px-6 py-2 text-sm text-[#e9866a]">Bağlantı sorunu, tekrar dene: {error}</div>}
      <main className="flex min-h-0 min-w-0 flex-1 flex-col overflow-x-hidden overflow-y-auto lg:overflow-hidden">
        <ArtworkPage art={art} cards={cards} progress={progress} busy={busy} onFeedback={onFeedback}
          next={byQid[state?.next?.qid]} nextReason={state?.next?.reason} onSkip={onSkip} study={study ?? { index: 1, total: 10 }} />
      </main>
    </div>
  )
}

function Shell({ children }) {
  return <div className="grid h-full place-items-center px-6"><div className="w-full max-w-md text-center">{children}</div></div>
}

function Intro({ saved, onStart, onResume }) {
  const [nick, setNick] = useState('')
  const [ok, setOk] = useState(false)
  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto flex min-h-full max-w-lg flex-col justify-center px-6 py-10">
        <h1 className="font-display text-5xl leading-[1.05] font-semibold">Bağlam</h1>
        <p className="mt-2 text-lg text-ivory/80">Sanat eserlerini anlamak için bağlam önerileri</p>
        <div className="mt-6 space-y-3 text-[15px] leading-relaxed text-mute">
          <p>Bu kısa çalışma, VBA343E Öneri Sistemleri dersi projesi için yapılıyor. Yaklaşık <b className="text-ivory">10 dakika</b> sürer.</p>
          <p>Önce 3 kısa soru, sonra <b className="text-ivory">10 tablo</b> göreceksin. Her tablo için birkaç bağlam kartı çıkacak (ressam, akım, tarih, teknik…). Her kartı kaydır ya da düğmelerle değerlendir: <i>Tam bana göre</i>, <i>Daha derine</i>, <i>Geç</i>, <i>Çok basit</i>, <i>Önce temeller</i>. Sıkılırsan kartları bitirmeden sonraki esere geçebilirsin.</p>
          <p>Ad, e-posta ya da giriş istenmez. Yalnızca yanıtların ve hangi kartı ne zaman değerlendirdiğin, rastgele bir kodla anonim olarak kaydedilir ve yalnızca bu ders projesinde kullanılır. İstediğin an bırakabilirsin.</p>
        </div>
        <label className="mt-6 block text-sm text-mute">Takma ad (isteğe bağlı, gerçek adını yazma)
          <input value={nick} onChange={(e) => setNick(e.target.value)} maxLength={40} placeholder="ör. mavi-kedi"
            className="mt-1.5 w-full rounded-2xl border border-line bg-wall-2 px-4 py-3 text-ivory outline-none focus:border-mute" />
        </label>
        <label className="mt-4 flex items-start gap-3 text-sm text-ivory/90">
          <input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} className="mt-1 h-4 w-4 accent-[#8cc084]" />
          18 yaşından büyüğüm, açıklamayı okudum ve katılmayı kabul ediyorum.
        </label>
        <button disabled={!ok} onClick={() => onStart(nick.trim() || null)} className="mt-6 rounded-full bg-ivory px-6 py-3 font-medium text-wall disabled:opacity-30">Başla</button>
        {saved?.pid && saved?.start && (
          <button onClick={() => onResume(saved)} className="mt-3 text-sm text-mute underline decoration-line underline-offset-4 hover:text-ivory">
            Yarım kalan çalışmana devam et
          </button>
        )}
      </div>
    </div>
  )
}

function Finish({ engine, onDone }) {
  const [u, setU] = useState(null)
  const [comment, setComment] = useState('')
  const [sending, setSending] = useState(false)
  const [err, setErr] = useState(null)
  const send = () => {
    setSending(true)
    engine.finish(u, comment).then(onDone).catch((e) => { setErr(e.message); setSending(false) })
  }
  return (
    <Shell>
      <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="text-left">
        <p className="text-sm text-mute">Son adım (isteğe bağlı)</p>
        <h1 className="mt-1 font-display text-3xl">Kartlar ne kadar faydalıydı?</h1>
        <div className="mt-6 grid grid-cols-5 gap-2">
          {[1, 2, 3, 4, 5].map((v) => (
            <button key={v} onClick={() => setU(v)} className={`rounded-2xl border py-4 text-lg font-medium ${u === v ? 'border-ivory bg-ivory text-wall' : 'border-line bg-wall-2 hover:border-mute'}`}>{v}</button>
          ))}
        </div>
        <div className="mt-2 flex justify-between text-xs text-mute"><span>Hiç faydalı değil</span><span>Çok faydalı</span></div>
        <label className="mt-6 block text-sm text-mute">Yorumun (isteğe bağlı)
          <textarea value={comment} onChange={(e) => setComment(e.target.value)} rows={3} maxLength={2000}
            className="mt-1.5 w-full rounded-2xl border border-line bg-wall-2 px-4 py-3 text-ivory outline-none focus:border-mute" />
        </label>
        {err && <p className="mt-3 text-sm text-[#e9866a]">Gönderilemedi, tekrar dene. ({err})</p>}
        <button disabled={sending} onClick={send} className="mt-6 w-full rounded-full bg-ivory px-6 py-3 font-medium text-wall disabled:opacity-40">{sending ? 'Gönderiliyor…' : 'Bitir'}</button>
      </motion.div>
    </Shell>
  )
}
