import json
import os
import random
import re
import time
import networkx as nx
import numpy as np
import pandas as pd
import requests
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize

# ==============================================================================
# RUN SIZE: how many artworks to collect. Use 50 for a quick test, 1200 for the full run.
# ==============================================================================
N_ARTWORKS = 50

# Main subject settings (what the artwork is about: event, figure, myth, religious story)
MAX_MAIN_SUBJECTS = 3          # max MainSubject cards per artwork
MAX_WIKIPEDIA_SUBJECTS = 2     # max of those that may come from Wikipedia links
KEEP_GENERIC_DEPICTS = False   # True = also keep generic P180 depicts like "woman", "tree", "hat"

HEADERS = {"User-Agent": "ArtContextRecommender/1.0 (mailto:student_research@university.edu)"}
SESSION = requests.Session()
SESSION.headers.update(HEADERS)

WD_CACHE_PATH = "wd_cache_1200.json"
WIKI_CACHE_PATH = "wiki_cache_1200.json"
WIKI_LINKS_CACHE_PATH = "wiki_links_cache.json"   # artwork page -> scored wikilinks
WIKI_QID_CACHE_PATH = "wiki_qid_cache.json"       # Wikipedia title -> Wikidata QID

# Varsa önceki 200'lük cache'i devral, üzerine yazarak devam et
WD_CACHE = {}
for path in ("wd_cache_200.json", WD_CACHE_PATH):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            WD_CACHE.update(json.load(f))

WIKI_CACHE = {}
for path in ("wiki_cache_200.json", WIKI_CACHE_PATH):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            WIKI_CACHE.update(json.load(f))

WIKI_LINKS_CACHE = {}
if os.path.exists(WIKI_LINKS_CACHE_PATH):
    with open(WIKI_LINKS_CACHE_PATH, "r", encoding="utf-8") as f:
        WIKI_LINKS_CACHE = json.load(f)

WIKI_QID_CACHE = {}
if os.path.exists(WIKI_QID_CACHE_PATH):
    with open(WIKI_QID_CACHE_PATH, "r", encoding="utf-8") as f:
        WIKI_QID_CACHE = json.load(f)

NOISY_EVENT_KEYWORDS = (
    "purchasing",
    "acquisition",
    "sale",
    "auction",
    "loan",
    "restoration",
    "exhibition",
    "self-injury",
    "exhumation",
    "funeral",
    "restitution",
)


