# Cells to paste into exam_main_subject_v2.ipynb, after the 'STEP 6 — QUALITY REPORT' cell.
# Each '# %%' block below is ONE new cell, in this order.


# %% ===== CELL A  ADD-ON DEFINITIONS =====
# ==============================================================================
# ADD-ON DEFINITIONS (v3 additions for exam_main_subject_v2.ipynb) — definitions only, fast
# Run after cells 0-3. Redefines a few v2 functions and adds the new ones.
# ==============================================================================
def is_provenance_label(label):
    """True for object-history events (sale, theft, restoration of the painting...).
    Eras such as 'Bourbon Restoration in France' or 'Meiji Restoration' are kept."""
    l = label.lower().strip()
    if l == "restoration" or l.startswith("restoration of") or "conservation" in l:
        return True
    return any(kw in l for kw in PROVENANCE_EVENT_KEYWORDS if kw != "restoration")



def add_context_metadata(G):
    """Labels, descriptions and Wikipedia titles for every context node + noise cleaning."""
    all_ctx_qids = {n for n, d in G.nodes(data=True) if d.get("node_type") == "Context"}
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
        if G.nodes[c_qid].get("rel_type") in ("HistoricalEvent", "HistoricalContext") and is_provenance_label(c_label):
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
    return G



def extract_page_links(wikitext):
    """Raw links per part of the page. Scoring happens later, so changing the rules needs no refetch."""
    text = strip_wikitext_templates(wikitext)
    parts = re.split(r"^(==+)\s*(.*?)\s*\1\s*$", text, flags=re.M)
    lead = parts[0].strip()
    sections = [(len(parts[i]), parts[i + 1], parts[i + 2]) for i in range(1, len(parts) - 2, 3)]

    def links(chunk):
        out = []
        for m in LINK_RE.finditer(chunk):
            title = m.group(1).strip()
            if title and ":" not in title:  # skip File:, Category:, wikt: ...
                out.append(title[0].upper() + title[1:])
        return out

    lead_parts = re.split(r"(?<=[.!?])\s+(?=[A-Z'\[])", lead, maxsplit=1)
    return {
        "first_sentence": links(lead_parts[0]),
        "lead_rest": links(lead_parts[1] if len(lead_parts) > 1 else ""),
        "sections": [[lvl, h, links(b)] for lvl, h, b in sections],
        # opening 2 sentences of every section (plain text + its links), used for HistoricalContext
        "openings": [[lvl, h, plain_text(first_sentences(b, 2)), links(first_sentences(b, 2))] for lvl, h, b in sections],
    }


def first_sentences(chunk, n=2):
    body = chunk.strip()
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z'\[])", body, maxsplit=n)
    return " ".join(parts[:n])


def plain_text(wikitext):
    t = re.sub(r"\[\[(?:[^\[\]|]*\|)?([^\[\]]*)\]\]", r"\1", wikitext)  # [[a|b]] -> b
    t = re.sub(r"'{2,}", "", t)
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"\s+", " ", t).strip()


def fetch_page_entries(titles, need_openings=False):
    """Parsed link data per artwork page, cached in wiki_page_links_cache.json.
    need_openings=True refetches older cache entries that lack section openings (once)."""
    def is_missing(t):
        e = WIKI_LINKS_CACHE.get(t)
        return e is None or (need_openings and "openings" not in e)

    missing = [t for t in dict.fromkeys(titles) if t and is_missing(t)]
    if missing:
        print(f"   Fetching wikitext for {len(missing)} artwork pages (cached: {len(set(titles)) - len(missing)})...")
    for i, t in enumerate(missing):
        res = wiki_api(action="parse", page=t, prop="wikitext", redirects=1, formatversion=2)
        wikitext = res.get("parse", {}).get("wikitext", "")
        WIKI_LINKS_CACHE[t] = (
            extract_page_links(wikitext) if wikitext
            else {"first_sentence": [], "lead_rest": [], "sections": [], "openings": []}
        )
        if i % 25 == 0 or i + 1 == len(missing):
            save_json_cache(WIKI_LINKS_CACHE, WIKI_LINKS_CACHE_PATH)
    return {t: WIKI_LINKS_CACHE.get(t, {}) for t in titles}


def fetch_wikipedia_links(titles):
    pages = fetch_page_entries(titles)
    return {t: score_page_links(pages.get(t, {})) for t in titles}



# ==============================================================================
# HISTORICAL CONTEXT HELPERS (events, eras and figures behind the artwork) — Layer 2
# Tier 1: Wikidata P793 events on the artwork and its artist (filtered), plus the wider
#         event that a MainSubject event is part of (P361), e.g. Siege of Breda -> Eighty Years' War.
# Tier 2: era mapping: artwork P2348 period, then year (P571) + country of origin (P495, else the
#         artist's citizenship P27) looked up in ERA_TABLE, then the movement's P2348 period.
# Tier 3: links in the first 2 sentences of "Background" / "History" / "Historical context"
#         sections of the artwork's Wikipedia page (events, periods, historical people).
# Every card is a real Wikidata node with its own 2-sentence Wikipedia summary.
# ==============================================================================
MAX_HISTORICAL_CONTEXT = 3     # max HistoricalContext cards per artwork (events/figures + eras)
MAX_ERA_CARDS = 1              # of those, max era cards (Tier 2)

HISTORY_SECTION_KEYWORDS = ("background", "history", "historical", "context", "creation", "commission", "origin")
HIST_CLASS_PATTERN = re.compile(
    r"\b(battle|war|siege|revolution|massacre|rebellion|uprising|armed conflict|conflict|"
    r"historical event|event|historical period|period|era|age|dynasty|empire|kingdom|"
    r"treaty|reign|crisis|epidemic|pandemic|plague|coronation|expedition|conquest|invasion|"
    r"occupation|independence|reformation|restoration|political movement)\b"
)
NOT_HIST_CLASS_PATTERN = re.compile(
    r"\b(art movement|artistic movement|art style|painting|artwork|museum|exhibition|"
    r"sporting event|film|album|song|novel|book|video game|television|country|sovereign state|"
    r"city|capital|municipality|human settlement|building|church)\b"
)

