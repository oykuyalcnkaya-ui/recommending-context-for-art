# ==============================================================================
# CELL R1 — ARTEMIS VIEWER-MENTION LABELS (second human evaluation signal; NOT used for scoring)
#
# Standalone. Changes no earlier file. Builds a relevance label for every candidate context card of
# the artworks that have ArtEmis utterances: how often did viewers mention that card's concept when
# they wrote why the painting made them feel something?
#
# Run:  python artemis_labels.py --big <1,200-artwork CSV> --artemis "artemisreviews - Contrastive.csv" --out results
#
# 1. Artwork matching. ArtEmis names paintings by WikiArt slug "<artist>_<title>[-year]". An artwork
#    of our pool matches when the artist slug matches one of its Artist cards (exact, or same surname +
#    another shared name token) and the title matches the slug's title (difflib ratio and token
#    overlap). match_quality = "strict" (ratio >= 0.85 and >= 75% of the slug's tokens are in our
#    title) or "loose". Only the best painting is used (no pooling over different versions).
# 2. Mentions. An utterance mentions a card if
#      (a) ALIAS: the card label or a rule-based alias appears as a whole word (case/accents ignored;
#          surname for people, "-ist" for "-ism" movements, plurals, a short hand-made list for frequent
#          subjects/genres/materials, e.g. Christ Child -> baby Jesus / infant), or
#      (b) SEMANTIC: MiniLM (all-MiniLM-L6-v2) cosine between the utterance and the card's label or
#          one of its aliases is >= SEM_TAU.
#    Labels per card: n_alias, n_sem, n_mention (a or b), mention_rate = n_mention / n_utt,
#    sem_mean = mean over utterances of the best cosine to the card's label/aliases; sem_lift = the
#    same minus the card's mean cosine to all matched utterances (graded, threshold-free signal).
#    gain = log2(1 + n_mention) (graded, like the clickstream gain), rel = n_mention > 0.
# MiniLM is run with onnxruntime from Chroma's public ONNX export of all-MiniLM-L6-v2 (downloaded once
# into --minilm-dir); sentence-transformers is used instead when it is installed.
# ==============================================================================
import argparse
import os
import re
import sys
import tarfile
import unicodedata
import urllib.request
from difflib import SequenceMatcher

import numpy as np
import pandas as pd

SEM_TAU = 0.55     # checked by hand on the evidence file: below ~0.55 most semantic-only hits are wrong
MINILM_URL = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"
STOP = {"the", "of", "a", "an", "de", "van", "der", "da", "di", "del", "la", "le", "von", "and", "in", "with",
        "den", "du", "y", "at", "on", "his", "her", "st", "saint", "san", "s", "by", "for", "to", "after",
        "from", "des", "il", "el"}
# surnames that are also ordinary English words: not used as a stand-alone alias
COMMON_WORDS = {"church", "cole", "wood", "bacon", "david", "hunt", "steen", "bosch", "rose", "moore", "gross",
                "lane", "white", "brown", "green", "young", "king", "hill", "ward", "constable", "west", "john",
                "francis", "paul", "peter", "mark", "george", "james", "thomas", "stone", "bell", "rich"}
