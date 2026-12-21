# ==============================================================================
# CELL R1 — TEXT SCORES FOR THE BASELINES AND THE CIRCULARITY CHECK ("Wikipedia predicting Wikipedia")
#
# Standalone helper for baselines_eval.py. It does NOT change any earlier file.
#
# What the stored S_text is (exam.ipynb, cell 0, compute_baseline_scores / encode_texts):
#   text(node)  = "<label>: <first 2 sentences of the node's English Wikipedia lead>"
#                 (Wikidata description if there is no article, else the bare label)
#   embedding   = TF-IDF (1-2 grams, English stop words, sublinear tf, 8,000 features)
#                 + TruncatedSVD to 128 dims (LSA), L2-normalised, fit on ALL graph nodes
#   S_text      = cosine(embedding(artwork), embedding(card))
# So S_text compares the artwork's OWN Wikipedia lead with the card's Wikipedia lead. The artwork lead
# usually names the artist, movement, museum... and those names are links in the article, which is
# exactly where clickstream clicks come from. That is the circularity risk this file lets us test.
#
# Artwork text variants built here (card text is always the stored `summary_card`, i.e. what the
# user sees on the card):
#   lead     : label + first 2 sentences of the artwork's English lead (reproduces the stored S_text)
#   masked   : the same lead with every linked word removed (all [[...]] anchors deleted), so the
#              text can no longer name the pages a reader can click
#   meta     : NO Wikipedia: label + Wikidata facts only (labels of the artwork's 1-hop KG neighbours)
#   title    : label only
# Scores per card row: LSA cosine (same recipe as the notebook) for every variant, plus BM25 and plain
# TF-IDF cosine for the `lead` text.
# ==============================================================================
import json
import os
import re

import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize


# ------------------------------------------------------------------ wikitext -> plain lead
def _strip_nested(text, open_s, close_s):
    out, depth, i = [], 0, 0
    while i < len(text):
        if text.startswith(open_s, i):
            depth += 1
            i += len(open_s)
        elif text.startswith(close_s, i) and depth:
            depth -= 1
            i += len(close_s)
        else:
            if depth == 0:
                out.append(text[i])
            i += 1
    return "".join(out)


def _drop_files(text):
    """Remove [[File:...]] / [[Image:...]] blocks (they can contain nested links)."""
    out, i = [], 0
    pat = re.compile(r"\[\[(?:File|Image):", re.I)
    while True:
        m = pat.search(text, i)
        if not m:
            out.append(text[i:])
            break
        out.append(text[i:m.start()])
        depth, j = 0, m.start()
        while j < len(text):
            if text.startswith("[[", j):
                depth += 1
                j += 2
            elif text.startswith("]]", j):
                depth -= 1
                j += 2
                if depth == 0:
                    break
            else:
                j += 1
        i = j
    return "".join(out)


def wikitext_lead(raw, mask_links=False):
    """Plain text of the lead section. mask_links=True deletes every linked anchor text."""
    t = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    t = re.sub(r"<ref[^>]*/>", "", t)
    t = re.sub(r"<ref[^>]*>.*?</ref>", "", t, flags=re.S)
    t = _strip_nested(t, "{{", "}}")
    t = _strip_nested(t, "{|", "|}")
    t = _drop_files(t)
    t = t.split("\n==")[0]
    if mask_links:
        t = re.sub(r"\[\[[^\]]*\]\]", " ", t)
    else:
        t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", t)
    t = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = t.replace("'''", "").replace("''", "")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def first_sentences(t, n=2):
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(])", t)
    return " ".join(parts[:n]).strip()


def artwork_texts(df, prep):
    """artwork_qid -> dict(lead, masked, meta, title)."""
    titles = json.load(open(os.path.join(prep, "enwiki_titles.json")))
    wdir = os.path.join(prep, "wikitext")
    arts = df.drop_duplicates("artwork_qid")[["artwork_qid", "artwork_label"]]
    hop1 = df[df["hop_distance"] == 1].groupby("artwork_qid")["context_label"].apply(lambda s: ", ".join(s))
    out = {}
    for q, label in arts.itertuples(index=False):
        t = titles.get(q)
        raw = None
        if isinstance(t, str):
            fn = os.path.join(wdir, t.replace(" ", "_").replace("/", "%2F") + ".txt")
            fn2 = os.path.join(wdir, t.replace("/", "%2F") + ".txt")
            for f in (fn, fn2):
                if os.path.exists(f):
                    raw = open(f, encoding="utf-8").read()
                    break
        lead = first_sentences(wikitext_lead(raw)) if raw else ""
        masked = first_sentences(wikitext_lead(raw, mask_links=True)) if raw else ""
        out[q] = dict(
            has_article=bool(raw),
            lead=f"{label}: {lead}" if lead else str(label),
            masked=f"{label}: {masked}" if masked else str(label),
            meta=f"{label}: {hop1.get(q, '')}",
            title=str(label),
        )
    return out