# Tier 2 era table: (country keywords, start year, end year, English Wikipedia title)
# Country keywords are matched against the English label of P495 / the artist's P27.
ERA_TABLE = [
    (("netherlands", "dutch republic", "holland"), 1588, 1672, "Dutch Golden Age"),
    (("netherlands", "dutch republic", "holland"), 1568, 1648, "Eighty Years' War"),
    (("belgium", "flanders", "spanish netherlands", "southern netherlands", "brabant"), 1556, 1714, "Spanish Netherlands"),
    (("spain", "castile", "aragon"), 1492, 1681, "Spanish Golden Age"),
    (("spain",), 1807, 1814, "Peninsular War"),
    (("spain",), 1936, 1939, "Spanish Civil War"),
    (("france",), 1562, 1598, "French Wars of Religion"),
    (("france",), 1643, 1715, "Louis XIV"),
    (("france",), 1789, 1799, "French Revolution"),
    (("france",), 1804, 1814, "First French Empire"),
    (("france",), 1814, 1830, "Bourbon Restoration in France"),
    (("france",), 1830, 1848, "July Monarchy"),
    (("france",), 1852, 1870, "Second French Empire"),
    (("france",), 1853, 1870, "Haussmann's renovation of Paris"),
    (("france",), 1871, 1914, "Belle Époque"),
    (("united kingdom", "great britain", "england", "scotland", "ireland", "wales"), 1714, 1837, "Georgian era"),
    (("united kingdom", "great britain", "england", "scotland", "wales"), 1760, 1840, "Industrial Revolution"),
    (("united kingdom", "great britain", "england", "scotland", "ireland", "wales"), 1837, 1901, "Victorian era"),
    (("united kingdom", "england", "scotland", "ireland", "wales"), 1901, 1914, "Edwardian era"),
    (("italy", "florence", "venice", "papal states", "milan", "naples", "genoa", "siena", "tuscany", "urbino", "mantua", "ferrara"), 1494, 1559, "Italian Wars"),
    (("italy", "papal states", "spain", "naples", "venice", "florence", "tuscany"), 1545, 1648, "Counter-Reformation"),
    (("italy", "sardinia", "piedmont"), 1815, 1871, "Italian unification"),
    (("germany", "holy roman empire", "saxony", "bavaria", "nuremberg", "augsburg", "switzerland"), 1517, 1600, "Reformation"),
    (("germany", "holy roman empire", "bohemia", "bavaria", "saxony"), 1618, 1648, "Thirty Years' War"),
    (("germany", "prussia"), 1871, 1918, "German Empire"),
    (("germany",), 1918, 1933, "Weimar Republic"),
    (("austria", "hungary", "bohemia"), 1867, 1918, "Austria-Hungary"),
    (("russia",), 1917, 1923, "Russian Revolution"),
    (("united states",), 1861, 1865, "American Civil War"),
    (("united states",), 1870, 1900, "Gilded Age"),
    (("united states",), 1896, 1917, "Progressive Era"),
    (("united states",), 1920, 1929, "Roaring Twenties"),
    (("united states",), 1929, 1939, "Great Depression in the United States"),
    (("japan",), 1603, 1868, "Edo period"),
    (("japan",), 1868, 1912, "Meiji era"),
    ((), 1914, 1918, "World War I"),    # () = any country
    ((), 1939, 1945, "World War II"),
]


def is_historical_entity(ent, class_labels, creator_qids, art_year=None):
    """Events, periods and historical people (not myths, not art-world people)."""
    if not isinstance(ent, dict) or ent.get("id") in creator_qids or ent.get("id") in EXCLUDE_SUBJECT_QIDS:
        return False
    if not (ent.get("sitelinks", {}).get("enwiki", {}).get("title") or ent.get("descriptions", {}).get("en", {}).get("value")):
        return False
    classes = get_claim_qids(ent, "P31")
    labels = [class_labels.get(c, "").lower() for c in classes]
    if is_provenance_label(entity_label(ent)):
        return False
    if "Q5" in classes:  # a historical person: not an artist/collector, alive before the artwork
        if set(get_claim_qids(ent, "P106")) & ART_WORLD_OCCUPATIONS:
            return False
        born = wd_year(ent, "P569")
        return not (art_year is not None and born is not None and born > art_year)
    if any(NOT_HIST_CLASS_PATTERN.search(l) for l in labels):
        return False
    return any(HIST_CLASS_PATTERN.search(l) for l in labels)


def entity_label(ent):
    return ent.get("labels", {}).get("en", {}).get("value", "") if isinstance(ent, dict) else ""