# hand-made aliases for frequent cards (label, lower case -> extra phrases)
EXTRA = {
    "christ child": ["baby jesus", "infant jesus", "christ child", "infant", "baby"],
    "jesus christ": ["jesus", "christ", "lord"],
    "mary": ["mary", "madonna", "virgin", "mother of jesus", "mother of god"],
    "madonna and child": ["madonna", "mother and child", "virgin and child", "baby jesus"],
    "god the father": ["god"], "god in christianity": ["god"], "holy trinity": ["trinity"],
    "crucifixion of jesus": ["crucifixion", "crucified", "cross"],
    "annunciation": ["annunciation", "angel gabriel"], "gabriel": ["gabriel", "angel"],
    "biblical magi": ["magi", "three kings", "wise men"], "adoration of the magi": ["magi", "wise men"],
    "mary magdalene": ["magdalene"], "saint joseph": ["joseph"], "john the baptist": ["john the baptist", "baptist"],
    "aphrodite": ["aphrodite", "venus"], "venus": ["venus", "aphrodite"], "cupid": ["cupid", "cherub"],
    "eros": ["eros", "cupid"], "diana": ["diana", "goddess"], "satyr": ["satyr"],
    "adam and eve": ["adam", "eve"], "lamentation of christ": ["lamentation", "mourning"],
    "entombment of christ": ["entombment", "tomb"], "resurrection of jesus": ["resurrection"],
    "christ carrying the cross": ["cross"],
    "religious art": ["religious", "religion", "biblical", "bible", "holy", "saint", "saints"],
    "portrait": ["portrait"], "self-portrait": ["self portrait", "self-portrait"],
    "group portrait": ["group portrait", "family"], "family portrait": ["family"],
    "double portrait": ["couple"], "landscape painting": ["landscape", "scenery"],
    "mythological painting": ["myth", "mythology", "mythological", "gods", "goddess"],
    "nude": ["nude", "naked", "nudity", "undressed"], "allegory": ["allegory", "allegorical", "symbolic"],
    "still life": ["still life"], "marine art": ["seascape", "marine", "ships", "ship"],
    "cityscape": ["cityscape", "city"], "floral painting": ["flowers", "bouquet"], "animal art": ["animals"],
    "battle painting": ["battle", "war"], "interior view": ["interior", "room"], "church interior": ["church"],
    "history painting": ["historical scene", "historic event"], "genre art": ["everyday life", "daily life"],
    "oil paint": ["oil paint", "oils", "oil"], "canvas": ["canvas"], "watercolor paint": ["watercolor", "watercolour"],
    "tempera": ["tempera"], "egg tempera": ["tempera"], "gold": ["gold", "golden", "gilded"],
    "gold leaf": ["gold", "gilded"], "pastel": ["pastel"], "charcoal": ["charcoal"], "ink": ["ink"],
    "acrylic paint": ["acrylic"], "gouache paint": ["gouache"],
    "surrealism": ["surreal", "surrealist", "surrealism", "dreamlike"], "cubism": ["cubist", "cubism", "geometric"],
    "abstract art": ["abstract"], "abstract expressionism": ["abstract"], "pop art": ["pop art", "comic"],
    "pointillism": ["dots", "pointillist", "pointillism"], "impressionism": ["impressionist", "impressionism"],
    "post-impressionism": ["post-impressionist", "post impressionist", "post-impressionism"],
}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-")


def toks(s):
    return [t for t in s.split("-") if t and t not in STOP and not t.isdigit()]


# ------------------------------------------------------------------ 1. artwork matching
def match_artworks(df, art):
    cnt = art["painting"].value_counts()
    p = pd.DataFrame({"painting": cnt.index, "n_utt": cnt.values})
    p["artist"] = p["painting"].str.split("_", n=1).str[0]
    p["title"] = p["painting"].str.split("_", n=1).str[1].fillna("")
    p["tclean"] = (p["title"].str.replace(r"\(\d+\)$", "", regex=True)
                   .str.replace(r"(-\d{4})(-\d+)?$", "", regex=True)
                   .str.replace(r"^the-", "", regex=True).str.strip("-"))
    by_artist = dict(tuple(p.groupby("artist")))
    atok = {x: set(toks(x)) for x in by_artist}
    artists = (df[df["relation_type"] == "Artist"].sort_values("hop_distance")
               .groupby("artwork_qid")["context_label"].agg(list))
    labels = df.drop_duplicates("artwork_qid").set_index("artwork_qid")["artwork_label"]

    def artist_cands(names):
        c = set()
        for nm in names[:3]:
            s = slug(nm)
            tk = set(toks(s))
            if s in by_artist:
                c.add(s)
                continue
            if not tk:
                continue
            last = s.split("-")[-1]
            for x, xt in atok.items():
                if tk <= xt or (last in xt and len(tk & xt) >= min(2, len(tk))):
                    c.add(x)
                elif len(tk) == 1 and next(iter(tk)) in xt and len(next(iter(tk))) > 4:
                    c.add(x)
        return c

    out = []
    for q, t in labels.items():
        ts = re.sub(r"^the-", "", slug(t))
        A = set(toks(ts))
        best = None
        for x in artist_cands(artists.get(q, [])):
            for r in by_artist[x].itertuples():
                seq = SequenceMatcher(None, ts, r.tclean).ratio()
                B = set(toks(r.tclean))
                rec = len(A & B) / len(A) if A else 0
                prec = len(A & B) / len(B) if B else 0
                ok = (seq >= 0.9 or (rec == 1 and prec >= 0.5 and seq >= 0.7)
                      or (rec >= 0.75 and prec >= 0.75 and seq >= 0.75))
                if ok:
                    sc = (seq + rec + prec, r.n_utt)
                    if best is None or sc > best[0]:
                        best = (sc, r.painting, r.n_utt, seq, rec, prec)
        if best:
            strict = best[3] >= 0.85 and best[5] >= 0.75
            out.append(dict(artwork_qid=q, artwork_label=t, painting=best[1], n_utt=best[2],
                            title_ratio=round(best[3], 3), match_quality="strict" if strict else "loose"))
    return pd.DataFrame(out)


