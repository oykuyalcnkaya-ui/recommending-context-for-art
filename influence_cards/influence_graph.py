# ==============================================================================
# DIRECTED INFLUENCE GRAPH + CARD REBUILD
#
# Replaces the 2-hop part of build_claims_graph() and compute_baseline_scores() of the notebook.
# What was wrong there:
#   1. The graph was undirected and every Artist node at distance 2 was relabelled CulturalInfluence, so
#      "artwork -> movement <- other painter" and "painter -> influenced -> follower" both became
#      "influence" cards. 71% of the influence cards had no influence link behind them.
#   2. Labels were read only from language "en". Wikidata stores many names under "mul" (all languages),
#      so those painters (Durer, Sargent, O'Keeffe ...) were dropped, together with their Artist cards.
#
# What this does instead:
#   - Facts are typed, directed edges (source, target, relation code). A card exists only if one of the
#     allowed directed paths below leads from the artwork to it; graph distance alone never makes a card.
#   - Every card stores its relation code, direction, the node it goes through, and one plain sentence.
#   - The 1-hop cards of the existing CSV (artist, movement, genre, material, main subject, historical
#     context) are kept as facts, so nothing is collected again.
#   - PageRank and degree use the same facts as an undirected graph (association strength only).
#
# Allowed CulturalInfluence paths (Wikidata properties):
#   work      artwork P144 based on / P941 inspired by / P737 influenced by / P1877 after a work by
#   work_rev  artwork P4969 derivative work
#   teacher   painter P1066 student of (or X P802 student painter)
#   influence painter P737 influenced by
#   student   painter P802 student (or X P1066 student of painter)
#   follower  X P737 painter
#   movement  movement of the work P737 influenced by / movement_rev  X P737 movement of the work
#
# Use in the notebook: see influence_fix_cell.py. From a terminal: rebuild_cards.py.
# ==============================================================================
import re
from collections import defaultdict

import networkx as nx
import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

# max cards per artwork and path, in priority order (a node reached twice keeps the first one)
INFLUENCE_CAPS = [("work", 3), ("teacher", 3), ("influence", 5), ("student", 3), ("follower", 3),
                  ("movement", 2), ("movement_rev", 2), ("work_rev", 2)]
ARTIST_CAP = 5              # P135 movements and P793 events per painter, as in the notebook
ALPHA, HUB_BETA = 0.6, 1.0
HOP2_FACTOR = 0.5
W_INFLUENCE = 0.30          # cell J override
WORK_PROPS = {"P144": "based_on", "P941": "inspired_by", "P737": "influenced_by", "P1877": "after_work_by"}

SENTENCE = {
    "based_on": "This work is based on {x}.",
    "inspired_by": "This work was inspired by {x}.",
    "influenced_by": "This work was influenced by {x}.",
    "after_work_by": "This work was made after a work by {x}.",
    "derivative_work": "This work inspired a later work: {x}.",
    "teacher": "{x} taught {via}, who made this work.",
    "influence": "{via}, who made this work, was influenced by {x}.",
    "student": "{x} was a student of {via}, who made this work.",
    "follower": "{x} was influenced by {via}, who made this work.",
    "movement_influence": "{via}, the movement of this work, was influenced by {x}.",
    "movement_influence_painter": "{via}, the movement of this work's painter, was influenced by {x}.",
    "movement_follower": "{via}, the movement of this work, influenced {x}.",
    "movement_follower_painter": "{via}, the movement of this work's painter, influenced {x}.",
    "painter_movement": "{via}, who made this work, belonged to the {x} movement.",
    "painter_context": "{via}, who made this work, belonged to this period or movement: {x}.",
    "painter_event": "{via}, who made this work, was involved in {x}.",
}
DIRECTION = {c: "to_work" for c in SENTENCE}
DIRECTION.update({c: "from_work" for c in ("derivative_work", "student", "follower", "movement_follower",
                                           "movement_follower_painter")})


# ------------------------------------------------------------------ Wikidata entities
def claims(ent, prop):
    """Targets of a property, best first: preferred rank before normal, deprecated left out."""
    ss = [s for s in (ent or {}).get("claims", {}).get(prop, []) if s.get("rank") != "deprecated"]
    ss.sort(key=lambda s: s.get("rank") != "preferred")
    out = []
    for s in ss:
        v = s["mainsnak"].get("datavalue", {}).get("value")
        if isinstance(v, dict) and "id" in v and v["id"] not in out:
            out.append(v["id"])
    return out


def label_of(ent):
    """English label, or the 'mul' (all languages) label that Wikidata now uses for many names."""
    labs = (ent or {}).get("labels", {})
    for lang in ("en", "mul"):
        if labs.get(lang, {}).get("value"):
            return labs[lang]["value"]
    return ""