def collect_historical_context(G, selected_artworks, main_subjects):
    """Returns {artwork_qid: [(context_qid, tier, note), ...]} and a list of background snippets."""
    print("   Collecting HistoricalContext: Tier 1 events, Tier 3 Background sections, Tier 2 eras...")
    ents, class_labels = {}, {}

    def load(qids):
        qids = {q for q in qids if q and q not in ents}
        if not qids:
            return
        ents.update(get_entities_with_claims(qids))
        cls = {c for e in ents.values() if isinstance(e, dict) for c in get_claim_qids(e, "P31")} - set(class_labels)
        for c, e in get_entities_batched(cls, props="labels|descriptions|sitelinks").items():
            class_labels[c] = entity_label(e)

    art_by_qid = {it["qid"]: it for it in selected_artworks}

    # ---- Tier 1: P793 on artwork (already 1-hop edges) + P361 'part of' of MainSubject events
    t1 = {}
    ms_qids = {q for subs in main_subjects.values() for q, _, _ in subs}
    load(ms_qids)
    load({q for it in selected_artworks for q in get_claim_qids(it["entity"], "P793")})
    for a_qid, it in art_by_qid.items():
        cands = [(q, "tier1_P793") for q in get_claim_qids(it["entity"], "P793")]
        for q, _, _ in main_subjects.get(a_qid, []):
            e = ents.get(q)
            if isinstance(e, dict) and is_historical_entity(e, class_labels, set()) and "Q5" not in get_claim_qids(e, "P31"):
                cands += [(p, "tier1_part_of_subject") for p in get_claim_qids(e, "P361")[:2]]
        t1[a_qid] = cands
    load({q for c in t1.values() for q, _ in c})

    # ---- Tier 3: links in the first 2 sentences of Background / History sections
    wiki_title = {a: it["entity"].get("sitelinks", {}).get("enwiki", {}).get("title", "") for a, it in art_by_qid.items()}
    pages = fetch_page_entries([t for t in wiki_title.values() if t], need_openings=True)
    t3, snippets = {}, []
    for a_qid, title in wiki_title.items():
        cands = []
        for lvl, heading, text, links in pages.get(title, {}).get("openings", []):
            h = heading.lower()
            if any(kw in h for kw in HISTORY_SECTION_KEYWORDS) and not any(kw in h for kw in SKIP_SECTION_KEYWORDS):
                cands += [(t, "tier3_background_section") for t in links]
                if text:
                    snippets.append({"artwork_qid": a_qid, "section": heading, "opening_text": text})
        t3[a_qid] = cands
    title_qid = resolve_titles_to_qids(sorted({t for c in t3.values() for t, _ in c}))
    t3 = {a: [(title_qid.get(t, ""), tier) for t, tier in c] for a, c in t3.items()}
    load({q for c in t3.values() for q, _ in c})

    # ---- Tier 2: eras
    era_qid = resolve_titles_to_qids([row[3] for row in ERA_TABLE])
    movement_qids = {q for it in selected_artworks for q in get_claim_qids(it["entity"], "P135")}
    origin_qids = {q for it in selected_artworks for q in get_claim_qids(it["entity"], "P495")}
    artist_qids = {q for it in selected_artworks for q in get_claim_qids(it["entity"], "P170")}
    load(movement_qids | origin_qids | artist_qids | set(era_qid.values()))
    load({q for a in artist_qids for q in get_claim_qids(ents.get(a, {}), "P27")})
    load({q for m in movement_qids for q in get_claim_qids(ents.get(m, {}), "P2348")})
    load({q for it in selected_artworks for q in get_claim_qids(it["entity"], "P2348")})

    def eras_for(it):
        ent = it["entity"]
        year = wd_year(ent, "P571")
        out = [(q, "tier2_artwork_period") for q in get_claim_qids(ent, "P2348")]
        countries = get_claim_qids(ent, "P495") or [
            c for a in get_claim_qids(ent, "P170") for c in get_claim_qids(ents.get(a, {}), "P27")
        ]
        names = [entity_label(ents.get(c)).lower() for c in countries]
        if year is not None:
            matches = [
                (end - start, title) for keys, start, end, title in ERA_TABLE
                if start <= year <= end and (not keys or any(k in n for k in keys for n in names))
            ]
            out += [(era_qid.get(title, ""), "tier2_era_table") for _, title in sorted(matches)]
        for m in get_claim_qids(ent, "P135"):
            out += [(q, "tier2_movement_period") for q in get_claim_qids(ents.get(m, {}), "P2348")]
        return out

    historical = {}
    for a_qid, it in art_by_qid.items():
        a_label = it["label"]
        art_year = wd_year(it["entity"], "P571")
        creators = set(get_claim_qids(it["entity"], "P170")) | {a_qid}
        already = set(G.neighbors(a_qid)) if a_qid in G else set()
        already -= {q for q, _ in t1[a_qid]}  # P793 events are 1-hop already; they may be kept/relabelled
        chosen, seen = [], set(already)

        def try_add(q, tier, check=True):
            e = ents.get(q)
            lab = entity_label(e)
            if not q or q in seen or not lab or label_overlaps_title(lab, a_label):
                return False
            if check and not is_historical_entity(e, class_labels, creators, art_year):
                return False
            chosen.append((q, tier, lab))
            seen.add(q)
            return True

        for q, tier in t1[a_qid] + t3[a_qid]:
            if len(chosen) >= MAX_HISTORICAL_CONTEXT - MAX_ERA_CARDS:
                break
            try_add(q, tier)
        n_era = 0
        for q, tier in eras_for(it):
            if n_era >= MAX_ERA_CARDS or len(chosen) >= MAX_HISTORICAL_CONTEXT:
                break
            # eras come from a curated table / Wikidata period property, so only basic checks apply
            if try_add(q, tier, check=False):
                n_era += 1
        historical[a_qid] = chosen
    return historical, snippets


def compute_baseline_scores(G, summaries, target_artwork_qids, alpha=ALPHA):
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
            if dist == 1:
                # the edge says why the card is linked to THIS artwork (a node can be an Artist elsewhere)
                rel_type = G.edges[art_qid, c].get("relation", rel_type)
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
            if two_hop[c] == 1:
                rel = G.edges[art_qid, c].get("relation", rel)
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
        # Hub dampening: very common contexts (oil paint, canvas) are divided down by their degree
        df_cand["S_hub"] = df_cand["R_base"] / (1 + np.log1p(df_cand["S_deg"])) ** HUB_BETA
        results.append(df_cand)

    return pd.concat(results, ignore_index=True)



# ==============================================================================
# DEPTH LAYERS + ARTEMIS PRIOR (used in Step 5)
#   Layer 1 (orientation): Artist, broad Genre, MainSubject
#   Layer 2 (context):     ArtMovement, HistoricalContext, specific (rare) Genre
#   Layer 3 (deep):        MaterialTechnique, CulturalInfluence (2-hop lineage)
# ==============================================================================
BASE_LAYER = {
    "Artist": 1, "MainSubject": 1, "Genre": 1,
    "ArtMovement": 2, "HistoricalContext": 2, "HistoricalEvent": 2,
    "MaterialTechnique": 3, "CulturalInfluence": 3,
}
GENRE_BROAD_MIN_SHARE = 0.02   # a Genre linked to >= 2% of artworks is "broad" (Layer 1), else Layer 2
ARTEMIS_PRIOR_PATH = "artemis_type_prior.json"
W_ARTEMIS_FLOOR = 0.2          # no context type is ever fully switched off by the prior


def assign_layers(df):
    n_art = df["artwork_qid"].nunique()
    genre_arts = df[df["relation_type"] == "Genre"].groupby("context_qid")["artwork_qid"].nunique()
    broad = set(genre_arts[genre_arts >= max(2, GENRE_BROAD_MIN_SHARE * n_art)].index)
    layer = df["relation_type"].map(BASE_LAYER).fillna(2).astype(int)
    is_specific_genre = (df["relation_type"] == "Genre") & ~df["context_qid"].isin(broad)
    layer[is_specific_genre] = 2
    return layer


def load_artemis_prior():
    if os.path.exists(ARTEMIS_PRIOR_PATH):
        with open(ARTEMIS_PRIOR_PATH, "r", encoding="utf-8") as f:
            return json.load(f)["w_artemis"]
    print(f"   WARNING: {ARTEMIS_PRIOR_PATH} not found, run Step 4b. Using w_ArtEmis = 1 for every type.")
    return {}


def add_prior_scores(df, w_artemis):
    """S_prior = w_ArtEmis(type) * R_base / (1 + ln(1 + S_deg))^HUB_BETA, then min-max per artwork."""
    df = df.copy()
    df["layer"] = assign_layers(df)
    w_type = df["relation_type"].replace({"HistoricalEvent": "HistoricalContext"})
    df["w_artemis"] = w_type.map(w_artemis).fillna(1.0 if not w_artemis else W_ARTEMIS_FLOOR)
    df["S_hub"] = df["R_base"] / (1 + np.log1p(df["S_deg"])) ** HUB_BETA
    df["S_prior"] = df["w_artemis"] * df["S_hub"]
    g = df.groupby("artwork_qid")["S_prior"]
    df["S_prior_norm"] = (df["S_prior"] - g.transform("min")) / (g.transform("max") - g.transform("min") + 1e-9)
    return df