def save_json_cache(data, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


# ==============================================================================
# HELPER: CACHED & RATE-LIMIT-SAFE WIKIDATA ACTION API
# ==============================================================================
def wd_api(**params):
    url = "https://www.wikidata.org/w/api.php"
    params["format"] = "json"
    for attempt in range(7):
        time.sleep(0.50 + random.uniform(0.05, 0.20))
        try:
            r = SESSION.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                wait = min(60, 5 * (2 ** attempt))
                print(f"   Wikidata busy (HTTP {r.status_code}), backing off {wait}s...")
                time.sleep(wait)
        except requests.RequestException as e:
            wait = min(60, 5 * (2 ** attempt))
            print(f"   Network hiccup ({type(e).__name__}), retrying in {wait}s...")
            time.sleep(wait)
    raise RuntimeError(
        "Wikidata throttled this Colab IP. Progress is saved in wd_cache_1200.json — wait 2 mins or restart runtime and re-run to resume."
    )


def get_entities_batched(qids, props="labels|descriptions|claims|sitelinks"):
    qids = list(dict.fromkeys(qids))
    missing = [q for q in qids if q not in WD_CACHE]
    if missing:
        print(f"   Fetching {len(missing)} uncached Wikidata entities (cached: {len(qids) - len(missing)})...")
    for i in range(0, len(missing), 25):
        batch = "|".join(missing[i : i + 25])
        res = wd_api(action="wbgetentities", ids=batch, props=props, languages="en")
        WD_CACHE.update(res.get("entities", {}))
        if (i // 25) % 4 == 0 or i + 25 >= len(missing):
            save_json_cache(WD_CACHE, WD_CACHE_PATH)
    return {q: WD_CACHE[q] for q in qids if q in WD_CACHE}


def get_claim_qids(entity, prop):
    return [
        c["mainsnak"]["datavalue"]["value"]["id"]
        for c in entity.get("claims", {}).get(prop, [])
        if c["mainsnak"].get("snaktype") == "value"
        and isinstance(c["mainsnak"].get("datavalue", {}).get("value"), dict)
    ]


# ==============================================================================
# MAIN SUBJECT: WHAT THE ARTWORK IS ABOUT (EVENT, FIGURE, MYTH, RELIGIOUS STORY)
# Source 1: Wikidata P921 (main subject) + P180 (depicts), type-filtered.
# Source 2 (gap fill): wikilinks on the artwork's Wikipedia page (lead + Subject/
#   Description/Background/History... sections), resolved to QIDs and type-filtered.
# Every kept subject is a real Wikidata node, so it gets the same 2-sentence card.
# ==============================================================================
# A candidate is kept if it is a human (Q5) or one of its P31 (instance of) class labels matches this
SUBJECT_CLASS_PATTERN = re.compile(
    r"\b(deity|deities|god|goddess|mytholog\w*|myth|legendary|legend|biblical|bible|saint|"
    r"prophet|apostle|angel|archangel|fictional|character|hero|heroine|battle|war|siege|"
    r"revolution|massacre|rebellion|uprising|armed conflict|historical event|event|episode|"
    r"miracle|parable|story|narrative|iconograph\w*|theme)\b"
)
# Humans with these occupations are usually collectors, dealers or other artists on the page
ART_WORLD_OCCUPATIONS = {
    "Q1028181",   # painter
    "Q483501",    # artist
    "Q1281618",   # sculptor
    "Q329439",    # engraver
    "Q11569986",  # printmaker
    "Q15296811",  # draughtsperson
    "Q10732476",  # art collector
    "Q173950",    # art dealer
    "Q1792450",   # art historian
    "Q4164507",   # art critic
    "Q674426",    # curator
    "Q42973",     # architect
    "Q33231",     # photographer
}
# Wikipedia sections that describe what the painting shows
SUBJECT_SECTION_KEYWORDS = (
    "subject", "description", "background", "history", "context", "composition",
    "iconograph", "interpretation", "theme", "content", "depict", "story", "analysis",
    "painting", "symbol", "narrative",
)
SKIP_SECTION_KEYWORDS = (
    "provenance", "exhibition", "reference", "see also", "external link", "note",
    "further reading", "bibliography", "source", "legacy", "copies", "conservation",
    "restoration", "acquisition", "theft", "gallery",
)


def wiki_api(**params):
    url = "https://en.wikipedia.org/w/api.php"
    params["format"] = "json"
    for attempt in range(5):
        time.sleep(0.15)
        try:
            r = SESSION.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                wait = min(60, 5 * (2 ** attempt))
                print(f"   Wikipedia busy (HTTP {r.status_code}), backing off {wait}s...")
                time.sleep(wait)
        except requests.RequestException as e:
            wait = min(60, 5 * (2 ** attempt))
            print(f"   Network hiccup ({type(e).__name__}), retrying in {wait}s...")
            time.sleep(wait)
    return {}


def get_entities_with_claims(qids):
    """Like get_entities_batched, but refetches entities that were cached without claims."""
    qids = list(dict.fromkeys(qids))
    for q in qids:
        ent = WD_CACHE.get(q)
        if isinstance(ent, dict) and "claims" not in ent and "missing" not in ent:
            del WD_CACHE[q]
    return get_entities_batched(qids, props="labels|descriptions|claims|sitelinks")


def label_overlaps_title(label, art_label):
    """Same self-reference rule as the scoring step: 'Paris' in 'The Judgment of Paris'."""
    a, b = label.lower(), art_label.lower()
    return bool(a) and (a in b or b in a)


# Checked by hand (26 Dec 2026): main subjects (P921) the class patterns miss, and everyday words they let through.
KEEP_P921_QIDS = {
    "Q618057",  # Holy Family
    "Q7971587",  # Washington's crossing of the Delaware River
    "Q1565509",  # HMS Temeraire
    "Q5271357",  # Diana and Actaeon
    "Q5456",  # Andes
    "Q1821239",  # Day of Judgment
    "Q494762",  # Leda and the Swan
    "Q319260",  # Treaty of Paris
    "Q83160",  # Prometheus
    "Q1784308",  # Judgement of Paris
    "Q974896",  # Nehushtan
    "Q1446512",  # Life of the Virgin
    "Q1423353",  # Au Lapin Agile
    "Q14260276",  # Twelfth Night
    "Q42537",  # flag of the United States
    "Q504136",  # Render unto Caesar
}
NOT_SUBJECT_QIDS = {
    "Q49836",  # wedding
    "Q1311",  # winter
    "Q215548",  # jester
    "Q203",  # 5
    "Q8068",  # flood
    "Q1312",  # spring
    "Q42857",  # prophet
    "Q898830",  # procession
}


def is_stated_main_subject(ent, creator_qids):
    """A P921 value counts as the subject even if its name is in the title (Pallas Athena -> Athena) or the
    sitter was an artist. It still needs a Wikipedia page and cannot be the painter or the painting itself."""
    if not isinstance(ent, dict) or ent.get("id") in creator_qids:
        return False
    if not ent.get("sitelinks", {}).get("enwiki", {}).get("title"):
        return False
    return "Q5" in get_claim_qids(ent, "P31") or ent.get("id") in KEEP_P921_QIDS


def is_subject_entity(ent, class_labels, creator_qids):
    """Keep humans, deities, mythological/religious figures, events, battles, wars, stories."""
    if not isinstance(ent, dict) or ent.get("id") in creator_qids:
        return False
    classes = get_claim_qids(ent, "P31")
    if "Q5" not in classes and not any(
        SUBJECT_CLASS_PATTERN.search(class_labels.get(c, "").lower()) for c in classes
    ):
        return False
    if any(kw in class_labels.get(c, "").lower() for c in classes for kw in NOISY_EVENT_KEYWORDS):
        return False
    if set(get_claim_qids(ent, "P106")) & ART_WORLD_OCCUPATIONS:
        return False
    return True


def strip_wikitext_templates(text):
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<ref[^>]*/>", "", text)
    text = re.sub(r"<ref[^>]*>.*?</ref>", "", text, flags=re.S)
    prev = None
    while prev != text:  # remove {{...}} (infoboxes, citations) from the inside out
        prev = text
        text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"\[\[(?:File|Image):(?:[^\[\]]|\[\[[^\[\]]*\]\])*\]\]", "", text)  # images + captions
    return text


LINK_RE = re.compile(r"\[\[([^\[\]|#]+)(?:#[^\[\]|]*)?(?:\|[^\[\]]*)?\]\]")


def extract_scored_links(wikitext):
    """Score wikilinks by position: first lead sentence 4, rest of lead 3, subject sections 2.
    Each extra mention adds 0.5 (capped at +1.5)."""
    text = strip_wikitext_templates(wikitext)
    parts = re.split(r"^(==+)\s*(.*?)\s*\1\s*$", text, flags=re.M)
    lead = parts[0]
    sections = [(parts[i + 1], parts[i + 2]) for i in range(1, len(parts) - 2, 3)]

    scored = {}

    def add(chunk, weight):
        for m in LINK_RE.finditer(chunk):
            title = m.group(1).strip()
            if not title or ":" in title:  # File:, Category:, wikt: ...
                continue
            title = title[0].upper() + title[1:]
            best, count = scored.get(title, (0.0, 0))
            scored[title] = (max(best, weight), count + 1)

    lead_parts = re.split(r"(?<=[.!?])\s+(?=[A-Z'\[])", lead.strip(), maxsplit=1)
    add(lead_parts[0], 4.0)                                       # first sentence
    add(lead_parts[1] if len(lead_parts) > 1 else "", 3.0)       # rest of the lead
    current_ok = False
    for heading, body in sections:
        h = heading.lower()
        if any(kw in h for kw in SKIP_SECTION_KEYWORDS):
            current_ok = False
            continue
        current_ok = any(kw in h for kw in SUBJECT_SECTION_KEYWORDS)
        if current_ok:
            add(body, 2.0)

    return {t: w + min(1.5, 0.5 * (n - 1)) for t, (w, n) in scored.items()}


def fetch_wikipedia_links(titles):
    missing = [t for t in dict.fromkeys(titles) if t and t not in WIKI_LINKS_CACHE]
    if missing:
        print(f"   Fetching wikitext for {len(missing)} artwork pages (cached: {len(titles) - len(missing)})...")
    for i, t in enumerate(missing):
        res = wiki_api(action="parse", page=t, prop="wikitext", redirects=1, formatversion=2)
        wikitext = res.get("parse", {}).get("wikitext", "")
        WIKI_LINKS_CACHE[t] = extract_scored_links(wikitext) if wikitext else {}
        if i % 25 == 0 or i + 1 == len(missing):
            save_json_cache(WIKI_LINKS_CACHE, WIKI_LINKS_CACHE_PATH)
    return {t: WIKI_LINKS_CACHE.get(t, {}) for t in titles}


def resolve_titles_to_qids(titles):
    missing = [t for t in dict.fromkeys(titles) if t not in WIKI_QID_CACHE]
    if missing:
        print(f"   Resolving {len(missing)} linked Wikipedia titles to Wikidata QIDs...")
    for i in range(0, len(missing), 50):
        batch = missing[i : i + 50]
        res = wiki_api(
            action="query", prop="pageprops", ppprop="wikibase_item",
            redirects=1, titles="|".join(batch),
        )
        q = res.get("query", {})
        back = {}
        for n in q.get("normalized", []) + q.get("redirects", []):
            back.setdefault(n["to"], []).append(n["from"])
        found = {}
        for p in q.get("pages", {}).values():
            qid = p.get("pageprops", {}).get("wikibase_item", "")
            stack = [p.get("title", "")]
            while stack:  # map the final title back through redirects/normalization
                t = stack.pop()
                found[t] = qid
                stack.extend(back.get(t, []))
        for t in batch:
            WIKI_QID_CACHE[t] = found.get(t, "")
        if (i // 50) % 5 == 0 or i + 50 >= len(missing):
            save_json_cache(WIKI_QID_CACHE, WIKI_QID_CACHE_PATH)
    return {t: WIKI_QID_CACHE.get(t, "") for t in titles}


def collect_main_subjects(selected_artworks):
    """Returns {artwork_qid: [(subject_qid, source, score), ...]} with at most MAX_MAIN_SUBJECTS."""
    print("   Collecting MainSubject: Wikidata P921/P180 first, Wikipedia links for the gaps...")
    wd_cands = {}
    for item in selected_artworks:
        ent = item["entity"]
        cands = [(q, "wikidata_P921") for q in get_claim_qids(ent, "P921")[:10]]
        cands += [(q, "wikidata_P180") for q in get_claim_qids(ent, "P180")[:10]]
        wd_cands[item["qid"]] = cands

    # Wikipedia link candidates for every artwork (cheap once cached; used only for gaps)
    art_wiki = {
        item["qid"]: item["entity"].get("sitelinks", {}).get("enwiki", {}).get("title", "")
        for item in selected_artworks
    }
    links = fetch_wikipedia_links(list(art_wiki.values()))
    title_qid = resolve_titles_to_qids(sorted({t for sc in links.values() for t in sc}))

    all_cands = {q for c in wd_cands.values() for q, _ in c} | {q for q in title_qid.values() if q}
    cand_ents = get_entities_with_claims(all_cands)
    class_qids = {c for e in cand_ents.values() if isinstance(e, dict) for c in get_claim_qids(e, "P31")}
    class_ents = get_entities_batched(class_qids, props="labels|descriptions|sitelinks")
    class_labels = {
        c: (e.get("labels", {}).get("en", {}).get("value", "") if isinstance(e, dict) else "")
        for c, e in class_ents.items()
    }

    def cand_label(q):
        e = cand_ents.get(q)
        return e.get("labels", {}).get("en", {}).get("value", "") if isinstance(e, dict) else ""

    main_subjects = {}
    for item in selected_artworks:
        a_qid, a_label = item["qid"], item["label"]
        creators = set(get_claim_qids(item["entity"], "P170")) | {a_qid}
        chosen, seen = [], set()

        for q, src in wd_cands[a_qid]:
            lab = cand_label(q)
            # No title check here: Wikidata states these subjects (the check stays for the Wikipedia gap fill)
            if q in seen or not lab or q in NOT_SUBJECT_QIDS:
                continue
            if (KEEP_GENERIC_DEPICTS or is_subject_entity(cand_ents.get(q), class_labels, creators)
                    or (src == "wikidata_P921" and is_stated_main_subject(cand_ents.get(q), creators))):
                chosen.append((q, src, 5.0))
                seen.add(q)

        if not chosen:  # gap fill from the artwork's own Wikipedia page
            wiki_ranked = []
            for title, score in links.get(art_wiki[a_qid], {}).items():
                q = title_qid.get(title, "")
                lab = cand_label(q)
                if not q or q in seen or not lab or label_overlaps_title(lab, a_label):
                    continue
                if is_subject_entity(cand_ents.get(q), class_labels, creators):
                    wiki_ranked.append((q, "wikipedia_link", score))
                    seen.add(q)
            wiki_ranked.sort(key=lambda x: -x[2])
            chosen = wiki_ranked[:MAX_WIKIPEDIA_SUBJECTS]

        main_subjects[a_qid] = chosen[:MAX_MAIN_SUBJECTS]
    return main_subjects


# ==============================================================================
# PHASE 1: SCALABLE 1,200-ARTWORK KNOWLEDGE GRAPH CONSTRUCTION
# ==============================================================================
def build_knowledge_graph(n_graph=1200, n_eval=1200, per_museum=250):
    museums = {
        "Q160236": "The Met",
        "Q188740": "MoMA",
        "Q239303": "Art Institute of Chicago",
        "Q19675": "Louvre",
        "Q180788": "National Gallery (London)",
        "Q214867": "National Gallery of Art (DC)",
        "Q190804": "Rijksmuseum",
        "Q160112": "Museo del Prado",
        "Q51252": "Uffizi Gallery",
        "Q23402": "Musée d'Orsay",
        "Q430682": "Tate",
        "Q132783": "State Hermitage Museum",
        "Q95569": "Kunsthistorisches Museum",
        "Q152838": "Gemäldegalerie Berlin",
        "Q160238": "Alte Pinakothek",
        "Q49133": "Museum of Fine Arts Boston",
        "Q510324": "Philadelphia Museum of Art",
        "Q731126": "J. Paul Getty Museum",
        "Q842858": "Nationalmuseum Stockholm",
        "Q2970522": "Mauritshuis",
        "Q182254": "Museo Thyssen-Bornemisza",
        "Q17153751": "Museo Reina Sofía",
        "Q679527": "Art Gallery of Ontario",
        "Q1976985": "Städel Museum",
        "Q812285": "Gallerie dell'Accademia",
        "Q2051997": "Pushkin State Museum",
        "Q1918635": "Yale University Art Gallery",
        "Q636400": "Courtauld Gallery",
    }
    search_cache_key = f"_search_pool_v3_{len(museums)}_{per_museum}"
    if search_cache_key in WD_CACHE:
        raw_qids = WD_CACHE[search_cache_key]
        print(f"1. Loaded {len(raw_qids)} candidate artwork QIDs from local cache.")
    else:
        raw_qids = []
        print(f"1. Searching paintings across {len(museums)} major museum collections...")
        for m_qid, m_name in museums.items():
            res = wd_api(
                action="query",
                list="search",
                srnamespace=0,
                srlimit=per_museum,
                srsearch=f"haswbstatement:P31=Q3305213 haswbstatement:P195={m_qid}",
            )
            found = [h["title"] for h in res.get("query", {}).get("search", [])]
            raw_qids.extend(found)
            print(f"   Found {len(found)} raw candidates from {m_name}")
        raw_qids = list(dict.fromkeys(raw_qids))
        WD_CACHE[search_cache_key] = raw_qids
        save_json_cache(WD_CACHE, WD_CACHE_PATH)

    print(f"2. Filtering & ranking {len(raw_qids)} artworks by documentation richness (sitelinks)...")
    all_art_entities = get_entities_batched(
        raw_qids, props="labels|descriptions|claims|sitelinks"
    )

    scored_artworks = []
    for a_qid, ent in all_art_entities.items():
        if not isinstance(ent, dict):
            continue
        a_label = ent.get("labels", {}).get("en", {}).get("value", "")
        enwiki = ent.get("sitelinks", {}).get("enwiki", {}).get("title", "")
        n_sitelinks = len(ent.get("sitelinks", {}))
        movements = get_claim_qids(ent, "P135")
        artists = get_claim_qids(ent, "P170")

        # Require English Wikipedia article, creator, and >=2 language sitelinks
        if a_label and enwiki and artists and n_sitelinks >= 2:
            scored_artworks.append({
                "qid": a_qid,
                "label": a_label,
                "movement": movements[0] if movements else "Unknown",
                "sitelinks": n_sitelinks,
                "entity": ent,
            })

    scored_artworks.sort(key=lambda x: x["sitelinks"], reverse=True)
    selected_artworks = scored_artworks[:n_graph]

    if n_eval >= len(selected_artworks):
        eval_qids = [x["qid"] for x in selected_artworks]
    else:
        max_per_mov = max(3, (n_eval // 10) + 1)
        eval_qids, mov_counts = [], {}
        for item in selected_artworks:
            mov = item["movement"]
            if mov_counts.get(mov, 0) < max_per_mov:
                eval_qids.append(item["qid"])
                mov_counts[mov] = mov_counts.get(mov, 0) + 1
            if len(eval_qids) == n_eval:
                break

    print(
        f"   Qualified pool: {len(scored_artworks)} | Selected {len(selected_artworks)} graph artworks and {len(eval_qids)} target artworks."
    )

    ONE_HOP_PROPS = {
        "P135": "ArtMovement",
        "P170": "Artist",
        "P186": "MaterialTechnique",
        "P136": "Genre",
        # P921/P180 MainSubject are handled by collect_main_subjects() below (type-filtered + Wikipedia gap fill)
        "P793": "HistoricalEvent",
        "P737": "CulturalInfluence",
    }

    G = nx.Graph()
    artist_qids = set()
    all_ctx_qids = set()

    for item in selected_artworks:
        a_qid = item["qid"]
        ent = item["entity"]
        a_label = item["label"]
        a_desc = ent.get("descriptions", {}).get("en", {}).get("value", "") or ""
        a_wiki = ent.get("sitelinks", {}).get("enwiki", {}).get("title", "") or ""

        G.add_node(
            a_qid,
            label=a_label,
            desc=a_desc,
            wiki_title=a_wiki,
            node_type="Artwork",
        )

        for prop, rel_type in ONE_HOP_PROPS.items():
            for c_qid in get_claim_qids(ent, prop)[:10]:
                if c_qid == a_qid:
                    continue
                if c_qid not in G:
                    G.add_node(c_qid, node_type="Context", rel_type=rel_type)
                G.add_edge(a_qid, c_qid, relation=rel_type)
                all_ctx_qids.add(c_qid)
                if prop == "P170":
                    artist_qids.add(c_qid)

    # MainSubject (1-hop only): Wikidata P921/P180 first, then Wikipedia wikilinks for the gaps
    main_subjects = collect_main_subjects(selected_artworks)
    for a_qid, subjects in main_subjects.items():
        for c_qid, source, score in subjects:
            if c_qid not in G:
                G.add_node(c_qid, node_type="Context", rel_type="MainSubject")
            G.add_edge(a_qid, c_qid, relation="MainSubject", source=source, ms_score=float(score))
            all_ctx_qids.add(c_qid)

    # 2-Hop expansion via Artist (CulturalInfluence, ArtMovement, HistoricalEvent)
    print(f"3. Expanding 2-hop relations for {len(artist_qids)} artists...")
    artist_entities = get_entities_batched(
        artist_qids, props="labels|descriptions|claims|sitelinks"
    )
    TWO_HOP_PROPS = {
        "P737": "CulturalInfluence",
        "P135": "ArtMovement",
        "P793": "HistoricalEvent",
    }
    for p_qid, p_ent in artist_entities.items():
        if not isinstance(p_ent, dict):
            continue
        for prop, rel_type in TWO_HOP_PROPS.items():
            for c_qid in get_claim_qids(p_ent, prop)[:5]:
                if c_qid == p_qid:
                    continue
                if c_qid not in G:
                    G.add_node(c_qid, node_type="Context", rel_type=rel_type)
                G.add_edge(p_qid, c_qid, relation=rel_type)
                all_ctx_qids.add(c_qid)

    # Fetch labels, Wikidata descriptions, and Wikipedia slugs for all context nodes
    print(f"4. Fetching metadata for {len(all_ctx_qids)} context nodes...")
    ctx_entities = get_entities_batched(
        all_ctx_qids, props="labels|descriptions|sitelinks"
    )
    for c_qid, c_ent in ctx_entities.items():
        if c_qid not in G or not isinstance(c_ent, dict):
            continue
        c_label = c_ent.get("labels", {}).get("en", {}).get("value", "")
        if not c_label:
            G.remove_node(c_qid)
            continue

        # Remove non-historical administrative/biographical event nodes directly
        if G.nodes[c_qid].get("rel_type") == "HistoricalEvent" and any(
            kw in c_label.lower() for kw in NOISY_EVENT_KEYWORDS
        ):
            G.remove_node(c_qid)
            continue

        G.nodes[c_qid]["label"] = c_label
        G.nodes[c_qid]["desc"] = (
            c_ent.get("descriptions", {}).get("en", {}).get("value", "") or ""
        )
        G.nodes[c_qid]["wiki_title"] = (
            c_ent.get("sitelinks", {}).get("enwiki", {}).get("title", "") or ""
        )

    print(f"Knowledge Graph built: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges.")
    return G, eval_qids, main_subjects


def fetch_wikipedia_summaries(G):
    """Batch-fetches 2-sentence Wikipedia lead extracts with disk caching."""
    titles = list({
        data.get("wiki_title", "")
        for _, data in G.nodes(data=True)
        if data.get("wiki_title", "")
    })
    missing_titles = [t for t in titles if t not in WIKI_CACHE]
    print(
        f"5. Batch-fetching Wikipedia summaries ({len(missing_titles)} uncached, {len(titles) - len(missing_titles)} cached)..."
    )

    for i in range(0, len(missing_titles), 20):
        batch = missing_titles[i : i + 20]
        try:
            r = SESSION.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "prop": "extracts",
                    "exintro": 1,
                    "explaintext": 1,
                    "exsentences": 2,
                    "redirects": 1,
                    "titles": "|".join(batch),
                    "format": "json",
                },
                timeout=20,
            ).json()

            pages = r.get("query", {}).get("pages", {})
            norm_map = {n["to"]: n["from"] for n in r.get("query", {}).get("normalized", [])}
            redir_map = {rd["to"]: rd["from"] for rd in r.get("query", {}).get("redirects", [])}

            found_in_batch = {}
            for p in pages.values():
                t = p.get("title", "")
                ext = p.get("extract", "").strip()
                orig = redir_map.get(t, t)
                orig = norm_map.get(orig, orig)
                if ext:
                    found_in_batch[orig] = ext
                    found_in_batch[t] = ext

            for t in batch:
                WIKI_CACHE[t] = found_in_batch.get(t, "")
            if (i // 20) % 5 == 0 or i + 20 >= len(missing_titles):
                save_json_cache(WIKI_CACHE, WIKI_CACHE_PATH)
        except Exception:
            pass
        time.sleep(0.15)

    summaries = {}
    for qid, data in G.nodes(data=True):
        label = data.get("label", qid)
        wt = data.get("wiki_title", "")
        desc = data.get("desc", "")
        ext = WIKI_CACHE.get(wt, "")

        if ext:
            summaries[qid] = f"{label}: {ext}"
        elif desc:
            summaries[qid] = f"{label}: {desc}"
        else:
            summaries[qid] = label

    return summaries


# ==============================================================================
# PHASE 2: CONTENT-BASED BASELINE SCORING ENGINE (LSA TEXT, PPR, BIPARTITE AA)
# ==============================================================================
def encode_texts(texts, n_components=128):
    """Zero-dependency dense text encoder using TF-IDF + TruncatedSVD (LSA)."""
    vec = TfidfVectorizer(
        ngram_range=(1, 2),
        stop_words="english",
        sublinear_tf=True,
        max_features=8000,
    )
    tfidf_mat = vec.fit_transform(texts)
    k = min(n_components, tfidf_mat.shape[0] - 1, tfidf_mat.shape[1] - 1)
    svd = TruncatedSVD(n_components=k, random_state=42)
    dense_vecs = svd.fit_transform(tfidf_mat)
    return normalize(dense_vecs)


def compute_baseline_scores(G, summaries, target_artwork_qids, alpha=0.6):
    print("6. Encoding rich text summaries with TF-IDF + TruncatedSVD (LSA)...")
    node_ids = list(G.nodes())
    embeddings = encode_texts([summaries[nid] for nid in node_ids], n_components=128)
    emb_map = dict(zip(node_ids, embeddings))

    context_nodes = {n for n, d in G.nodes(data=True) if d.get("node_type") == "Context"}
    artwork_nodes = {n for n, d in G.nodes(data=True) if d.get("node_type") == "Artwork"}
    degrees = dict(G.degree())
    results = []

    print(f"7. Computing PPR, Adamic-Adar, and LSA scores across {len(target_artwork_qids)} artworks...")
    for idx, art_qid in enumerate(target_artwork_qids):
        if art_qid not in G:
            continue
        if (idx + 1) % 300 == 0:
            print(f"   Processed {idx + 1}/{len(target_artwork_qids)} artworks...")

        art_label = G.nodes[art_qid]["label"]
        ppr = nx.pagerank(G, alpha=0.85, personalization={art_qid: 1.0}, tol=1e-5, max_iter=60)
        two_hop = nx.single_source_shortest_path_length(G, art_qid, cutoff=2)

        candidates = []
        for c, dist in two_hop.items():
            if c not in context_nodes:
                continue
            c_label = G.nodes[c]["label"]
            rel_type = G.nodes[c].get("rel_type", "Unknown")
            if dist == 1 and G.edges[art_qid, c].get("relation") == "MainSubject":
                rel_type = "MainSubject"  # node may also be e.g. an Artist elsewhere; the edge says why it is here
            if rel_type != "MainSubject" and (
                    c_label.lower() in art_label.lower() or art_label.lower() in c_label.lower()):
                continue
            if rel_type == "MainSubject" and dist > 1:
                continue
            candidates.append(c)

        if not candidates:
            continue

        # Bipartite-aware Adamic-Adar
        art_neighbors = set(G.neighbors(art_qid))
        aa_scores = []
        for c in candidates:
            direct_common = art_neighbors & set(G.neighbors(c))
            score = sum(1.0 / np.log2(max(degrees[z], 2)) for z in direct_common)
            if score == 0.0:
                c_arts = set(G.neighbors(c)) & artwork_nodes
                for other_c in art_neighbors:
                    if other_c != c:
                        shared_arts = c_arts & (set(G.neighbors(other_c)) & artwork_nodes)
                        score += sum(1.0 / np.log2(max(degrees[a], 2)) for a in shared_arts) * 0.25
            aa_scores.append(score)

        art_vec = emb_map[art_qid].reshape(1, -1)
        cand_vecs = np.vstack([emb_map[c] for c in candidates])
        text_sims = cosine_similarity(art_vec, cand_vecs)[0]

        clean_relations = []
        for c in candidates:
            rel = G.nodes[c].get("rel_type", "Unknown")
            if two_hop[c] == 1 and G.edges[art_qid, c].get("relation") == "MainSubject":
                rel = "MainSubject"
            if two_hop[c] == 2 and rel == "Artist":
                rel = "CulturalInfluence"
            clean_relations.append(rel)

        df_cand = pd.DataFrame({
            "artwork_qid": art_qid,
            "artwork_label": art_label,
            "context_qid": candidates,
            "context_label": [G.nodes[c]["label"] for c in candidates],
            "relation_type": clean_relations,
            "hop_distance": [two_hop[c] for c in candidates],
            "S_deg": [degrees[c] for c in candidates],
            "S_PPR": [ppr.get(c, 0.0) for c in candidates],
            "S_AA": aa_scores,
            "S_text": text_sims,
            "summary_card": [summaries[c] for c in candidates],
        })

        for col in ["S_text", "S_PPR"]:
            c_min, c_max = df_cand[col].min(), df_cand[col].max()
            df_cand[f"{col}_norm"] = (df_cand[col] - c_min) / (c_max - c_min + 1e-9)

        df_cand["R_base"] = alpha * df_cand["S_text_norm"] + (1 - alpha) * df_cand["S_PPR_norm"]
        results.append(df_cand)

    return pd.concat(results, ignore_index=True)


def check_k_core(df, k):
    sub = df[["artwork_qid", "context_qid"]].drop_duplicates().copy()
    while True:
        u_ok = sub.groupby("artwork_qid")["context_qid"].transform("size") >= k
        i_ok = sub.groupby("context_qid")["artwork_qid"].transform("size") >= k
        keep = u_ok & i_ok
        if keep.all():
            return sub
        sub = sub[keep]


def main_subject_report(G, main_subjects, summaries, path):
    """One row per (artwork, main subject) so the run can be hand-checked."""
    rows = []
    for a_qid, subjects in main_subjects.items():
        a_label = G.nodes[a_qid]["label"] if a_qid in G else a_qid
        if not subjects:
            rows.append({"artwork_qid": a_qid, "artwork_label": a_label, "context_qid": "",
                         "context_label": "", "source": "none", "ms_score": 0.0, "summary_card": ""})
        for c_qid, source, score in subjects:
            rows.append({
                "artwork_qid": a_qid,
                "artwork_label": a_label,
                "context_qid": c_qid,
                "context_label": G.nodes[c_qid].get("label", c_qid) if c_qid in G else c_qid,
                "source": source,
                "ms_score": score,
                "summary_card": summaries.get(c_qid, ""),
            })
    rep = pd.DataFrame(rows)
    rep.to_csv(path, index=False)

    n = len(main_subjects)
    has = {a for a, s in main_subjects.items() if s}
    from_wd = {a for a, s in main_subjects.items() if any(x[1].startswith("wikidata") for x in s)}
    from_wp = {a for a, s in main_subjects.items() if any(x[1] == "wikipedia_link" for x in s)}
    print(f"\nMainSubject coverage: {len(has)}/{n} artworks ({len(has) / max(n, 1) * 100:.0f}%)")
    print(f"   from Wikidata P921/P180: {len(from_wd)} | from Wikipedia links (gap fill): {len(from_wp)} | none: {n - len(has)}")
    print(f"   Saved per-artwork list for hand-checking: '{path}'")
    return rep


if __name__ == "__main__":
    # Run size is set by N_ARTWORKS at the top of this cell (50 = test, 1200 = full run)
    G, target_eval_qids, main_subjects = build_knowledge_graph(
        n_graph=N_ARTWORKS, n_eval=N_ARTWORKS, per_museum=250
    )
    summaries = fetch_wikipedia_summaries(G)

    df_clean = compute_baseline_scores(G, summaries, target_eval_qids, alpha=0.6)
    OUT_CSV = f"phase1_phase2_clean_{N_ARTWORKS}artworks.csv"
    df_clean.to_csv(OUT_CSV, index=False)
    main_subject_report(G, main_subjects, summaries, f"main_subjects_{N_ARTWORKS}artworks.csv")

    for _, data in G.nodes(data=True):
        for k, v in list(data.items()):
            if v is None:
                data[k] = ""
    nx.write_gexf(G, f"artwork_knowledge_graph_{N_ARTWORKS}.gexf")

    word_counts = df_clean["summary_card"].apply(lambda x: len(str(x).split()))
    print(f"\nDone! Graph size: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges.")
    print(
        f"Saved '{OUT_CSV}' ({len(df_clean)} pairs | "
        f"{df_clean['artwork_qid'].nunique()} artworks | {df_clean['context_qid'].nunique()} contexts)."
    )
    print(
        f"Summary quality: 1-word cards = {(word_counts == 1).mean()*100:.1f}% | Mean words/card = {word_counts.mean():.1f}"
    )
    print("Clean relation breakdown:\n", df_clean["relation_type"].value_counts().to_string())

    # Guideline k-core önizlemesi
    for k_val in (5, 3):
        kc = check_k_core(df_clean, k_val)
        print(
            f"[Toolkit {k_val}-core preview] artworks={kc['artwork_qid'].nunique()}, "
            f"contexts={kc['context_qid'].nunique()}, interactions={len(kc)}"
        )