def wiki_title(ent):
    return (ent or {}).get("sitelinks", {}).get("enwiki", {}).get("title", "")


def year(ent, prop):
    for s in (ent or {}).get("claims", {}).get(prop, []):
        v = s["mainsnak"].get("datavalue", {}).get("value")
        m = re.match(r"([+-])(\d+)-", v.get("time", "")) if isinstance(v, dict) else None
        if m:
            return int(m.group(2)) * (-1 if m.group(1) == "-" else 1)
    return None


def not_after(earlier, later):
    """False only when `earlier` was certainly born after `later` died (a wrong claim or direction)."""
    b, d = year(earlier, "P569"), year(later, "P570")
    return b is None or d is None or b <= d


class Facts:
    """Directed influence facts between entities, with both ways of stating them merged."""

    def __init__(self, ents):
        self.ents = ents
        self.influenced_by, self.influenced = defaultdict(list), defaultdict(list)
        self.teachers, self.students = defaultdict(list), defaultdict(list)

        def add(d, k, v):
            if k != v and v not in d[k]:
                d[k].append(v)
        for x, e in ents.items():
            for y in claims(e, "P737"):
                add(self.influenced_by, x, y); add(self.influenced, y, x)
            for y in claims(e, "P1066"):
                add(self.teachers, x, y); add(self.students, y, x)
            for y in claims(e, "P802"):
                add(self.students, x, y); add(self.teachers, y, x)

    def fame(self, q):
        e = self.ents.get(q, {})
        return e.get("n_sitelinks", len(e.get("sitelinks", {})))

    def usable(self, q):
        """A card needs a name and an English Wikipedia article (that is its text)."""
        e = self.ents.get(q)
        return bool(label_of(e) and wiki_title(e))


def influence_cards(f, art, artists, movements):
    """[(context, code, via, hop)] for one artwork; `movements` = movements stated on the work itself."""
    E = f.ents
    cand = defaultdict(list)
    for p, code in WORK_PROPS.items():
        cand["work"] += [(x, code, art, 1) for x in claims(E.get(art), p)]
    cand["work_rev"] = [(x, "derivative_work", art, 1) for x in claims(E.get(art), "P4969")]
    for a in artists:
        ea = E.get(a)
        cand["teacher"] += [(x, "teacher", a, 2) for x in f.teachers[a] if not_after(E.get(x), ea)]
        cand["influence"] += [(x, "influence", a, 2) for x in f.influenced_by[a] if not_after(E.get(x), ea)]
        cand["student"] += [(x, "student", a, 2) for x in f.students[a] if not_after(ea, E.get(x))]
        cand["follower"] += [(x, "follower", a, 2) for x in f.influenced[a] if not_after(ea, E.get(x))]
    own = [(m, "", 2) for m in movements]
    movs = own or [(m, "_painter", 3) for a in artists for m in claims(E.get(a), "P135")[:ARTIST_CAP]]
    for m, suffix, hop in movs:
        cand["movement"] += [(x, "movement_influence" + suffix, m, hop) for x in f.influenced_by[m]]
        # later movements only: "Impressionism influenced Carl Larsson" says nothing about the work itself
        cand["movement_rev"] += [(x, "movement_follower" + suffix, m, hop) for x in f.influenced[m]
                                 if "Q5" not in claims(E.get(x), "P31")]
    seen = {art, *artists, *movements}
    out = []
    for path, cap in INFLUENCE_CAPS:
        rows = [r for r in dict.fromkeys(cand[path]) if f.usable(r[0])]
        if path not in ("work", "work_rev"):           # best documented first
            rows.sort(key=lambda r: -f.fame(r[0]))
        n = 0
        for r in rows:
            if n < cap and r[0] not in seen:
                out.append(r); seen.add(r[0]); n += 1
    return out


# ------------------------------------------------------------------ scoring (same formulas as the notebook)
def encode_texts(texts, n_components=128):
    vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True, max_features=8000)
    m = vec.fit_transform(texts)
    k = min(n_components, m.shape[0] - 1, m.shape[1] - 1)
    return normalize(TruncatedSVD(n_components=k, random_state=42).fit_transform(m))


def overlaps_title(label, title):
    a, b = label.lower(), title.lower()
    return a in b or b in a