# %% ===== CELL B  STEP 3b =====
# ==============================================================================
# STEP 3b — HISTORICAL CONTEXT (needs Step 3)
# Adds Layer-2 HistoricalContext cards: filtered events, Background-section links, eras.
# Rerun this cell alone (then Steps 4-6) after changing ERA_TABLE or the historical filters.
# First run fetches Background sections for all artwork pages once; reruns use the cache.
# ==============================================================================
selected_artworks, eval_qids = load_stage("step1_artworks")
G, main_subjects = load_stage("step3_main_subject_graph")

historical, snippets = collect_historical_context(G, selected_artworks, main_subjects)

# Old P793 edges on artworks become HistoricalContext only if they passed the filter
for it in selected_artworks:
    a_qid = it["qid"]
    kept = {q for q, _, _ in historical[a_qid]}
    for q in get_claim_qids(it["entity"], "P793"):
        if G.has_edge(a_qid, q) and q not in kept:
            G.remove_edge(a_qid, q)
            if G.degree(q) == 0:
                G.remove_node(q)

for a_qid, rows in historical.items():
    for c_qid, tier, _ in rows:
        if c_qid not in G:
            G.add_node(c_qid, node_type="Context", rel_type="HistoricalContext")
        G.add_edge(a_qid, c_qid, relation="HistoricalContext", source=tier)

# Artist-level P793 events (2-hop) are historical context too
for c_qid, data in G.nodes(data=True):
    if data.get("rel_type") == "HistoricalEvent":
        data["rel_type"] = "HistoricalContext"
for u, v, data in G.edges(data=True):
    if data.get("relation") == "HistoricalEvent":
        data["relation"] = "HistoricalContext"

hc_rows = [
    {"artwork_qid": a, "context_qid": q, "context_label": lab, "tier": tier}
    for a, rows in historical.items() for q, tier, lab in rows
]
hc_df = pd.DataFrame(hc_rows, columns=["artwork_qid", "context_qid", "context_label", "tier"])
hc_df.to_csv(f"historical_context_{N_ARTWORKS}artworks.csv", index=False)
pd.DataFrame(snippets).to_csv(f"background_snippets_{N_ARTWORKS}artworks.csv", index=False)
n_has = hc_df["artwork_qid"].nunique()
print(f"   HistoricalContext for {n_has}/{len(historical)} artworks | cards by tier:")
print(hc_df["tier"].value_counts().to_string() if len(hc_df) else "   (none)")
save_stage("step3b_historical_graph", (G, main_subjects))


# %% ===== CELL C  STEP 4 (v3) =====
# ==============================================================================
# STEP 4 (v3) — CONTEXT METADATA + WIKIPEDIA SUMMARIES (needs Step 3b)
# Labels, noise cleaning (provenance events), and the 2-sentence Wikipedia cards.
# ==============================================================================
G, main_subjects = load_stage("step3b_historical_graph")
G = add_context_metadata(G)
summaries = fetch_wikipedia_summaries(G)
save_stage("step4_graph_summaries", (G, main_subjects, summaries))


# %% ===== CELL D  STEP 4b =====
# ==============================================================================
# STEP 4b — ARTEMIS CONTEXT-TYPE PRIOR w_ArtEmis(type)  (independent of N_ARTWORKS; run once)
# This is how ArtEmis solves cold start: before we know anything about a user (n = 0), we rank
# context types by how much real viewers talk about them. ArtEmis utterances are embedded with
# MiniLM and compared with prototype descriptions of each KG context type (no artwork join).
# "_Visual" absorbs generic remarks about colour/mood so they don't inflate a real type.
# Result is cached in artemis_type_prior.json; set RECOMPUTE_ARTEMIS_PRIOR = True to redo it.
# ==============================================================================
ARTEMIS_CSV = "artemisreviews - Contrastive.csv"
ARTEMIS_SAMPLE = 30000           # utterances to embed (random, seed 2026); ~3-5 min on CPU
PRIOR_TEMPERATURE = 0.05         # softmax temperature over prototype similarities
RECOMPUTE_ARTEMIS_PRIOR = False

TYPE_PROTOTYPES = {
    "Artist": [
        "I can tell which famous painter made this from his personal style.",
        "The artist shows great skill, this is typical of his work.",
        "This painter always paints like this, I recognize the artist.",
    ],
    "ArtMovement": [
        "The impressionist style with loose strokes and light.",
        "It is typical of the baroque period, dramatic and grand.",
        "This cubist and abstract style breaks the shapes apart.",
        "The art movement and school this painting belongs to.",
    ],
    "MaterialTechnique": [
        "The thick oil paint and the texture of the canvas.",
        "Painted in tempera on a wood panel, the medium shows.",
        "Watercolor on paper, the material and technique used.",
        "The fresco technique and the materials of the painting.",
    ],
    "Genre": [
        "It is a portrait of a person.",
        "A landscape painting of fields, trees and sky.",
        "A still life with fruit and flowers on a table.",
        "A scene of everyday life, a genre painting.",
    ],
    "MainSubject": [
        "The story shown here: Jesus, Mary and the saints.",
        "The mythological figures, Venus and the Greek gods.",
        "The person depicted is a king, a queen or a famous figure.",
        "What is happening in the picture and who these people are.",
    ],
    "HistoricalContext": [
        "It reminds me of the war and the suffering of that time.",
        "The historical event shown, a battle or a revolution.",
        "Life in that century, the politics and history of the era.",
        "The history behind the painting and what was happening then.",
    ],
    "CulturalInfluence": [
        "It looks inspired by an earlier master painter.",
        "The influence of other artists on this work.",
        "This reminds me of another famous painter's work.",
    ],
    "_Visual": [  # not a KG type: generic colour / mood remarks
        "The bright colors make me feel happy.",
        "The dark tones are gloomy and sad.",
        "The light and shadows are beautiful.",
        "It looks calm and peaceful.",
        "It is messy and confusing, I don't like it.",
    ],
}

if os.path.exists(ARTEMIS_PRIOR_PATH) and not RECOMPUTE_ARTEMIS_PRIOR:
    with open(ARTEMIS_PRIOR_PATH, "r", encoding="utf-8") as f:
        artemis_prior = json.load(f)
    print(f"Loaded {ARTEMIS_PRIOR_PATH} (computed from {artemis_prior['n_utterances']} utterances).")
