"""Bağlam demo backend: serves the FINAL model with the graph-motif feedback loop to the React app,
for every artwork in the 1,200 CSV (1,112 artworks with context cards).

Run (from this folder):
    pip install -r requirements.txt
    uvicorn app:app --port 8000

On first start it fetches titles / years / image names from Wikidata in the background and caches them in
data/artwork_meta.json (about a minute; `python meta.py` does the same by hand). Until then artworks show
their CSV title without an image. Set BAGLAM_NO_FETCH=1 to skip the fetch.

Model pieces (nothing in final/, feedback/ or ablation/ is changed, they are imported):
    final/final_model_v2.py     FINAL_V2 settings, final_prior_v2() (click-learned type prior), start_level()
    feedback/feedback_motifs.py MotifModel + Session (seen filter, 5 events, type taste, graph motifs, explain())
"""
import json
import os
import re
import random
import time
import sys
import threading
import uuid
from pathlib import Path
from typing import Literal, Optional

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app_paths import CARDS_CSV, CURATED_JSON, ROOT
import meta
import study

for p in (ROOT / "final", ROOT / "feedback", ROOT / "ablation"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import ablation_study as ab                     # noqa: E402  cells H + J + K (data loading, lambda)
import feedback_motifs as fm                    # noqa: E402  cell O (Session, motifs)
# Final model v2: v1 + click-learned type prior (final/final_model_v2.py, weights final/type_prior_clicks.csv).
# To go back to v1: from final_model import FINAL, final_prior, start_level
from final_model_v2 import FINAL_V2 as FINAL, final_prior_v2 as final_prior, start_level, TYPE_W  # noqa: E402
MODEL_VERSION = "final v2 (click-learned type prior)" if TYPE_W else "final v2 WITHOUT type weights (type_prior_clicks.csv missing)"

VARY = os.environ.get("BAGLAM_VARY", "1") == "1"         # see DemoSession.vary
ERA_W = float(os.environ.get("BAGLAM_ERA_W", "0.05"))     # period spread in suggest_next
LIKED_IN_A_ROW = os.environ.get("BAGLAM_LIKED_IN_A_ROW", "1") == "1"
VARY_FRESH = VARY and os.environ.get("BAGLAM_VARY_FRESH", "0") == "1"   # off: it cancelled the ON-group taste effect
VARY_NEXT = VARY and os.environ.get("BAGLAM_VARY_NEXT", "1") == "1"   # period / fresh-context terms in suggest_next
L3_SLOT = os.environ.get("BAGLAM_L3_SLOT", "1") == "1"   # see DemoSession.l3_slot (user chose on, 2026-12-22)
CARDS_PER_ARTWORK = fm.K                         # 5, as in the evaluation
# Generic material cards (oil paint, canvas, panel) are not shown in the app (BAGLAM_HIDE_GENERIC=0 shows them).
HIDE_GENERIC = os.environ.get("BAGLAM_HIDE_GENERIC", "1") != "0"
# After this many "Not interested" on one context (e.g. Victorian era), its cards are no longer shown (0 = never).
NOT_INTERESTED_HIDE = int(os.environ.get("BAGLAM_NOT_INTERESTED_HIDE", 2)) or 10**9
SESSION_KEYS = ("lam0", "lam_min", "decay", "lam_fixed", "sigma_l", "gamma_div", "max_per_type",
                "eta_global", "eta_local", "generic_rule")

# ------------------------------------------------------------------ model (loaded once)
df = ab.load_cards(CARDS_CSV)
model = fm.MotifModel(df, cfg={k: FINAL[k] for k in ("hub_beta", "prior_col", "a_text", "hop_era")})
model.prior = final_prior(df, FINAL)            # v2 prior: v1 (min-max, no ArtEmis, hub beta 0.75) x w_click(type)
SESSION_CFG = {k: FINAL[k] for k in SESSION_KEYS}
ART_QIDS = list(model.rows)                      # 1,112 artworks
ART_INDEX = {q: i for i, q in enumerate(ART_QIDS)}

# Curated: the 9 survey artworks with Turkish card texts and bundled images
CURATED_APP = json.loads(CURATED_JSON.read_text(encoding="utf-8"))
CURATED = {a["qid"]: a for a in CURATED_APP["artworks"]}
# The app is in English (user request 2026-12-21): card texts come from the CSV (English Wikipedia leads).
# The Turkish survey texts in CURATED are no longer shown; TR_LABEL stays empty so labels are English.
TR_CARD = {}
TR_LABEL = {}

# English Wikipedia article titles (Wikidata sitelinks, cached in data/enwiki.json) for "Read on Wikipedia"
_ENWIKI_JSON = Path(__file__).resolve().parent / "data" / "enwiki.json"
ENWIKI = json.loads(_ENWIKI_JSON.read_text(encoding="utf-8")) if _ENWIKI_JSON.exists() else {}


# Fuller display texts for context cards whose stored summary is only a few words (English Wikipedia leads,
# fetched by demo/scripts/fill_thin_texts.py). Display only: the model's scores use the precomputed
# S_text / S_PPR columns, never this text, so rankings and evaluation numbers do not change.
_OVERRIDE_JSON = Path(__file__).resolve().parent / "data" / "card_text_override.json"
CARD_TEXT = json.loads(_OVERRIDE_JSON.read_text(encoding="utf-8")) if _OVERRIDE_JSON.exists() else {}


def wiki_url(qid):
    """English Wikipedia article of a Wikidata item; without a cached title, Wikidata's redirect page."""
    import urllib.parse as _u
    t = ENWIKI.get(qid)
    if t:
        return "https://en.wikipedia.org/wiki/" + _u.quote(t.replace(" ", "_"))
    if qid in ENWIKI:                       # known to have no English article
        return "https://www.wikidata.org/wiki/" + qid
    return "https://www.wikidata.org/wiki/Special:GoToLinkedPage/enwiki/" + qid

first = df.sort_values("hop_distance").groupby("artwork_qid")
CSV_TITLE = first["artwork_label"].first().to_dict()
ARTIST = (df[df["relation_type"] == "Artist"].sort_values("hop_distance")
          .groupby("artwork_qid")["context_label"].first().to_dict())
N_CONTEXT = df.groupby("artwork_qid").size().to_dict()

# ------------------------------------------------------------------ artwork metadata (Wikidata, cached)
META = meta.load_cache()
META_STATUS = {"cached": len(META), "running": False}


def _fetch_meta():
    META_STATUS["running"] = True
    try:
        meta.fetch(ART_QIDS, cache=META, progress=lambda n: META_STATUS.update(cached=n))
    finally:
        META_STATUS["running"] = False


if os.environ.get("BAGLAM_NO_FETCH") != "1" and any(q not in META for q in ART_QIDS):
    threading.Thread(target=_fetch_meta, daemon=True).start()


N_SHOWABLE = {q: int(sum(1 for r in model.rows[q] if not (HIDE_GENERIC and model.generic[int(r)]))) for q in model.rows}


def artwork_summary(q):
    c, m = CURATED.get(q), META.get(q, {})
    image = c["image"] if c else (meta.commons_url(m["image_file"]) if m.get("image_file") else None)
    fallback = meta.filepath_url(m["image_file"]) if (not c and m.get("image_file")) else None
    return dict(
        qid=q, title=m.get("title_en") or CSV_TITLE.get(q, q), wiki=wiki_url(q),
        title_en=m.get("title_en") or CSV_TITLE.get(q, q), artist=(c or {}).get("artist") or ARTIST.get(q, ""),
        year=(c or {}).get("year") or m.get("year") or "", image=image, image_fallback=fallback, local=bool(c), curated=bool(c),
        movement=model.art_mov.get(q, "unknown"), n_context=N_SHOWABLE[q],
        total=min(CARDS_PER_ARTWORK, N_SHOWABLE[q]),
    )


# ------------------------------------------------------------------ artwork-artwork similarity (shared contexts)
# idf-weighted shared non-generic context nodes; used for the neighbourhood graph, the collection map and
# the "next artwork" suggestion. Generic hubs (oil paint, canvas) are left out, as in the motif walk.
_keep = ~model.generic
_a = np.array([ART_INDEX[q] for q in df["artwork_qid"]])
B = np.zeros((len(ART_QIDS), len(model.nodes)))
B[_a[_keep], model.node_id[_keep]] = 1.0
_deg = B.sum(axis=0)
IDF = np.where(_deg > 0, np.log((len(ART_QIDS) + 1) / (_deg + 1)), 0.0)
SIM = (B * IDF) @ (B * IDF).T
np.fill_diagonal(SIM, 0.0)
# the same without Artist nodes (for the next-artwork choice) and per-artwork arrays used there
_noart = _keep & (df["relation_type"] != "Artist").to_numpy()
B_NOART = np.zeros_like(B)
B_NOART[_a[_noart], model.node_id[_noart]] = 1.0
SIM_NOART = (B_NOART * IDF) @ (B_NOART * IDF).T
np.fill_diagonal(SIM_NOART, 0.0)
ART_ARTIST = np.array([ARTIST.get(q, "") or f"?{q}" for q in ART_QIDS])
ART_MOV = np.array([model.art_mov.get(q, "unknown") for q in ART_QIDS])
def _year(q):
    y = (META.get(q) or {}).get("year") or (CURATED.get(q) or {}).get("year")
    try:
        return float(str(y)[:5])
    except (TypeError, ValueError):
        return np.nan


ART_YEAR = np.array([_year(q) for q in ART_QIDS])
B_ALL = np.zeros((len(ART_QIDS), len(model.nodes)))   # artwork x context, every card (for tour variety)
B_ALL[_a, model.node_id] = 1.0
N_CTX_ART = B_ALL.sum(axis=1)
NODE_INDEX = {c: j for j, c in enumerate(model.nodes)}
HAS_IMAGE = np.array([bool((META.get(q) or {}).get("image_file")) or q in CURATED for q in ART_QIDS])


def neighbours(q, k):
    """Most related artworks by shared contexts, NOT counting the artist (the artist node dominated the
    similarity, so the graph and the map only showed the same painter's other works)."""
    i = ART_INDEX[q]
    order = np.argsort(-SIM_NOART[i])[:k]
    return [(ART_QIDS[j], float(SIM_NOART[i, j])) for j in order if SIM_NOART[i, j] > 0]


def shared_label(q1, q2):
    """The most specific context two artworks share (for 'why this next artwork')."""
    both = B_NOART[ART_INDEX[q1]] * B_NOART[ART_INDEX[q2]] * IDF     # prefer a non-artist context
    if both.max() <= 0:
        both = B[ART_INDEX[q1]] * B[ART_INDEX[q2]] * IDF
    if both.max() <= 0:
        return None
    qid = model.nodes[int(np.argmax(both))]
    return TR_LABEL.get(qid) or model.node_label.get(qid, qid)


# ------------------------------------------------------------------ cards
RELATION_TR = {   # one "why it's here" line per relation type (English versions of the survey templates)
    "Artist": "The artist who made this work: {x}.",
    "Genre": "The genre of this work: {x}.",
    "ArtMovement": "This work belongs to the {x} movement.",
    "MainSubject": "Part of what this work shows or is about: {x}.",
    "MaterialTechnique": "A material or technique used in this work: {x}.",
    "HistoricalContext": "Historical context of this work: {x}.",
    "CulturalInfluence": "The painter of this work, {artist}, was influenced by {x}.",
}
RELATION_TR_2HOP = {"Genre": "A style linked to this work two steps away in the knowledge graph: {x}."}
RELATION_OVERRIDE = {   # Wikidata lists Expressionism as a "genre" of The Starry Night; it is a later movement
    ("Q45585", "Q80113"): "A later movement that Van Gogh is seen as a forerunner of: Expressionism.",
}


_PAREN_GAPS = [(re.compile(r"\(\s*[;,]\s*"), "("), (re.compile(r"\s*\(\s*\)"), ""), (re.compile(r"\s{2,}"), " "), (re.compile(r"\s+;"), ";")]


def tidy_text(text):
    """Wikipedia leads lose audio/respelling bits, leaving "( ; Spanish: ...)" or "( )": tidy those up."""
    for rx, rep in _PAREN_GAPS:
        text = rx.sub(rep, text)
    return text.strip()


def card_payload(s, art, part):
    """One card: Turkish texts when the survey has them, otherwise template + English Wikipedia summary."""
    row = int(part["row"])
    r = df.loc[row]
    tr = TR_CARD.get((art, r["context_qid"]))
    if tr:
        label, relation, summary, lang = tr["label"], tr["relation"], tr["summary"], "tr"
    else:
        label = r["context_label"]
        tmpl = RELATION_TR_2HOP.get(r["relation_type"]) if r["hop_distance"] >= 2 else None
        tmpl = tmpl or RELATION_TR.get(r["relation_type"], "{x}")
        # influence cards and cards reached through the painter carry their own sentence, written from the
        # directed graph path (influence_cards/influence_graph.py)
        own = r.get("relation_sentence")
        relation = (RELATION_OVERRIDE.get((art, r["context_qid"])) or (own if isinstance(own, str) and own else None)
                    or tmpl.format(x=label, artist=ARTIST.get(art, "the painter")))
        summary = str(r.get("summary_card") or "")
        summary = summary.split(": ", 1)[1] if summary.startswith(f"{label}: ") else summary
        o = CARD_TEXT.get(r["context_qid"])
        if o and len(o["text"].split()) > len(summary.split()):
            summary = o["text"]
        summary = tidy_text(summary)
        lang = "en"
    return dict(
        code=str(row), row=row, context_qid=r["context_qid"], label=label, type=r["relation_type"],
        layer=int(r["layer"]), hop=int(r["hop_distance"]), relation=relation, summary=summary, lang=lang,
        wiki=wiki_url(r["context_qid"]),
        because=s.explain(row),
        why=dict(score=float(part["score"]), prior=float(part["prior"]), depth=float(part["depth"]),
                 base=float(part["base"]), taste=float(part["taste"]), motif=float(part["motif"]),
                 repeat=float(part["repeat"]), lam=float(ab.lam_of(s.cfg, s.n)), u=s.u_eff(art)),
    )


# ------------------------------------------------------------------ sessions (in memory)
class DemoSession:
    def __init__(self, answers, feedback_on=True):
        self.feedback_on = feedback_on
        self.s = model.session(u0=start_level(answers, FINAL), cfg=dict(SESSION_CFG, feedback=feedback_on))
        self.u0 = self.s.u_global
        self.current = None
        self.visited = []               # artworks opened, in order
        self.shown = {}                 # artwork -> card rows the user reacted to
        self.limit = {}                 # artwork -> cards allowed (5, +5 per "Show more cards")
        self.not_interested = {}        # context qid -> "Not interested" count; at NOT_INTERESTED_HIDE its cards stop appearing
        self.history = [dict(n=0, u=self.u0)]
        self.log = []
        self.last_rank = {}             # row -> (rank, score parts) of the last list sent to the app

    def enter(self, art):
        """Moving to another artwork ends the previous one (n += 1), as in Session.next_artwork()."""
        if art == self.current:
            return
        if self.current is not None and self.shown.get(self.current):
            self.s.next_artwork()
        self.current = art
        if art not in self.visited:
            self.visited.append(art)

    def available(self, art):
        """Cards this artwork can still show: minus contexts the person marked Not interested (unless already seen)."""
        dropped = {c for c, n in self.not_interested.items() if n >= NOT_INTERESTED_HIDE}
        if not dropped:
            return N_SHOWABLE[art]
        seen = set(self.shown.get(art, []))
        gone = sum(1 for r in model.rows[art] if int(r) not in seen and df.at[int(r), "context_qid"] in dropped
                   and not (HIDE_GENERIC and model.generic[int(r)]))
        return N_SHOWABLE[art] - gone

    def total(self, art):
        return min(self.limit.get(art, CARDS_PER_ARTWORK), self.available(art))

    def ranked(self, art):
        left = self.total(art) - len(self.shown.get(art, []))
        if left <= 0:
            return []
        _, parts = self.s.rank(art, k=None)            # all unseen cards, best first (greedy MMR)
        if HIDE_GENERIC and not parts.empty:
            parts = parts[~model.generic[parts["row"].astype(int).to_numpy()]]
        dropped = {c for c, n in self.not_interested.items() if n >= NOT_INTERESTED_HIDE}
        if dropped and not parts.empty:
            parts = parts[~df.loc[parts["row"].astype(int), "context_qid"].isin(dropped).to_numpy()]
        parts = self.vary(art, parts, left)
        parts = self.l3_slot(art, parts)
        cards = [card_payload(self.s, art, p) for _, p in parts.head(left).iterrows()]
        self.last_rank = {c["row"]: (i + 1, c["why"]) for i, c in enumerate(cards)}
        return cards

    def liked_contexts(self):
        """Contexts the person gave positive feedback (Good fit / More detail). Empty when feedback is off."""
        return {model.nodes[j] for j, w in self.s.node_w.items() if w > 0}

    def vary(self, art, parts, left):
        """Tour variety (display rule, identical for both study groups; off with BAGLAM_VARY=0): a context card
        the person already saw on the previous artwork, or on 2 earlier artworks, is moved behind the others,
        so it only comes back when this artwork has nothing else left. Stops e.g. "Romanticism" showing up on
        artwork after artwork. The model's scores are unchanged; this only reorders what is displayed."""
        if not VARY or parts.empty:
            return parts
        prev = self.visited[self.visited.index(art) - 1] if art in self.visited and self.visited.index(art) > 0 else None
        last = {df.at[r, "context_qid"] for r in self.shown.get(prev, [])} if prev else set()
        count = {}
        for a_, rows in self.shown.items():
            if a_ == art:
                continue
            for c_ in {df.at[r, "context_qid"] for r in rows}:
                count[c_] = count.get(c_, 0) + 1
        ctx = df.loc[parts["row"].astype(int), "context_qid"].to_numpy()
        liked = self.liked_contexts()          # liked themes may come back, on up to 3 artworks
        tired = np.array([(c_ in last and not LIKED_IN_A_ROW) or count.get(c_, 0) >= (3 if c_ in liked else 2)
                          if c_ in liked else ((c_ in last) or count.get(c_, 0) >= 2) for c_ in ctx])
        if not tired.any():
            return parts
        order = list(np.flatnonzero(~tired)) + list(np.flatnonzero(tired))
        return parts.iloc[order]

    def l3_slot(self, art, parts):
        """Depth guarantee (on unless BAGLAM_L3_SLOT=0). It reacts to swipes, so it is part of the feedback
        loop and runs only when feedback is on (the study OFF group never gets it).
        Normally the order is the model's own (user level + prior + feedback). Only when the person keeps
        asking for depth on this artwork (at least 2 swipes so far, and more than half of them "More detail")
        and no L3 card has been shown here yet, the best-ranked L3 card is placed so that it is shown at the
        latest as the artwork's last (5th) card. Without this, L3 cards can stay out of the 5 cards, because the
        click-learned type prior gives technique and influence cards ~1% weight."""
        if not L3_SLOT or not self.feedback_on or parts.empty:   # reacts to swipes: feedback-ON only
            return parts
        shown = self.shown.get(art, [])
        if len(shown) < 2 or any(int(df.at[r, "layer"]) == 3 for r in shown):
            return parts
        ev = [e["event"] for e in self.s.log if df.at[int(e["row"]), "artwork_qid"] == art]
        if sum(e == "deep_dive" for e in ev) * 2 <= len(ev):
            return parts
        left = self.total(art) - len(shown)
        layers = df.loc[parts["row"].astype(int), "layer"].to_numpy()
        idx = np.flatnonzero(layers == 3)
        target = left - 1                              # the artwork's last card
        if not len(idx) or idx[0] <= target:
            return parts
        order = list(range(len(parts)))
        order.insert(target, order.pop(int(idx[0])))
        return parts.iloc[order]

    def suggest_next(self, art):
        """Next artwork: related to this one through shared contexts (not counting the artist, which made the
        tour stay with one painter) and, once the user has given feedback, to the learned motifs.
        Never the same artist as now, a penalty for artists already seen, a bonus for another movement,
        and only artworks with an image when there are any. Same rule for both study groups; only the motif
        term differs, because only the feedback-ON group learns motifs."""
        sim = SIM_NOART[ART_INDEX[art]]
        score = sim / (sim.max() or 1)
        v = self.s.motif_vector()
        if v is not None:
            aff = (B_NOART * np.clip(v, 0, None)).sum(axis=1) / np.maximum(B_NOART.sum(axis=1), 1)
            score = score + aff / (aff.max() or 1)
        mov = model.art_mov.get(art)
        score = score + 0.4 * (ART_MOV != mov)
        seen_artists = {ARTIST.get(q) for q in self.visited} - {None, ""}
        score = score - 2.0 * np.isin(ART_ARTIST, list(seen_artists))
        from collections import Counter
        movs = Counter(model.art_mov.get(q, "unknown") for q in self.visited)
        movs.pop("unknown", None)
        for m_, k_ in movs.items():                    # spread the tour over movements
            score = score - 0.3 * k_ * (ART_MOV == m_)
        score = score - 5.0 * (ART_ARTIST == ARTIST.get(art, "?"))
        if VARY_NEXT:                                  # spread the tour over periods (±40 years of earlier stops)
            yrs = [ART_YEAR[ART_INDEX[q]] for q in self.visited if not np.isnan(ART_YEAR[ART_INDEX[q]])]
            if yrs:
                near = sum(np.abs(ART_YEAR - y) <= 40 for y in yrs)
                score = score - ERA_W * np.nan_to_num(near)
        if VARY_FRESH:                                 # prefer artworks with enough new contexts to show
            seen_ctx = {df.at[r, "context_qid"] for rows in self.shown.values() for r in rows} - self.liked_contexts()
            if seen_ctx:
                seen_vec = np.zeros(len(model.nodes))
                seen_vec[[NODE_INDEX[c_] for c_ in seen_ctx if c_ in NODE_INDEX]] = 1.0
                old = (B_ALL @ seen_vec)
                fresh = N_CTX_ART - old
                score = score - 0.8 * (fresh < CARDS_PER_ARTWORK) - 0.4 * old / np.maximum(N_CTX_ART, 1)
        earlier = [ART_INDEX[q] for q in self.visited if q != art]
        if earlier:                                    # MMR over artworks: move away from earlier stops
            red = SIM_NOART[earlier].max(axis=0)
            score = score - 0.6 * red / (red.max() or 1)
        score = score - 5.0 * ~HAS_IMAGE
        for q in set(self.visited) | {art}:
            score[ART_INDEX[q]] = -np.inf
        q = ART_QIDS[int(np.argmax(score))]
        return dict(qid=q, reason=shared_label(art, q))

    def motifs(self, k=8):
        v = self.s.motif_vector()
        if v is None:
            return []
        out = []
        for j in np.argsort(-v)[:k]:
            if v[j] > 0:
                c = model.nodes[j]
                out.append(dict(label=TR_LABEL.get(c, model.node_label.get(c, c)), w=float(v[j])))
        return out

    def state(self, art):
        s = self.s
        mov = model.art_mov.get(art, "unknown")
        return dict(
            u0=self.u0, u_global=s.u_global, u_eff=s.u_eff(art), movement=mov,
            local=s.delta.get(mov, 0.0), lam=float(ab.lam_of(s.cfg, s.n)), n=s.n, n_feedback=len(self.log),
            p_type={str(t): float(p) for t, p in zip(model.types, s.p_type)},
            motifs=self.motifs(),
            history=self.history[-40:], log=self.log[:30],
            progress={a: dict(shown=len(self.shown.get(a, [])), total=self.total(a), available=self.available(a))
                      for a in {*self.shown, art}},
            seen_contexts={a: [df.at[r, "context_qid"] for r in rows] for a, rows in self.shown.items()},
            visited=self.visited, next=self.suggest_next(art),
        )


SESSIONS: dict[str, DemoSession] = {}


def apply_feedback(d, art, row, event):
    """One swipe. With feedback OFF (study control group) Session.feedback() only marks the card as seen."""
    d.enter(art)
    before = d.s.u_eff(art)
    d.s.feedback(row, event)                         # seen filter + depth, type taste, node motif updates
    d.s._nodes_this_art.add(int(model.node_id[row]))
    d.shown.setdefault(art, []).append(row)
    if event == "pass" and d.feedback_on:            # "Not interested" (feedback-ON sessions only)
        c = df.at[row, "context_qid"]
        d.not_interested[c] = d.not_interested.get(c, 0) + 1
    after = d.s.u_eff(art)
    d.history.append(dict(n=len(d.history), u=after))
    r = df.loc[row]
    d.log.insert(0, dict(n=len(d.history), card=TR_LABEL.get(r["context_qid"], r["context_label"]),
                         type=r["relation_type"], layer=int(r["layer"]), kind=event, before=before, after=after))


def get_session(sid):
    if sid not in SESSIONS:
        raise HTTPException(404, "Unknown session; call /onboard first.")
    return SESSIONS[sid]


def check_art(art):
    if art not in ART_INDEX:
        raise HTTPException(404, f"Unknown artwork {art}")


print(f"ArtContext API ({MODEL_VERSION}): {len(ART_QIDS)} artworks, {len(df)} cards loaded from {CARDS_CSV.name}. "
      f"Metadata cached for {len(META)}/{len(ART_QIDS)}"
      + (" (downloading the rest in the background)." if META_STATUS["running"] else "."), flush=True)
print("Check: http://127.0.0.1:8000/health  |  app: cd demo/frontend && npm run dev  ->  http://localhost:5173", flush=True)

# ------------------------------------------------------------------ API
app = FastAPI(title="ArtContext demo API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class OnboardIn(BaseModel):
    q1: Optional[int] = None            # familiarity 1-3
    q2: Optional[int] = None            # movement quiz correct 0/1
    q3: Optional[int] = None            # preferred depth 1-3


class FeedbackIn(BaseModel):
    session_id: str
    artwork: str
    row: int
    event: Literal["need_basics", "too_basic", "just_right", "deep_dive", "pass"]


@app.get("/health")
def health():
    return dict(ok=True, model=MODEL_VERSION, cards=len(df), artworks=len(ART_QIDS), contexts=len(model.nodes),
                metadata=dict(cached=len(META), with_image=sum(1 for v in META.values() if v.get("image_file")),
                              fetching=META_STATUS["running"]))


@app.get("/artworks")
def artworks():
    """Every artwork (summary only); the 9 survey artworks first."""
    order = [q for q in CURATED if q in ART_INDEX] + [q for q in ART_QIDS if q not in CURATED]
    return dict(artworks=[artwork_summary(q) for q in order], quiz=CURATED_APP.get("quiz"),
                metadata_ready=not META_STATUS["running"])


@app.get("/graph")
def graph(artwork: str, k: int = 10, per_neighbour: int = 4):
    """Neighbourhood of one artwork: its contexts, its k most related artworks (by shared contexts) and
    the contexts they share with it, plus a few of each neighbour's strongest contexts."""
    check_art(artwork)
    arts = [(artwork, None)] + neighbours(artwork, k)
    pairs = set()
    for r in model.rows[artwork]:
        pairs.add(int(r))
    mine = set(df.loc[model.rows[artwork], "context_qid"])
    for q, _ in arts[1:]:
        rows = model.rows[q]
        shared = [int(r) for r in rows if df.at[r, "context_qid"] in mine]
        top = sorted((int(r) for r in rows if not model.generic[r]), key=lambda r: -model.prior[r])[:per_neighbour]
        pairs.update(shared + top)
    ctx = {}
    links = []
    for r in sorted(pairs):
        row = df.loc[r]
        c = row["context_qid"]
        n = ctx.setdefault(c, dict(id=c, kind="ctx", label=TR_LABEL.get(c, row["context_label"]),
                                   type=row["relation_type"], layer=int(row["layer"]), prior=0.0,
                                   generic=bool(model.generic[r]), owners=[]))
        n["prior"] = max(n["prior"], float(model.prior[r]))
        n["owners"].append(row["artwork_qid"])
        links.append(dict(source=row["artwork_qid"], target=c, layer=int(row["layer"]), owner=row["artwork_qid"]))
    art_nodes = [dict(artwork_summary(q), id=q, kind="art", sim=s) for q, s in arts]
    return dict(nodes=art_nodes + list(ctx.values()), links=links)


# Context -> card types per artwork (no Artist rows), to say which kinds of context two linked artworks share.
# Very common contexts (oil paint, canvas, ...: on more than 20% of artworks) are left out, or every link would share them.
_ART_CTX = {}
_n_art = df.groupby("context_qid")["artwork_qid"].nunique()
_hub = set(_n_art[_n_art > 0.2 * df["artwork_qid"].nunique()].index)
for _q, _c, _t in df.loc[(df["relation_type"] != "Artist") & ~df["context_qid"].isin(_hub), ["artwork_qid", "context_qid", "relation_type"]].itertuples(index=False):
    _ART_CTX.setdefault(_q, {}).setdefault(_c, set()).add(_t)


def shared_types(q1, q2):
    a, b = _ART_CTX.get(q1, {}), _ART_CTX.get(q2, {})
    return sorted(set().union(*[a[c] | b[c] for c in a.keys() & b.keys()])) if a and b else []


@app.get("/collection")
def collection(k: int = 3):
    """All artworks as one map: each artwork linked to its k most related artworks."""
    nodes = [dict(id=q, kind="art", title=artwork_summary(q)["title"], artist=ARTIST.get(q, ""),
                  movement=model.art_mov.get(q, "unknown")) for q in ART_QIDS]
    seen, links = set(), []
    for q in ART_QIDS:
        for q2, s in neighbours(q, k):
            key = tuple(sorted((q, q2)))
            if key not in seen:
                seen.add(key)
                links.append(dict(source=q, target=q2, w=s, types=shared_types(q, q2)))
    movs = df.groupby("movement")["artwork_qid"].nunique().sort_values(ascending=False)
    return dict(nodes=nodes, links=links, movements=[dict(name=m, n=int(n)) for m, n in movs.items()])


# Favourites: "more like the artworks you liked", by shared artist, movement or historical context.
# Only for browsing; it does not change the card ranking.
_FAV_TYPES = {"artist": "Artist", "movement": "ArtMovement", "history": "HistoricalContext"}
_by_type_ctx = {k: {} for k in _FAV_TYPES}
_art_type_ctx = {k: {} for k in _FAV_TYPES}
for _k, _t in _FAV_TYPES.items():
    _sub = df[(df["relation_type"] == _t) & ((_t != "Artist") | (df["hop_distance"] == 1))]
    for _q, _c, _l in _sub[["artwork_qid", "context_qid", "context_label"]].itertuples(index=False):
        _by_type_ctx[_k].setdefault(_c, set()).add(_q)
        _art_type_ctx[_k].setdefault(_q, {})[_c] = _l


@app.get("/favorites/suggest")
def favorites_suggest(q: str, k: int = 8):
    favs = [x for x in q.split(",") if x in ART_INDEX][:50]
    out = {}
    for kind in _FAV_TYPES:
        per_fav = []
        for f in reversed(favs):                          # newest favourite first
            score, why = {}, {}
            for c, label in _art_type_ctx[kind].get(f, {}).items():
                arts = _by_type_ctx[kind][c]
                w = 1.0 / np.log(2 + len(arts))          # rarer shared contexts count more
                for a in arts:
                    if a in favs:
                        continue
                    score[a] = score.get(a, 0) + w
                    if w >= why.get(a, ("", 0))[1]:
                        why[a] = (label, w)
            ranked = sorted(score, key=lambda a: (not HAS_IMAGE[ART_INDEX[a]], -score[a]))
            per_fav.append([(a, why[a][0], f) for a in ranked])
        picked, seen = [], set()
        for rnd in range(max((len(x) for x in per_fav), default=0)):   # take turns between favourites
            for lst in per_fav:
                if rnd < len(lst) and lst[rnd][0] not in seen and len(picked) < k:
                    seen.add(lst[rnd][0]); picked.append(lst[rnd])
            if len(picked) >= k:
                break
        out[kind] = [dict(artwork_summary(a), because=lab, liked=artwork_summary(f)["title"]) for a, lab, f in picked]
    return out


@app.post("/onboard")
def onboard(body: OnboardIn):
    answers = None if body.q1 is None else (body.q1, body.q2 or 0, body.q3 or 1)
    sid = uuid.uuid4().hex
    SESSIONS[sid] = DemoSession(answers)
    start = next(q for q in CURATED if q in ART_INDEX)
    return dict(session_id=sid, state=SESSIONS[sid].state(start))


@app.get("/recommend")
def recommend(session_id: str, artwork: str):
    check_art(artwork)
    d = get_session(session_id)
    d.enter(artwork)
    return dict(cards=d.ranked(artwork), state=d.state(artwork))


class MoreIn(BaseModel):
    session_id: str
    artwork: str


@app.post("/more")
def more_cards(body: MoreIn):
    """Five more cards for this artwork (up to all of its cards)."""
    check_art(body.artwork)
    d = get_session(body.session_id)
    d.limit[body.artwork] = d.total(body.artwork) + CARDS_PER_ARTWORK
    return dict(cards=d.ranked(body.artwork), state=d.state(body.artwork))


@app.post("/feedback")
def feedback(body: FeedbackIn):
    check_art(body.artwork)
    d = get_session(body.session_id)
    d.enter(body.artwork)
    if body.row not in set(model.rows[body.artwork].tolist()):
        raise HTTPException(400, "This card does not belong to the artwork.")
    if body.row in d.s.seen:
        raise HTTPException(409, "Feedback for this card was already given.")
    apply_feedback(d, body.artwork, body.row, body.event)
    return dict(cards=d.ranked(body.artwork), state=d.state(body.artwork))


# ================================================================== real-user study (A/B: feedback ON vs OFF)
# Every participant gets an anonymous id and a group. ON = the full FINAL model (Session.feedback learns depth,
# type taste and graph motifs). OFF = same app and same ranking, but swipes do not change the model
# (cfg feedback=False: cards are only marked as seen; the cold-start λ schedule still runs).
# Everything is written to study.Store (SQLite or Postgres) and can be downloaded from /export/*.csv.
STUDY_ARTWORKS = int(os.environ.get("BAGLAM_STUDY_ARTWORKS", 10))
# 0 = study closed: no new participants; stored answers, exports and /admin keep working
STUDY_OPEN = os.environ.get("BAGLAM_STUDY_OPEN", "1") != "0"
EXPORT_TOKEN = os.environ.get("BAGLAM_EXPORT_TOKEN", "")
STORE = study.Store()
STUDY_SESSIONS: dict[str, DemoSession] = {}
_assign_lock = threading.Lock()
print(f"Study data: {STORE.where}", flush=True)


def assign_group():
    """Balanced random assignment: the smaller group gets the next person, a coin flip when equal."""
    c = STORE.group_counts()
    on, off = c.get("on", 0), c.get("off", 0)
    if on != off:
        return "on" if on < off else "off"
    return random.choice(["on", "off"])


def card_event(d, pid, grp, art, row, kind, **extra):
    r = df.loc[row]
    rank, why = d.last_rank.get(row, (None, {}))
    return dict(pid=pid, grp=grp, kind=kind, art_index=d.visited.index(art) + 1 if art in d.visited else None,
                artwork=art, artwork_title=CSV_TITLE.get(art, art), row_id=int(row), context_qid=r["context_qid"],
                context_label=r["context_label"], card_type=r["relation_type"], layer=int(r["layer"]),
                hop=int(r["hop_distance"]), rank=rank, score=why.get("score"), prior=why.get("prior"),
                depth=why.get("depth"), taste=why.get("taste"), motif=why.get("motif"), repeat_pen=why.get("repeat"),
                lam=why.get("lam"), u_eff=why.get("u"), n=d.s.n, **extra)


def study_session(pid):
    """The participant's session; rebuilt from the database when the server restarted (free hosting sleeps)."""
    if pid in STUDY_SESSIONS:
        return STUDY_SESSIONS[pid]
    p = STORE.participant(pid)
    if not p:
        raise HTTPException(404, "Unknown participant; start again.")
    answers = None if p["q1"] is None else (p["q1"], p["q2"] or 0, p["q3"] or 1)
    d = DemoSession(answers, feedback_on=p["grp"] == "on")
    d.pid, d.grp, d.top_logged = pid, p["grp"], set()
    for e in STORE.participant_events(pid):
        if e["kind"] == "open":
            d.enter(e["artwork"])
        elif e["kind"] == "feedback" and int(e["row_id"]) not in d.s.seen:
            apply_feedback(d, e["artwork"], int(e["row_id"]), e["event"])
    STUDY_SESSIONS[pid] = d
    return d


def study_state(d, art):
    st = d.state(art)
    st.update(study=dict(pid=d.pid, index=d.visited.index(art) + 1 if art in d.visited else len(d.visited),
                         total=STUDY_ARTWORKS, done=len(d.visited) >= STUDY_ARTWORKS))
    return st


def log_cards(d, art, cards):
    """'shown' = the card on top of the deck (the one the person sees and swipes); 'ranked' = the whole list."""
    ev = [card_event(d, d.pid, d.grp, art, c["row"], "ranked") for c in cards]
    if cards and cards[0]["row"] not in d.top_logged:
        d.top_logged.add(cards[0]["row"])
        ev.append(card_event(d, d.pid, d.grp, art, cards[0]["row"], "shown"))
    STORE.log_many(ev)


class StudyStartIn(BaseModel):
    nickname: Optional[str] = None
    force_group: Optional[Literal["on", "off"]] = None   # for your own tests: open the app with ?group=on
    q1: Optional[int] = None
    q2: Optional[int] = None
    q3: Optional[int] = None


class StudyFeedbackIn(BaseModel):
    pid: str
    artwork: str
    row: int
    event: Literal["need_basics", "too_basic", "just_right", "deep_dive", "pass"]
    ms: Optional[int] = None            # time the card was on top, from the app


class StudySkipIn(BaseModel):
    pid: str
    artwork: str


class StudyFinishIn(BaseModel):
    pid: str
    usefulness: Optional[int] = None    # 1-5, optional
    comment: Optional[str] = None


@app.post("/study/start")
def study_start(body: StudyStartIn, request: Request):
    if not STUDY_OPEN:
        raise HTTPException(403, "The study is closed. Thank you for your interest!")
    answers = None if body.q1 is None else (body.q1, body.q2 or 0, body.q3 or 1)
    pid = uuid.uuid4().hex[:10]
    with _assign_lock:
        grp = body.force_group or assign_group()
        start = random.choice([q for q in CURATED if q in ART_INDEX])
        d = DemoSession(answers, feedback_on=grp == "on")
        d.pid, d.grp, d.top_logged = pid, grp, set()
        nick = (body.nickname or "").strip()[:40] or None
        STORE.add_participant(pid=pid, nickname=nick, grp=grp, q1=body.q1, q2=body.q2, q3=body.q3, u0=d.u0,
                              start_artwork=start, user_agent=request.headers.get("user-agent", "")[:200])
    STUDY_SESSIONS[pid] = d
    return dict(pid=pid, start=start, total=STUDY_ARTWORKS, state=study_state(d, start))


@app.get("/study/recommend")
def study_recommend(pid: str, artwork: str):
    check_art(artwork)
    d = study_session(pid)
    if artwork != d.current:
        d.enter(artwork)
        STORE.log_many([dict(pid=pid, grp=d.grp, kind="open", art_index=d.visited.index(artwork) + 1,
                             artwork=artwork, artwork_title=CSV_TITLE.get(artwork, artwork), n=d.s.n)])
    cards = d.ranked(artwork)
    log_cards(d, artwork, cards)
    return dict(cards=cards, state=study_state(d, artwork))


@app.post("/study/feedback")
def study_feedback(body: StudyFeedbackIn):
    check_art(body.artwork)
    d = study_session(body.pid)
    if body.row not in set(model.rows[body.artwork].tolist()):
        raise HTTPException(400, "This card does not belong to the artwork.")
    if body.row in d.s.seen:
        raise HTTPException(409, "Feedback for this card was already given.")
    e = card_event(d, d.pid, d.grp, body.artwork, body.row, "feedback", event=body.event,
                   extra=dict(ms=body.ms) if body.ms is not None else None)
    apply_feedback(d, body.artwork, body.row, body.event)
    STORE.log_many([e])
    cards = d.ranked(body.artwork)
    log_cards(d, body.artwork, cards)
    return dict(cards=cards, state=study_state(d, body.artwork))


@app.post("/study/skip")
def study_skip(body: StudySkipIn):
    """The person leaves the artwork before seeing all its cards."""
    check_art(body.artwork)
    d = study_session(body.pid)
    left = max(0, min(CARDS_PER_ARTWORK, len(model.rows[body.artwork])) - len(d.shown.get(body.artwork, [])))
    STORE.log_many([dict(pid=d.pid, grp=d.grp, kind="skip", artwork=body.artwork,
                         art_index=d.visited.index(body.artwork) + 1 if body.artwork in d.visited else None,
                         artwork_title=CSV_TITLE.get(body.artwork, body.artwork), n=d.s.n,
                         extra=dict(cards_left=left))])
    return dict(ok=True)


class StudyWikiIn(BaseModel):
    pid: str
    artwork: str
    row: Optional[int] = None           # None = the artwork's own Wikipedia link


@app.post("/study/wiki")
def study_wiki(body: StudyWikiIn):
    """The person opened a "Read on Wikipedia" link (an extra interest signal, same for both groups)."""
    check_art(body.artwork)
    d = study_session(body.pid)
    if body.row is not None and body.row in set(model.rows[body.artwork].tolist()):
        e = card_event(d, d.pid, d.grp, body.artwork, body.row, "wiki")
    else:
        e = dict(pid=d.pid, grp=d.grp, kind="wiki", artwork=body.artwork, n=d.s.n,
                 art_index=d.visited.index(body.artwork) + 1 if body.artwork in d.visited else None,
                 artwork_title=CSV_TITLE.get(body.artwork, body.artwork))
    STORE.log_many([e])
    return dict(ok=True)


@app.post("/study/finish")
def study_finish(body: StudyFinishIn):
    d = study_session(body.pid)
    u = body.usefulness if body.usefulness in (1, 2, 3, 4, 5) else None
    STORE.finish(d.pid, u, (body.comment or "").strip()[:2000] or None, len(d.visited))
    STORE.log_many([dict(pid=d.pid, grp=d.grp, kind="finish", n=d.s.n, extra=dict(usefulness=u))])
    return dict(ok=True, pid=d.pid)


def _check_token(request: Request, token: str):
    if EXPORT_TOKEN:
        if token != EXPORT_TOKEN:
            raise HTTPException(403, "Wrong token.")
    elif request.client is None or request.client.host not in ("127.0.0.1", "::1", "localhost", "testclient"):
        raise HTTPException(403, "Set BAGLAM_EXPORT_TOKEN on the server to download data from another machine.")


@app.get("/export/{table}.csv")
def export(table: Literal["participants", "events"], request: Request, token: str = ""):
    """Download the study data. Protected by ?token=<BAGLAM_EXPORT_TOKEN> (or local access when not set)."""
    _check_token(request, token)
    return PlainTextResponse(STORE.csv_text(table), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{table}.csv"'})


@app.get("/export/summary")
def export_summary(request: Request, token: str = ""):
    _check_token(request, token)
    return STORE.summary()


# ------------------------------------------------------------------ admin: delete test runs
@app.get("/admin/reset", response_class=HTMLResponse)
def admin_reset_page(request: Request, token: str = ""):
    """A small page that lists every participant and deletes the ticked ones (e.g. your own test runs)."""
    _check_token(request, token)
    import html as _h
    import datetime as _dt
    rows = STORE.participants()
    fmt = lambda t: _dt.datetime.fromtimestamp(t).strftime("%d %b %H:%M") if t else "not finished"  # noqa: E731
    trs = "".join(
        f"<tr><td><input type=checkbox name=pid value='{_h.escape(r['pid'])}' checked></td>"
        f"<td>{_h.escape(r['nickname'] or '(no nickname)')}</td><td>{r['grp']}</td>"
        f"<td>{fmt(r['created_at'])}</td><td>{fmt(r['finished_at'])}</td><td>{r['n_artworks'] or ''}</td></tr>"
        for r in rows)
    body = (f"<h1>Study data: {len(rows)} participants</h1>"
            "<p>Untick anyone who is a real participant. The ticked rows and all their swipes are deleted for good. "
            f"To keep a copy first, download <a href='/export/participants.csv?token={_h.escape(token)}'>participants.csv</a>"
            f" and <a href='/export/events.csv?token={_h.escape(token)}'>events.csv</a>.</p>"
            f"<form method=post action='/admin/reset?token={_h.escape(token)}'>"
            "<table><tr><th></th><th>Nickname</th><th>Group</th><th>Started</th><th>Finished</th><th>Artworks</th></tr>"
            f"{trs}</table><p><label><input type=checkbox name=sure value=yes required> Yes, delete the ticked participants"
            "</label></p><button>Delete</button></form>") if rows else "<h1>No participants yet. Nothing to delete.</h1>"
    return HTMLResponse("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                        "<title>Reset study data</title><style>body{font:16px system-ui;max-width:760px;margin:40px auto;"
                        "padding:0 16px}td,th{padding:4px 10px;text-align:left;border-bottom:1px solid #ddd}"
                        "button{font-size:16px;padding:8px 18px}</style>" + body)


@app.post("/admin/reset", response_class=HTMLResponse)
async def admin_reset(request: Request, token: str = ""):
    _check_token(request, token)
    from urllib.parse import parse_qs
    form = parse_qs((await request.body()).decode("utf-8"))
    if form.get("sure") != ["yes"]:
        raise HTTPException(400, "Tick the confirmation box.")
    pids = form.get("pid", [])
    n = STORE.delete(pids)
    for pid in pids:
        STUDY_SESSIONS.pop(pid, None)
    return HTMLResponse(f"<!doctype html><meta charset=utf-8><p style='font:16px system-ui;margin:40px'>Deleted {n} "
                        f"participant(s). <a href='/admin/reset?token={token}'>Back</a></p>")


# ------------------------------------------------------------------ built frontend (one server for everything)
# When frontend/dist exists (the Docker image builds it), the app itself is served from "/", so the whole
# study runs from one address. API routes above take precedence.
_DIST = Path(os.environ.get("BAGLAM_STATIC", Path(__file__).resolve().parent.parent / "frontend" / "dist"))
if (_DIST / "index.html").exists():
    from fastapi.staticfiles import StaticFiles
    @app.middleware("http")
    async def _fresh_index(request, call_next):
        # index.html must never be cached, so a reload after a redeploy always gets the new file names
        resp = await call_next(request)
        if request.url.path in ("/", "/index.html"):
            resp.headers["Cache-Control"] = "no-cache"
        return resp

    app.mount("/", StaticFiles(directory=_DIST, html=True), name="app")
    print(f"Serving the app from {_DIST}", flush=True)