def pagerank_all(G, sources, alpha=0.85, iters=60, tol=1e-6):
    """Personalised PageRank from every source at once (power iteration on the sparse matrix)."""
    nodes = list(G.nodes())
    ix = {n: i for i, n in enumerate(nodes)}
    A = nx.to_scipy_sparse_array(G, nodelist=nodes, weight=None, format="csr", dtype=float)
    deg = np.asarray(A.sum(axis=1)).ravel()
    A = A.multiply((1 / np.maximum(deg, 1))[:, None]).tocsr().T.tocsr()
    R = np.zeros((len(nodes), len(sources)))
    R[[ix[s] for s in sources], range(len(sources))] = 1.0
    X = R.copy()
    for _ in range(iters):
        N = alpha * (A @ X + R * X[deg == 0].sum(axis=0)) + (1 - alpha) * R
        done = np.abs(N - X).sum(axis=0).max() < tol
        X = N
        if done:
            break
    return X, ix


def score_cards(cards, G, texts, alpha=ALPHA):
    """Adds S_deg, S_PPR, S_AA, S_text and their normalised forms to the card table."""
    df = cards.copy()
    nodes = list(texts)
    emb = dict(zip(nodes, encode_texts([texts[n] for n in nodes])))
    arts = list(df["artwork_qid"].unique())
    X, ix = pagerank_all(G, arts)
    col = {a: j for j, a in enumerate(arts)}
    deg = dict(G.degree())
    nb = {n: set(G[n]) for n in G}
    a_, c_ = df["artwork_qid"].tolist(), df["context_qid"].tolist()
    df["S_deg"] = [deg[c] for c in c_]
    df["S_PPR"] = [X[ix[c], col[a]] for a, c in zip(a_, c_)]
    df["S_AA"] = [sum(1 / np.log2(max(deg[z], 2)) for z in nb[a] & nb[c]) for a, c in zip(a_, c_)]
    df["S_text"] = [float(emb[a] @ emb[c]) for a, c in zip(a_, c_)]
    for s in ("S_text", "S_PPR"):
        g = df.groupby("artwork_qid")[s]
        df[f"{s}_norm"] = (df[s] - g.transform("min")) / (g.transform("max") - g.transform("min") + 1e-9)
    df["R_base"] = alpha * df["S_text_norm"] + (1 - alpha) * df["S_PPR_norm"]
    return df


def add_prior(df, w_artemis, layer_fn):
    """Layers and stored priors as in cells A and J (final_model recomputes its own prior from these)."""
    df = df.copy()
    df["layer"] = layer_fn(df)
    mat = df[df["relation_type"] == "MaterialTechnique"].groupby("context_qid")["artwork_qid"].nunique()
    df["generic_hub"] = df["context_qid"].isin(mat[mat >= 0.20 * df["artwork_qid"].nunique()].index)
    df["w_artemis"] = df["relation_type"].map({**w_artemis, "CulturalInfluence": W_INFLUENCE})
    df["S_hub"] = df["R_base"] / (1 + np.log1p(df["S_deg"])) ** HUB_BETA
    df["S_prior"] = df["w_artemis"] * df["S_hub"] * df["factor"]
    g = df.groupby("artwork_qid")["S_prior"]
    df["S_prior_norm"] = (df["S_prior"] - g.transform("min")) / (g.transform("max") - g.transform("min") + 1e-9)
    df["S_prior_rank"] = g.rank(pct=True, method="average")
    return df


def assign_layers(df):
    """Layer 1 artist, subject, broad genre / 2 movement, history, rare genre / 3 material, influence."""
    base = {"Artist": 1, "MainSubject": 1, "Genre": 1, "ArtMovement": 2, "HistoricalContext": 2,
            "MaterialTechnique": 3, "CulturalInfluence": 3}
    n = df["artwork_qid"].nunique()
    ga = df[df["relation_type"] == "Genre"].groupby("context_qid")["artwork_qid"].nunique()
    broad = set(ga[ga >= max(2, 0.02 * n)].index)
    layer = df["relation_type"].map(base).astype(int)
    layer[(df["relation_type"] == "Genre") & ~df["context_qid"].isin(broad)] = 2
    return layer