else:
    from sentence_transformers import SentenceTransformer

    encoder = SentenceTransformer("all-MiniLM-L6-v2")
    utter = pd.read_csv(ARTEMIS_CSV, usecols=["utterance"])["utterance"].dropna().astype(str)
    utter = utter.sample(min(ARTEMIS_SAMPLE, len(utter)), random_state=2026).tolist()
    print(f"Embedding {len(utter)} ArtEmis utterances...")
    U = encoder.encode(utter, normalize_embeddings=True, batch_size=256, show_progress_bar=True)

    types = list(TYPE_PROTOTYPES)
    P = np.vstack([encoder.encode(TYPE_PROTOTYPES[t], normalize_embeddings=True).mean(axis=0) for t in types])
    P = normalize(P)
    sims = U @ P.T                                   # (utterances x types) cosine similarity
    z = sims / PRIOR_TEMPERATURE
    probs = np.exp(z - z.max(axis=1, keepdims=True))
    probs /= probs.sum(axis=1, keepdims=True)        # soft assignment of each utterance to a type
    salience = dict(zip(types, probs.mean(axis=0).round(5).tolist()))
    argmax_share = dict(zip(types, np.bincount(sims.argmax(axis=1), minlength=len(types)) / len(utter)))

    kg_types = [t for t in types if not t.startswith("_")]
    top = max(salience[t] for t in kg_types)
    w_artemis = {t: round(max(W_ARTEMIS_FLOOR, salience[t] / top), 4) for t in kg_types}
    artemis_prior = {
        "w_artemis": w_artemis,
        "salience": salience,
        "argmax_share": {t: round(float(v), 4) for t, v in argmax_share.items()},
        "n_utterances": len(utter),
        "temperature": PRIOR_TEMPERATURE,
        "floor": W_ARTEMIS_FLOOR,
    }
    with open(ARTEMIS_PRIOR_PATH, "w", encoding="utf-8") as f:
        json.dump(artemis_prior, f, indent=1)
    print(f"Saved {ARTEMIS_PRIOR_PATH}")

print(pd.DataFrame({
    "salience": artemis_prior["salience"],
    "argmax share": artemis_prior["argmax_share"],
    "w_ArtEmis": artemis_prior["w_artemis"],
}).sort_values("salience", ascending=False).to_string())


# %% ===== CELL E  STEP 5 (v3) =====
# ==============================================================================
# STEP 5 (v3) — BASELINE SCORES: S_text, S_PPR, S_AA, R_base (needs Step 4)
# The slow part for 1200 artworks (one PageRank per artwork). Rerun after changing ALPHA.
# ==============================================================================
selected_artworks, eval_qids = load_stage("step1_artworks")
G, main_subjects, summaries = load_stage("step4_graph_summaries")

df_base = compute_baseline_scores(G, summaries, eval_qids, alpha=ALPHA)
save_stage("step5_base_scores", df_base)


# %% ===== CELL F  STEP 5b =====
# ==============================================================================
# STEP 5b — DEPTH LAYERS + ARTEMIS PRIOR + SAVE CSV (needs Step 5 and Step 4b)
# Fast. Rerun after changing HUB_BETA, W_ARTEMIS_FLOOR, BASE_LAYER or the ArtEmis prior.
# New columns: layer (1-3), w_artemis, S_hub, S_prior, S_prior_norm (= S~_prior, 0-1 per artwork)
# ==============================================================================
G, main_subjects, summaries = load_stage("step4_graph_summaries")
if os.path.exists(os.path.join(STAGE_DIR, f"step5_base_scores_{N_ARTWORKS}.pkl")):
    df_base = load_stage("step5_base_scores")
else:  # fast path: reuse the CSV from your earlier v2 run (no HistoricalContext in it)
    df_base = pd.read_csv(f"phase1_phase2_clean_{N_ARTWORKS}artworks.csv")
    df_base = df_base.drop(columns=["S_prior", "S_hub", "S_prior_norm", "layer", "w_artemis"], errors="ignore")
    print("   Using the existing CSV's baseline scores (Step 5 stage not found).")

df_clean = add_prior_scores(df_base, load_artemis_prior())
OUT_CSV = f"phase1_phase2_clean_{N_ARTWORKS}artworks.csv"
df_clean.to_csv(OUT_CSV, index=False)
print(f"   Saved {OUT_CSV}: {len(df_clean)} cards, layers = {df_clean['layer'].value_counts().sort_index().to_dict()}")
main_subject_report(G, main_subjects, summaries, f"main_subjects_{N_ARTWORKS}artworks.csv")

G_out = G.copy()
for _, data in G_out.nodes(data=True):
    for k, v in list(data.items()):
        if v is None:
            data[k] = ""
nx.write_gexf(G_out, f"artwork_knowledge_graph_{N_ARTWORKS}.gexf")


# %% ===== CELL G  STEP 6 (v3) =====
# ==============================================================================
# STEP 6 (v3) — QUALITY REPORT (needs Step 5b; reads the saved CSV)
# ==============================================================================
OUT_CSV = f"phase1_phase2_clean_{N_ARTWORKS}artworks.csv"
df_clean = pd.read_csv(OUT_CSV)

word_counts = df_clean["summary_card"].apply(lambda x: len(str(x).split()))
print(
    f"'{OUT_CSV}': {len(df_clean)} pairs | "
    f"{df_clean['artwork_qid'].nunique()} artworks | {df_clean['context_qid'].nunique()} contexts."
)
print(
    f"Summary quality: 1-word cards = {(word_counts == 1).mean()*100:.1f}% | Mean words/card = {word_counts.mean():.1f}"
)
print("Clean relation breakdown:\n", df_clean["relation_type"].value_counts().to_string())
print("Cards per layer:\n", df_clean.groupby("layer")["relation_type"].value_counts().to_string())
print("Artworks with a HistoricalContext card:",
      df_clean.loc[df_clean["relation_type"] == "HistoricalContext", "artwork_qid"].nunique(),
      "/", df_clean["artwork_qid"].nunique())

# Hub bias check: which context types take the top-3 slots, before and after hub dampening
share = pd.DataFrame({
    "top3 % (R_base)": top_k_type_share(df_clean, "R_base"),
    "top3 % (S_hub)": top_k_type_share(df_clean, "S_hub"),
    "top3 % (S_prior)": top_k_type_share(df_clean, "S_prior"),
}).fillna(0.0)
print("\nTop-3 share by relation type:\n", share.to_string())
for name in ("oil paint", "canvas"):
    for col in ("R_base", "S_hub", "S_prior"):
        top = df_clean.sort_values(col, ascending=False).groupby("artwork_qid").head(3)
        n = top.loc[top["context_label"] == name, "artwork_qid"].nunique()
        print(f"   '{name}' in top 3 by {col}: {n} artworks")

# Guideline k-core önizlemesi
for k_val in (5, 3):
    kc = check_k_core(df_clean, k_val)
    print(
        f"[Toolkit {k_val}-core preview] artworks={kc['artwork_qid'].nunique()}, "
        f"contexts={kc['context_qid'].nunique()}, interactions={len(kc)}"
    )