# ------------------------------------------------------------------ 2. aliases
def aliases(label, rtype):
    lab = norm(re.sub(r"\(.*?\)", "", str(label)))
    al = {lab}
    for suf in (" painting", " school", " art", " movement"):
        if lab.endswith(suf) and len(lab) > len(suf) + 3:
            al.add(lab[: -len(suf)])
    if lab.endswith("ism"):
        al.add(lab[:-3] + "ist")
    if rtype in ("Artist", "CulturalInfluence") or (rtype == "MainSubject" and len(lab.split()) >= 2
                                                    and str(label)[:1].isupper()):
        parts = [w for w in re.split(r"[\s,]+", lab) if w]
        if len(parts) >= 2:
            # surname incl. particles: "vincent van gogh" -> "van gogh", "gogh"
            for i, w in enumerate(parts[1:], 1):
                if w in ("van", "de", "da", "del", "di", "von", "der", "la", "le", "ter"):
                    al.add(" ".join(parts[i:]))
                    break
            last = parts[-1]
            if len(last) > 3 and last not in COMMON_WORDS and not re.match(r"^[ivx]+$", last):
                al.add(last)
    al |= set(EXTRA.get(lab, []))
    return sorted(a for a in al if len(a) >= 3)


def alias_regex(al):
    pats = [r"(?<![a-z])" + re.escape(a).replace(r"\ ", r"[\s-]+") + r"(?:s|es|'s)?(?![a-z])" for a in al]
    return re.compile("|".join(pats))