# ------------------------------------------------------------------ rebuild
def rebuild(old, ents, art_text, ctx_text, layer_fn=assign_layers, log=print):
    """old = existing card CSV; ents = Wikidata entities; art_text / ctx_text = {qid: summary}.
    Returns (cards, edges, audit) where audit lists every old card that is gone, with the reason."""
    f = Facts(ents)
    title = old.drop_duplicates("artwork_qid").set_index("artwork_qid")["artwork_label"].to_dict()
    label = old.drop_duplicates("context_qid").set_index("context_qid")["context_label"].to_dict()
    era = {(r.artwork_qid, r.context_qid) for r in old.itertuples() if r.hop_distance == 1
           and r.relation_type == "HistoricalContext" and r.S_prior < 0.85 * r.w_artemis * r.S_hub}
    # node types that cell J fixed once for the whole graph (e.g. Baroque = HistoricalContext)
    ntype = (old[old["relation_type"].isin(["ArtMovement", "HistoricalContext", "Genre"])]
             .drop_duplicates("context_qid").set_index("context_qid")["relation_type"].to_dict())
    w = old[old["relation_type"] != "CulturalInfluence"].groupby("relation_type")["w_artemis"].first().to_dict()
    name = lambda q: label.get(q) or label_of(ents.get(q)) or title.get(q, q)

    rows, edges = [], {}
    one = {a: g for a, g in old[(old["hop_distance"] == 1) & (old["relation_type"] != "CulturalInfluence")]
           .groupby("artwork_qid")}
    n_new_artist = 0
    for art, t in title.items():
        ea = ents.get(art)
        artists = [x for x in claims(ea, "P170") if label_of(ents.get(x))]
        movements = claims(ea, "P135")
        mine = {}

        def add(x, typ, hop, code, via, factor):
            edges[(art if hop == 1 else via, x)] = code
            if x in mine or (typ != "MainSubject" and overlaps_title(name(x), t)):
                return
            mine[x] = dict(artwork_qid=art, artwork_label=t, context_qid=x, context_label=name(x),
                           relation_type=typ, hop_distance=hop, relation_code=code, via_qid=via,
                           via_label=name(via), factor=factor)
        if art in one:
            for r in one[art].itertuples():
                add(r.context_qid, r.relation_type, 1, r.relation_type, art,
                    0.7 if (art, r.context_qid) in era else 1.0)
        for x in artists:                          # painters lost through the "mul" label
            if x not in mine and f.usable(x):
                add(x, "Artist", 1, "Artist", art, 1.0)
                n_new_artist += x in mine
        for a in artists:                          # painter's own movements and events
            for x in claims(ents.get(a), "P135")[:ARTIST_CAP]:
                if x in ntype or f.usable(x):
                    typ = ntype.get(x, "ArtMovement")
                    add(x, typ, 2, "painter_movement" if typ == "ArtMovement" else "painter_context", a, HOP2_FACTOR)
            for x in claims(ents.get(a), "P793")[:ARTIST_CAP]:
                if ntype.get(x) == "HistoricalContext":     # only events that passed the notebook's filter
                    add(x, "HistoricalContext", 2, "painter_event", a, HOP2_FACTOR)
        for x, code, via, hop in influence_cards(f, art, artists, movements):
            if hop == 3:                           # painter's movement: keep the path in the graph
                edges.setdefault((next((a for a in artists if via in claims(ents.get(a), "P135")), art), via), "painter_movement")
            add(x, "CulturalInfluence", hop, code, via, 1.0 if hop == 1 else HOP2_FACTOR)
        rows += mine.values()
    cards = pd.DataFrame(rows)
    G = nx.Graph()
    G.add_nodes_from(title)
    G.add_edges_from(edges)
    texts = {n: art_text.get(n) or ctx_text.get(n) or name(n) for n in G}
    cards["summary_card"] = [ctx_text.get(c) or art_text.get(c) or l
                             for c, l in zip(cards["context_qid"], cards["context_label"])]
    cards["relation_direction"] = cards["relation_code"].map(DIRECTION).fillna("to_work")
    cards["relation_sentence"] = [
        SENTENCE[c].format(x=l, via=v[:1].upper() + v[1:]) if c in SENTENCE else ""
        for c, l, v in zip(cards["relation_code"], cards["context_label"], cards["via_label"])]
    cards = add_prior(score_cards(cards, G, texts), w, layer_fn)
    log(f"   {len(cards)} cards, {G.number_of_nodes()} nodes, {G.number_of_edges()} directed facts; "
        f"{n_new_artist} Artist cards recovered.")

    new = set(zip(cards["artwork_qid"], cards["context_qid"]))
    gone = old[[k not in new for k in zip(old["artwork_qid"], old["context_qid"])]]
    audit = gone[["artwork_qid", "artwork_label", "context_qid", "context_label", "relation_type", "hop_distance"]]
    first = ["artwork_qid", "artwork_label", "context_qid", "context_label", "relation_type", "hop_distance",
             "relation_code", "relation_direction", "relation_sentence", "via_qid", "via_label"]
    cards = cards[first + [c for c in cards.columns if c not in first + ["factor"]] + ["factor"]]
    e = pd.DataFrame([(s, x, c) for (s, x), c in edges.items()], columns=["source_qid", "target_qid", "relation_code"])
    e.insert(1, "source_label", e["source_qid"].map(name)); e.insert(3, "target_label", e["target_qid"].map(name))
    return cards, e, audit