# %% ===== CELL H  STEP 7 =====
# ==============================================================================
# STEP 7 — INITIAL ASSESSMENT + COLD-START RECOMMENDER (definitions; needs Step 5b's CSV)
#
# Initial assessment (n = 0), 3 questions, ~20 seconds:
#   q1 = self-rated art familiarity            in {1, 2, 3}
#   q2 = movement-identification check correct in {0, 1}
#   q3 = preferred starting depth               in {1, 2, 3}
#   u0 = clip(0.45*q1 + 0.25*(1 + 2*q2) + 0.30*q3, 1, 3)
#
# Cold-start weight (gradual decrease with the number of interactions n):
#   lambda(n) = max(LAMBDA_MIN, LAMBDA_0 * exp(-DECAY_RATE * n))      0.85 -> 0.15
#
# Score at step n for card c of artwork a (movement m), greedy over the list (MMR):
#   u_eff   = clip(u_global + delta_m, 1, 3)
#   S_depth = exp(-(L(c) - u_eff)^2 / (2 * SIGMA_L^2))
#   Score_n = lambda(n) * S~_prior + (1 - lambda(n)) * S_depth - GAMMA_DIV * [type(c) already in the list]
# ==============================================================================
LAMBDA_0, LAMBDA_MIN, DECAY_RATE = 0.85, 0.15, 0.25   # DECAY_RATE is the beta of lambda(n)
SIGMA_L = 0.65
GAMMA_DIV = 0.20
ETA_GLOBAL, ETA_LOCAL = 0.05, 0.35
COLD_START_CSV = f"phase1_phase2_clean_{N_ARTWORKS}artworks.csv"


def initial_assessment(q1, q2, q3):
    assert q1 in (1, 2, 3) and q2 in (0, 1) and q3 in (1, 2, 3), "q1, q3 in {1,2,3}; q2 in {0,1}"
    return float(np.clip(0.45 * q1 + 0.25 * (1 + 2 * q2) + 0.30 * q3, 1.0, 3.0))


def lambda_n(n):
    return max(LAMBDA_MIN, LAMBDA_0 * np.exp(-DECAY_RATE * n))


def new_user(u0):
    return {"u_global": float(u0), "delta": {}, "n": 0, "history": []}


def u_eff(user, movement):
    return float(np.clip(user["u_global"] + user["delta"].get(movement, 0.0), 1.0, 3.0))


def artwork_movement(cards, artwork_qid):
    m = cards[(cards["artwork_qid"] == artwork_qid) & (cards["relation_type"] == "ArtMovement")]
    m = m.sort_values("hop_distance")
    return m["context_label"].iloc[0] if len(m) else "unknown"


def recommend(cards, artwork_qid, user, k=5):
    """Top-k context cards for one artwork at the user's current step n."""
    c = cards[cards["artwork_qid"] == artwork_qid].copy()
    m = artwork_movement(cards, artwork_qid)
    lam, ue = lambda_n(user["n"]), u_eff(user, m)
    c["S_depth"] = np.exp(-((c["layer"] - ue) ** 2) / (2 * SIGMA_L**2))
    c["score_base"] = lam * c["S_prior_norm"] + (1 - lam) * c["S_depth"]
    chosen, used_types = [], set()
    pool = c.copy()
    while len(chosen) < k and len(pool):
        adj = pool["score_base"] - GAMMA_DIV * pool["relation_type"].isin(used_types)
        best = adj.idxmax()
        row = pool.loc[best].copy()
        row["score"] = adj[best]
        chosen.append(row)
        used_types.add(row["relation_type"])
        pool = pool.drop(index=best)
    out = pd.DataFrame(chosen)
    out.attrs.update({"lambda": lam, "u_eff": ue, "movement": m, "n": user["n"]})
    return out


# Feedback -> knowledge update (first version; roadmap step 2 will refine it)
#   need_basics: the card was too hard  -> move down     too_basic: too easy -> move up
#   just_right / deep_dive: move a bit towards the card's layer
#   pass (swipe left): on a Layer-3 card -> down a bit; on a Layer-1 card -> up a bit
def update_user(user, card, feedback, movement):
    L, ue = int(card["layer"]), u_eff(user, movement)
    step = {
        "need_basics": -1.0,
        "too_basic": +1.0,
        "just_right": 0.5 * (L - ue),
        "deep_dive": 0.5 * (L - ue),
        "pass": -0.5 if L == 3 else (+0.5 if L == 1 else 0.0),
    }[feedback]
    user["delta"][movement] = user["delta"].get(movement, 0.0) + ETA_LOCAL * step
    user["u_global"] = float(np.clip(user["u_global"] + ETA_GLOBAL * step, 1.0, 3.0))
    user["n"] += 1
    user["history"].append((card["context_qid"], feedback))
    return user


def ask_initial_assessment(cards, seed=None):
    """Interactive version (uses input()). Returns (u0, answers)."""
    rng = np.random.default_rng(seed)
    q1 = int(input("How familiar are you with art history? 1 = new, 2 = some, 3 = a lot: "))
    mov = cards[(cards["relation_type"] == "ArtMovement") & (cards["hop_distance"] == 1)]
    common = mov["context_label"].value_counts().head(10).index.tolist()
    one_mov = mov.groupby("artwork_qid").filter(lambda g: len(g) == 1 and g["context_label"].iloc[0] in common)
    row = one_mov.sample(1, random_state=int(rng.integers(1_000_000))).iloc[0]
    options = [row["context_label"]] + list(rng.choice([c for c in common if c != row["context_label"]], 3, replace=False))
    rng.shuffle(options)
    print(f"Which movement does '{row['artwork_label']}' belong to?")
    for i, o in enumerate(options, 1):
        print(f"  {i}. {o}")
    pick = int(input("Your answer (1-4): "))
    q2 = int(options[pick - 1] == row["context_label"])
    q3 = int(input("Where do you want to start? 1 = basics, 2 = context, 3 = deep detail: "))
    u0 = initial_assessment(q1, q2, q3)
    print(f"u0 = 0.45*{q1} + 0.25*(1 + 2*{q2}) + 0.30*{q3} = {u0:.2f}")
    return u0, (q1, q2, q3)


cards = pd.read_csv(COLD_START_CSV)
print(f"Loaded {COLD_START_CSV}: {cards['artwork_qid'].nunique()} artworks, {len(cards)} cards.")


# %% ===== CELL I  STEP 8 =====
# ==============================================================================
# STEP 8 — CHECKS: gradual lambda(n), u0 range, and cold-start example users (needs Step 7)
# ==============================================================================
import matplotlib.pyplot as plt

# 1) lambda(n) must decrease gradually and monotonically, then stay at the floor
lam_tbl = pd.DataFrame({"n": range(16)})
lam_tbl["lambda(n)"] = lam_tbl["n"].map(lambda_n).round(3)
lam_tbl["drop vs n-1"] = (-lam_tbl["lambda(n)"].diff()).round(3)
print(lam_tbl.to_string(index=False))
floor_n = int(np.ceil(np.log(LAMBDA_0 / LAMBDA_MIN) / DECAY_RATE))
print(f"Monotone: {bool((lam_tbl['lambda(n)'].diff().dropna() <= 0).all())} | reaches the floor {LAMBDA_MIN} at n = {floor_n}")