# ------------------------------------------------------------------ 3. MiniLM
class MiniLM:
    def __init__(self, model_dir):
        self.st = None
        try:
            from sentence_transformers import SentenceTransformer
            self.st = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
            return
        except Exception:
            pass
        import onnxruntime as ort
        from tokenizers import Tokenizer
        onnx_dir = os.path.join(model_dir, "onnx")
        if not os.path.exists(os.path.join(onnx_dir, "model.onnx")):
            os.makedirs(model_dir, exist_ok=True)
            tgz = os.path.join(model_dir, "onnx.tar.gz")
            urllib.request.urlretrieve(MINILM_URL, tgz)
            with tarfile.open(tgz) as tf:
                tf.extractall(model_dir, filter="data")
        self.tok = Tokenizer.from_file(os.path.join(onnx_dir, "tokenizer.json"))
        self.sess = ort.InferenceSession(os.path.join(onnx_dir, "model.onnx"), providers=["CPUExecutionProvider"])

    def encode(self, texts, bs=64):
        texts = list(texts)
        if self.st is not None:
            return self.st.encode(texts, batch_size=bs, normalize_embeddings=True)
        out = []
        for i in range(0, len(texts), bs):
            # drop any padding the tokenizer file adds, then truncate + pad by hand
            enc = [[t for t, k in zip(e.ids, e.attention_mask) if k][:128] for e in self.tok.encode_batch(texts[i:i + bs])]
            L = max(len(e) for e in enc)
            ids = np.array([e + [0] * (L - len(e)) for e in enc], dtype=np.int64)
            mask = np.array([[1] * len(e) + [0] * (L - len(e)) for e in enc], dtype=np.int64)
            h = self.sess.run(None, {"input_ids": ids, "attention_mask": mask,
                                     "token_type_ids": np.zeros_like(ids)})[0]
            v = (h * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
            out.append(v / np.linalg.norm(v, axis=1, keepdims=True))
        return np.vstack(out)


# ------------------------------------------------------------------ 4. labels
def build_labels(df, art, model_dir, sem_tau=SEM_TAU):
    m = match_artworks(df, art)
    utt = art[art["painting"].isin(set(m["painting"]))][["painting", "utterance", "emotion"]].copy()
    utt["utt_norm"] = utt["utterance"].map(norm)
    utt = utt.merge(m[["painting", "artwork_qid"]], on="painting").reset_index(drop=True)

    d = df.copy()
    d = d[d["artwork_qid"].isin(set(m["artwork_qid"]))]
    cards = d.drop_duplicates(["context_qid", "relation_type"])[["context_qid", "context_label", "relation_type"]]
    cards["aliases"] = [aliases(l, t) for l, t in zip(cards["context_label"], cards["relation_type"])]
    al_of = {(q, t): a for q, t, a in zip(cards["context_qid"], cards["relation_type"], cards["aliases"])}

    enc = MiniLM(model_dir)
    E_utt = enc.encode(utt["utterance"].astype(str).tolist())
    phrases = sorted({a for a in cards["aliases"] for a in a})
    E_ph = enc.encode(phrases)
    ph_ix = {p: i for i, p in enumerate(phrases)}

    # baseline: how close is the card to an average ArtEmis utterance (of any matched artwork)?
    # sem_lift = sem_mean - baseline removes the pull of generic labels ("oil paint", "canvas")
    # towards every sentence about "the painting".
    base = {a: float((E_utt @ E_ph[ph_ix[a]]).mean()) for a in phrases}
    rows, evidence = [], []
    by_art = {a: g.index.to_numpy() for a, g in utt.groupby("artwork_qid")}
    for i, r in d.iterrows():
        ui = by_art.get(r["artwork_qid"], np.array([], int))
        al = al_of[(r["context_qid"], r["relation_type"])]
        rx = alias_regex(al)
        hit_a = np.array([bool(rx.search(utt.at[j, "utt_norm"])) for j in ui], bool)
        S = E_utt[ui] @ E_ph[[ph_ix[a] for a in al]].T if len(ui) else np.zeros((0, len(al)))
        sims = S.max(1) if len(ui) else np.array([])
        lift = float((S - np.array([base[a] for a in al])).max(1).mean()) if len(ui) else np.nan
        hit_s = sims >= sem_tau
        hit = hit_a | hit_s
        rows.append(dict(row=i, n_utt=len(ui), n_alias=int(hit_a.sum()), n_sem=int(hit_s.sum()),
                         n_mention=int(hit.sum()), sem_mean=float(sims.mean()) if len(ui) else np.nan,
                         sem_max=float(sims.max()) if len(ui) else np.nan, sem_lift=lift))
        for j, ha, s in zip(ui[hit], hit_a[hit], sims[hit]):
            evidence.append(dict(artwork_qid=r["artwork_qid"], context_label=r["context_label"],
                                 relation_type=r["relation_type"], how="alias" if ha else "semantic",
                                 cosine=round(float(s), 3), utterance=utt.at[j, "utterance"]))
    lab = pd.DataFrame(rows).set_index("row")
    d = d.join(lab)
    d = d.merge(m[["artwork_qid", "painting", "match_quality"]], on="artwork_qid", how="left").set_index(d.index)
    d["mention_rate"] = d["n_mention"] / d["n_utt"]
    d["gain"] = np.log2(1 + d["n_mention"])
    d["rel"] = d["n_mention"] > 0
    d["aliases"] = [";".join(al_of[(q, t)]) for q, t in zip(d["context_qid"], d["relation_type"])]
    return d, m, utt, pd.DataFrame(evidence)


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--big", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--artemis", default=os.path.join(here, "..", "artemisreviews - Contrastive.csv"))
    ap.add_argument("--minilm-dir", default=os.path.join(os.path.expanduser("~"), "models", "all-MiniLM-L6-v2"))
    ap.add_argument("--sem-tau", type=float, default=SEM_TAU)
    ap.add_argument("--out", default=os.path.join(here, "results"))
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    df = pd.read_csv(a.big).reset_index(drop=True)
    art = pd.read_csv(a.artemis)
    d, m, utt, ev = build_labels(df, art, a.minilm_dir, a.sem_tau)
    m.to_csv(os.path.join(a.out, "artemis_artwork_match.csv"), index=False)
    d.drop(columns=["summary_card"], errors="ignore").reset_index().rename(columns={"index": "row"}) \
        .to_csv(os.path.join(a.out, "artemis_labels.csv"), index=False)
    ev.to_csv(os.path.join(a.out, "artemis_mention_evidence.csv"), index=False)
    print(f"{len(m)} artworks matched ({(m['match_quality'] == 'strict').sum()} strict), "
          f"{len(utt)} utterances, {d['rel'].mean():.1%} of cards mentioned at least once")


if __name__ == "__main__":
    main(sys.argv[1:] if "ipykernel" not in sys.modules else [])