# ------------------------------------------------------------------ scores
def lsa_space(texts, n_components=128, seed=42):
    vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True, max_features=8000)
    m = vec.fit_transform(texts)
    k = min(n_components, m.shape[0] - 1, m.shape[1] - 1)
    svd = TruncatedSVD(n_components=k, random_state=seed).fit(m)
    return lambda xs: normalize(svd.transform(vec.transform(xs)))


def bm25_scores(queries, docs, k1=1.5, b=0.75):
    """BM25 of each (query, doc) pair; docs = card texts. Returns one score per pair."""
    tok = TfidfVectorizer(stop_words="english").build_analyzer()
    dtoks = [tok(x) for x in docs]
    uniq = {}
    for i, x in enumerate(docs):
        uniq.setdefault(x, i)
    # document frequencies over the distinct card texts
    df_cnt = {}
    for x, i in uniq.items():
        for w in set(dtoks[i]):
            df_cnt[w] = df_cnt.get(w, 0) + 1
    N = len(uniq)
    avgdl = np.mean([len(dtoks[i]) for i in uniq.values()])
    idf = {w: np.log(1 + (N - n + 0.5) / (n + 0.5)) for w, n in df_cnt.items()}
    qcache = {}
    out = np.zeros(len(docs))
    for j, (q, toks) in enumerate(zip(queries, dtoks)):
        if q not in qcache:
            qcache[q] = set(tok(q))
        tf = {}
        for w in toks:
            tf[w] = tf.get(w, 0) + 1
        dl = len(toks)
        s = 0.0
        for w in qcache[q]:
            f = tf.get(w, 0)
            if f:
                s += idf.get(w, 0) * f * (k1 + 1) / (f + k1 * (1 - b + b * dl / avgdl))
        out[j] = s
    return out


def minmax_within(s, art):
    g = s.groupby(art)
    return (s - g.transform("min")) / (g.transform("max") - g.transform("min") + 1e-9)


def add_text_scores(df, prep, cache=None):
    """Adds S_text_<variant>, S_text_<variant>_norm, S_bm25, S_tfidf columns to a copy of df."""
    if cache and os.path.exists(cache):
        add = pd.read_pickle(cache)
        return pd.concat([df, add], axis=1), None
    at = artwork_texts(df, prep)
    cards = df["summary_card"].fillna(df["context_label"]).astype(str)
    card_u = cards.unique().tolist()
    add = pd.DataFrame(index=df.index)
    for v in ["lead", "masked", "meta", "title"]:
        a_txt = df["artwork_qid"].map(lambda q: at[q][v])
        a_u = a_txt.unique().tolist()
        # one LSA space per variant, fit on card texts + this variant's artwork texts (as in the notebook)
        enc = lsa_space(card_u + a_u)
        ce = dict(zip(card_u, enc(card_u)))
        ae = dict(zip(a_u, enc(a_u)))
        add[f"S_text_{v}"] = [float(ae[a] @ ce[c]) for a, c in zip(a_txt, cards)]
        add[f"S_text_{v}_norm"] = minmax_within(add[f"S_text_{v}"], df["artwork_qid"])
    lead = df["artwork_qid"].map(lambda q: at[q]["lead"])
    add["S_bm25"] = bm25_scores(lead.tolist(), cards.tolist())
    vec = TfidfVectorizer(stop_words="english", sublinear_tf=True).fit(card_u + lead.unique().tolist())
    A, C = vec.transform(lead), vec.transform(cards)
    add["S_tfidf"] = np.asarray(A.multiply(C).sum(1)).ravel()
    add["art_has_en_article"] = df["artwork_qid"].map(lambda q: at[q]["has_article"])
    # does the artwork's lead name the card? (the circularity channel)
    lead_l = df["artwork_qid"].map(lambda q: at[q]["lead"].lower())
    add["card_named_in_lead"] = [str(c).lower() in t for c, t in zip(df["context_label"], lead_l)]
    if cache:
        add.to_pickle(cache)
    return pd.concat([df, add], axis=1), at