fig, ax = plt.subplots(figsize=(5, 3))
for rate in (0.15, DECAY_RATE, 0.40):
    ax.plot(lam_tbl["n"], [max(LAMBDA_MIN, LAMBDA_0 * np.exp(-rate * n)) for n in lam_tbl["n"]],
            marker="o" if rate == DECAY_RATE else None, label=f"decay rate {rate}")
ax.set_xlabel("interactions n"); ax.set_ylabel("lambda(n): weight of the ArtEmis/KG prior")
ax.legend(); plt.tight_layout(); plt.show()

# 2) u0 stays in [1, 3] for every possible answer
u0_all = {(q1, q2, q3): initial_assessment(q1, q2, q3) for q1 in (1, 2, 3) for q2 in (0, 1) for q3 in (1, 2, 3)}
print(f"u0 range over all 18 answer combinations: {min(u0_all.values()):.2f} - {max(u0_all.values()):.2f}")

# 3) Example users: same artwork, different users, at n = 0 and after 10 interactions
example_users = {"Beginner (1,0,1)": (1, 0, 1), "Intermediate (2,1,2)": (2, 1, 2), "Advanced (3,1,3)": (3, 1, 3)}
demo_art = cards["artwork_qid"].value_counts().index[0]
print(f"\nDemo artwork: {cards.loc[cards['artwork_qid'] == demo_art, 'artwork_label'].iloc[0]}")
for name, ans in example_users.items():
    user = new_user(initial_assessment(*ans))
    for n in (0, 10):
        user["n"] = n
        rec = recommend(cards, demo_art, user, k=5)
        print(f"\n{name} | u0={user['u_global']:.2f} | n={n} | lambda={rec.attrs['lambda']:.2f}")
        print(rec[["context_label", "relation_type", "layer", "S_prior_norm", "S_depth", "score"]].round(3).to_string(index=False))

# 4) Over all artworks: mean layer of the top-5 per example user (should rise with u0, more so as n grows)
rows = []
for name, ans in example_users.items():
    for n in (0, 5, 10):
        user = new_user(initial_assessment(*ans)); user["n"] = n
        layers = [recommend(cards, a, user, k=5)["layer"].mean() for a in cards["artwork_qid"].unique()]
        rows.append({"example user": name, "n": n, "lambda": round(lambda_n(n), 2), "mean layer top-5": round(float(np.mean(layers)), 2)})
print("\n", pd.DataFrame(rows).pivot(index="example user", columns="n", values="mean layer top-5").to_string())


# %% ===== CELL J  FIXES AFTER THE 1200 RUN (run J, then cell I again) =====
# ==============================================================================
# CELL J — FIXES AFTER THE 1200 RUN (paste after cell I; run J, then run cell I again)
# Works only on the saved CSV + historical_context_1200artworks.csv: no fetching, no PageRank.
#  1. CulturalInfluence too strong (2-hop, rare nodes, high w_ArtEmis): cap its weight, halve 2-hop cards
#  2. Era cards: drop eras that repeat the artwork's own movement; a node that is a HistoricalContext
#     card anywhere is typed HistoricalContext everywhere (e.g. Counter-Reformation); eras rank below events
#  3. lambda(n): 0.85 -> 0.70 at the start, floor 0.15 -> 0.35 (prior keeps some say later on),
#     decay rate 0.25 -> 0.10 so it still falls gradually and reaches the floor at n = 7
#  5. Generic materials on most paintings (oil paint, canvas) get no depth bonus at any level
#     (column generic_hub), so neither beginners nor experts are pushed towards them
#  6. Diversity penalty 0.20 -> 0.30, so a top-5 mixes more context types
#  4. n = 0 example users all got the same #1: rank-based prior (percentile within the artwork) instead of
#     min-max, so one dominant card (usually the Artist) no longer beats depth for every user
# ==============================================================================
W_OVERRIDE = {"CulturalInfluence": 0.30}   # replaces w_ArtEmis for these types
HOP2_FACTOR = 0.5                         # S_prior multiplier for 2-hop cards (reached via the artist)
ERA_FACTOR = 0.7                          # S_prior multiplier for era cards (Tier 2), events stay 1.0
LAMBDA_0, LAMBDA_MIN, DECAY_RATE = 0.70, 0.35, 0.10   # used by lambda_n() from cell H
GENERIC_MATERIAL_SHARE = 0.20             # MaterialTechnique on >= 20% of artworks = generic hub
GAMMA_DIV = 0.30
PRIOR_COL = "S_prior_rank"                # "S_prior_rank" (new) or "S_prior_norm" (old min-max)


def _tokens(s):
    return set(re.findall(r"[a-z]+", str(s).lower())) - {"of", "the", "in", "and", "art", "painting", "period", "style"}


def apply_fixes(df, hc_path):
    df = df.copy()
    hc = pd.read_csv(hc_path) if os.path.exists(hc_path) else pd.DataFrame(columns=["artwork_qid", "context_qid", "tier"])
    era_pairs = set(zip(hc.loc[hc["tier"].str.startswith("tier2"), "artwork_qid"],
                        hc.loc[hc["tier"].str.startswith("tier2"), "context_qid"]))

    # 2a) one type per node: anything that is a HistoricalContext card somewhere is HistoricalContext
    hc_nodes = set(hc["context_qid"]) | set(df.loc[df["relation_type"] == "HistoricalContext", "context_qid"])
    df.loc[df["context_qid"].isin(hc_nodes), "relation_type"] = "HistoricalContext"
    df["layer"] = assign_layers(df)
    mat = df[df["relation_type"] == "MaterialTechnique"].groupby("context_qid")["artwork_qid"].nunique()
    generic = set(mat[mat >= GENERIC_MATERIAL_SHARE * df["artwork_qid"].nunique()].index)
    df["generic_hub"] = df["context_qid"].isin(generic)

    # 2b) drop era cards that repeat one of the artwork's movements ("Baroque" next to "Italian Baroque painting")
    movs = df[df["relation_type"] == "ArtMovement"].groupby("artwork_qid")["context_label"].apply(
        lambda s: [_tokens(x) for x in s]).to_dict()
    is_era = [(a, c) in era_pairs for a, c in zip(df["artwork_qid"], df["context_qid"])]
    dup = [
        era and any(_tokens(lab) and _tokens(lab) <= m for m in movs.get(a, []))
        for era, a, lab in zip(is_era, df["artwork_qid"], df["context_label"])
    ]
    n_drop = int(np.sum(dup))
    df = df[~np.array(dup)].copy()
    is_era = np.array([(a, c) in era_pairs for a, c in zip(df["artwork_qid"], df["context_qid"])])

    # 1) + 2c) weights and multipliers, then recompute the prior
    w = dict(load_artemis_prior()); w.update(W_OVERRIDE)
    df["w_artemis"] = df["relation_type"].map(w).fillna(W_ARTEMIS_FLOOR)
    df["S_hub"] = df["R_base"] / (1 + np.log1p(df["S_deg"])) ** HUB_BETA
    factor = np.where(df["hop_distance"] >= 2, HOP2_FACTOR, 1.0) * np.where(is_era, ERA_FACTOR, 1.0)
    df["S_prior"] = df["w_artemis"] * df["S_hub"] * factor
    g = df.groupby("artwork_qid")["S_prior"]
    df["S_prior_norm"] = (df["S_prior"] - g.transform("min")) / (g.transform("max") - g.transform("min") + 1e-9)
    df["S_prior_rank"] = g.rank(pct=True, method="average")   # 4) percentile within the artwork
    print(f"   Generic materials (no depth bonus): {sorted(df.loc[df['context_qid'].isin(generic), 'context_label'].unique())}")
    print(f"   Dropped {n_drop} era cards that repeated the artwork's movement; "
          f"{len(hc_nodes)} nodes typed HistoricalContext.")
    return df


def recommend(cards, artwork_qid, user, k=5):
    """Same as cell H, but the prior column is PRIOR_COL."""
    c = cards[cards["artwork_qid"] == artwork_qid].copy()
    m = artwork_movement(cards, artwork_qid)
    lam, ue = lambda_n(user["n"]), u_eff(user, m)
    c["S_depth"] = np.exp(-((c["layer"] - ue) ** 2) / (2 * SIGMA_L**2))
    if "generic_hub" in c:
        c.loc[c["generic_hub"], "S_depth"] = 0.0
    c["score_base"] = lam * c[PRIOR_COL] + (1 - lam) * c["S_depth"]
    chosen, used_types, pool = [], set(), c.copy()
    while len(chosen) < k and len(pool):
        adj = pool["score_base"] - GAMMA_DIV * pool["relation_type"].isin(used_types)
        best = adj.idxmax()
        row = pool.loc[best].copy(); row["score"] = adj[best]
        chosen.append(row); used_types.add(row["relation_type"]); pool = pool.drop(index=best)
    out = pd.DataFrame(chosen)
    out.attrs.update({"lambda": lam, "u_eff": ue, "movement": m, "n": user["n"]})
    return out


OUT_CSV = f"phase1_phase2_clean_{N_ARTWORKS}artworks.csv"
cards = apply_fixes(pd.read_csv(OUT_CSV), f"historical_context_{N_ARTWORKS}artworks.csv")
cards.to_csv(OUT_CSV, index=False)
df_clean = cards
print(f"   Saved {OUT_CSV} with the fixes ({len(cards)} cards).")

# Quick checks
share = pd.DataFrame({
    "top3 % (S_prior)": top_k_type_share(cards, "S_prior"),
}).fillna(0.0)
print("\nTop-3 share by relation type after the fixes:\n", share.to_string())
print("\nHistoricalContext cards per artwork:",
      round(cards[cards["relation_type"] == "HistoricalContext"].groupby("artwork_qid").size().mean(), 2))
tops = {}
for name, ans in {"Beginner": (1, 0, 1), "Intermediate": (2, 1, 2), "Advanced": (3, 1, 3)}.items():
    user = new_user(initial_assessment(*ans))
    tops[name] = [recommend(cards, a, user, k=1)["relation_type"].iloc[0] for a in cards["artwork_qid"].unique()]
print("\n#1 card type at n = 0 per example user (share of artworks, %):")
print(pd.DataFrame({k: pd.Series(v).value_counts(normalize=True).mul(100).round(1) for k, v in tops.items()}).fillna(0).to_string())
same = np.mean([len({tops[p][i] for p in tops}) == 1 for i in range(len(tops["Beginner"]))])
print(f"Artworks where all 3 example users get the same #1 type: {same*100:.0f}%")


# %% ===== CELL K  DIVERSITY FIX (run K, then cell I again) =====
# ==============================================================================
# CELL K — DIVERSITY FIX (paste after J; run K, then run cell I again)
# Problem: at n = 10 the advanced user got 5 CulturalInfluence cards. The MMR penalty was
# applied, but a flat 0.30 is smaller than the depth bonus a Layer-3 card gets (up to ~0.45),
# so the same type kept winning. Now:
#   - penalty grows with each repeat:  score - GAMMA_DIV * (cards of that type already in the list)
#   - hard cap: at most MAX_PER_TYPE cards of one type in a list (relaxed only if nothing else is left)
# ==============================================================================
MAX_PER_TYPE = 2


def recommend(cards, artwork_qid, user, k=5):
    c = cards[cards["artwork_qid"] == artwork_qid].copy()
    m = artwork_movement(cards, artwork_qid)
    lam, ue = lambda_n(user["n"]), u_eff(user, m)
    c["S_depth"] = np.exp(-((c["layer"] - ue) ** 2) / (2 * SIGMA_L**2))
    if "generic_hub" in c:
        c.loc[c["generic_hub"], "S_depth"] = 0.0
    c["score_base"] = lam * c[PRIOR_COL] + (1 - lam) * c["S_depth"]

    chosen, counts, pool = [], {}, c.copy()
    while len(chosen) < k and len(pool):
        n_same = pool["relation_type"].map(lambda t: counts.get(t, 0))
        allowed = pool[n_same < MAX_PER_TYPE]
        if allowed.empty:            # every remaining card is of a capped type
            allowed = pool
        adj = allowed["score_base"] - GAMMA_DIV * n_same[allowed.index]
        best = adj.idxmax()
        row = pool.loc[best].copy(); row["score"] = adj[best]
        chosen.append(row)
        counts[row["relation_type"]] = counts.get(row["relation_type"], 0) + 1
        pool = pool.drop(index=best)
    out = pd.DataFrame(chosen)
    out.attrs.update({"lambda": lam, "u_eff": ue, "movement": m, "n": user["n"]})
    return out


# Check: largest number of same-type cards in any top-5, per example user and n
for name, ans in {"Beginner": (1, 0, 1), "Intermediate": (2, 1, 2), "Advanced": (3, 1, 3)}.items():
    for n in (0, 10):
        user = new_user(initial_assessment(*ans)); user["n"] = n
        lists = [recommend(cards, a, user, k=5) for a in cards["artwork_qid"].unique()]
        worst = max(r["relation_type"].value_counts().max() for r in lists)
        n_types = np.mean([r["relation_type"].nunique() for r in lists])
        print(f"{name:12s} n={n:2d}: max same-type in a top-5 = {worst} | mean types per top-5 = {n_types:.2f}")
