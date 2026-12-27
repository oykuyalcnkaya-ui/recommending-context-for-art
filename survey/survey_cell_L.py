# ==============================================================================
# CELL L — SELECT THE 45 SURVEY CARDS (paste after cell K; run after J and K)
# Reads phase1_phase2_clean_{N}artworks.csv (the version cell J saved) and writes:
#   survey_cards_45_v2.csv   one row per card, with type/layer/prior kept for analysis
#   survey_form_data.json    the same cards in the shape the Google Apps Script needs
# Per artwork, 5 cards: best L1, best L2, best L3, a mid-ranked card of another type,
# and a low-ranked card (bottom 40% of S_prior_rank), so ratings can spread out.
# Card order inside each artwork is shuffled; types are never shown in the form.
# ==============================================================================
import json, re, random
import numpy as np
import pandas as pd
import requests

SURVEY_SEED = 42
N_PER_ART = 5
LOW_QUANTILE = 0.40          # "low-ranked" = S_prior_rank <= this
MAX_PER_TYPE = 2
MAX_WORDS = 60               # summary length cap (about 2 sentences)
IMG_WIDTH = 960              # Wikimedia standard thumbnail width

# 5 of the old 9 artworks are in the new 1,200 pool. The other 4 (Girl with a Pearl Earring,
# The Death of Socrates, La Vie, The Wedding at Cana) are not, and La Vie has no free image.
# They are replaced by pool artworks of a similar tier.
SURVEY_ARTWORKS = [
    ("Q45585",   "mainstream"),    # The Starry Night
    ("Q151047",  "mainstream"),    # The Birth of Venus
    ("Q1091086", "mainstream"),    # The Third of May 1808   (replaces Girl with a Pearl Earring)
    ("Q167605",  "intermediate"),  # The Milkmaid
    ("Q18758802", "intermediate"), # The Dance Class
    ("Q1212937", "intermediate"),  # The Ambassadors          (replaces The Death of Socrates)
    ("Q1913390", "niche"),         # Max Schmitt in a Single Scull
    ("Q1787460", "niche"),         # Watson and the Shark     (replaces The Wedding at Cana)
    ("Q1219263", "niche"),         # The Sleeping Gypsy       (replaces La Vie)
]
# Used if an artwork above is missing from your CSV or has < 5 cards over < 3 layers
BACKUP_ARTWORKS = ["Q1044742", "Q1368055", "Q1213936", "Q1065493", "Q1239950", "Q1452762"]

csv_path = f"phase1_phase2_clean_{globals().get('N_ARTWORKS', 1200)}artworks.csv"
all_cards = pd.read_csv(csv_path)
prior_col = "S_prior_rank" if "S_prior_rank" in all_cards else "S_prior_norm"
print(f"Loaded {csv_path}: {len(all_cards)} cards, prior column = {prior_col}")


def clean_summary(text, label):
    """Drop the 'Label: ' prefix, pronunciation brackets, then keep about 2 sentences."""
    s = str(text)
    if s.lower().startswith(str(label).lower() + ":"):
        s = s[len(str(label)) + 1:]
    s = s.replace("\n", " ")
    s = re.sub(r"\s*\[[^\]]*\]", "", s)
    for _ in range(4):  # innermost parentheses: IPA, 'Dutch:', ';' lists, dates, abbreviations, short asides
        s = re.sub(r"\s*\((?:[^()]*(?:pronunciation|:|;|–|bapt\.|born|abbr\.|c\.\s)[^()]*|\s*(?:[^()\s]+\s*){0,3})\)", "", s)
    s = re.sub(r"\s*\([^)]*$", "", s)                  # unclosed '(' from a cut-off summary
    s = re.sub(r"\s+", " ", s).strip()
    if s and s[0].islower():                         # Wikidata descriptions: 'painting surface made of ...'
        s = s[0].upper() + s[1:]
    if s and s[-1] not in ".!?…":
        s += "."
    sents = re.split(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ\"'])", s)
    out = " ".join(sents[:2])
    words = out.split()
    if len(words) > MAX_WORDS:
        out = " ".join(words[:MAX_WORDS]).rstrip(",;:") + " …"
    return out


def usable(qid):
    c = all_cards[all_cards["artwork_qid"] == qid]
    return len(c) >= N_PER_ART and c["layer"].nunique() >= 3


def pick_cards(qid, rng):
    c = all_cards[all_cards["artwork_qid"] == qid].copy()
    c = c.drop_duplicates("context_qid")
    c["summary_clean"] = [clean_summary(t, l) for t, l in zip(c["summary_card"], c["context_label"])]
    c = c[c["summary_clean"].str.split().str.len() >= 8]          # skip empty / stub summaries
    c = c.sort_values(prior_col, ascending=False)
    chosen, types = [], {}

    def take(pool, slot):
        for idx, r in pool.iterrows():
            if idx in [i for i, _ in chosen] or types.get(r["relation_type"], 0) >= MAX_PER_TYPE:
                continue
            chosen.append((idx, slot)); types[r["relation_type"]] = types.get(r["relation_type"], 0) + 1
            return True
        return False

    for L in (1, 2, 3):                                            # best card of each layer
        take(c[c["layer"] == L], f"top_L{L}")
    low = c[c[prior_col] <= c[prior_col].quantile(LOW_QUANTILE)]
    unused_low = low[~low["relation_type"].isin(types)]
    take(unused_low.sample(frac=1, random_state=rng.randint(0, 10**6)), "low") or \
        take(low.sample(frac=1, random_state=rng.randint(0, 10**6)), "low")
    mid = c[(c[prior_col] > c[prior_col].quantile(LOW_QUANTILE))]
    while len(chosen) < N_PER_ART:                                 # fill: unused type first, then any
        rest = mid[~mid.index.isin([i for i, _ in chosen])]
        if not (take(rest[~rest["relation_type"].isin(types)], "mid") or take(rest, "mid")
                or take(c, "fill")):
            break
    out = c.loc[[i for i, _ in chosen]].copy()
    out["selection"] = [s for _, s in chosen]
    out["rank_in_artwork"] = c[prior_col].rank(ascending=False, method="min").loc[out.index].astype(int).values
    out["n_candidates"] = len(c)
    return out.sample(frac=1, random_state=rng.randint(0, 10**6))  # shuffled display order


def wikidata_info(qids):
    """Title, year (P571) and image (P18) for the survey artworks, straight from Wikidata."""
    r = requests.get("https://www.wikidata.org/w/api.php", timeout=30,
                     headers={"User-Agent": "art-context-survey/0.1 (course project)"},
                     params={"action": "wbgetentities", "ids": "|".join(qids), "format": "json",
                             "props": "labels|claims", "languages": "en"}).json()["entities"]
    info = {}
    for q, e in r.items():
        cl = e.get("claims", {})
        img = cl.get("P18", [{}])[0].get("mainsnak", {}).get("datavalue", {}).get("value")
        t = cl.get("P571", [{}])[0].get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("time", "")
        info[q] = {
            "title": e.get("labels", {}).get("en", {}).get("value", q),
            "year": re.sub(r"^\+?0*(\d+)-.*", r"\1", t) if t else "",
            "image_url": (f"https://commons.wikimedia.org/wiki/Special:FilePath/"
                          f"{requests.utils.quote(img.replace(' ', '_'))}?width={IMG_WIDTH}") if img else "",
        }
    return info


rng = random.Random(SURVEY_SEED)
wanted = [q for q, _ in SURVEY_ARTWORKS]
tiers = dict(SURVEY_ARTWORKS)
info = wikidata_info(wanted + BACKUP_ARTWORKS)
backups = [q for q in BACKUP_ARTWORKS if usable(q) and info.get(q, {}).get("image_url")]
final = []
for q in wanted:
    if usable(q) and info.get(q, {}).get("image_url"):
        final.append(q)
    else:
        b = backups.pop(0)
        print(f"   {info.get(q, {}).get('title', q)} ({q}) has too few cards or no image -> using {info[b]['title']} ({b})")
        tiers[b] = tiers[q]; final.append(b)

rows = []
for q in final:
    sel = pick_cards(q, rng)
    sel["artwork_title"] = info[q]["title"]
    sel["artwork_year"] = info[q]["year"]
    sel["artwork_tier"] = tiers[q]
    sel["image_url"] = info[q]["image_url"]
    sel["artist"] = ", ".join(all_cards.loc[(all_cards["artwork_qid"] == q) &
                                            (all_cards["relation_type"] == "Artist"), "context_label"].unique())
    rows.append(sel)
survey = pd.concat(rows, ignore_index=True)

# Neutral codes C01..C45 in random order, so the code says nothing about type or position
codes = [f"C{i:02d}" for i in range(1, len(survey) + 1)]
rng.shuffle(codes)
survey.insert(0, "card_code", codes)
survey["display_pos"] = survey.groupby("artwork_qid").cumcount() + 1
keep = ["card_code", "artwork_qid", "artwork_title", "artist", "artwork_year", "artwork_tier", "image_url",
        "display_pos", "context_qid", "context_label", "summary_clean", "relation_type", "hop_distance",
        "layer", prior_col, "rank_in_artwork", "n_candidates", "selection"] + \
       [c for c in ["S_prior", "S_prior_norm", "generic_hub"] if c in survey and c != prior_col]
survey = survey[keep]


# ---------------- Turkish text ----------------
# Card summary: lead of the Turkish Wikipedia article when there is one (2 sentences),
# otherwise a machine translation of the English summary (pip install deep-translator).
# summary_tr_source says which: trwiki / machine / english (not translated, fix by hand).
WD_HEADERS = {"User-Agent": "art-context-survey/0.1 (course project)"}


def wikidata_tr(qids):
    out = {}
    qids = list(dict.fromkeys(qids))
    for i in range(0, len(qids), 50):
        r = requests.get("https://www.wikidata.org/w/api.php", headers=WD_HEADERS, timeout=30, params={
            "action": "wbgetentities", "ids": "|".join(qids[i:i + 50]), "format": "json",
            "props": "labels|sitelinks", "languages": "tr", "sitefilter": "trwiki"}).json()["entities"]
        for q, e in r.items():
            out[q] = {"label": e.get("labels", {}).get("tr", {}).get("value"),
                      "trwiki": e.get("sitelinks", {}).get("trwiki", {}).get("title")}
    return out


def trwiki_leads(titles):
    out = {}
    titles = [t for t in dict.fromkeys(titles) if t]
    for i in range(0, len(titles), 20):
        r = requests.get("https://tr.wikipedia.org/w/api.php", headers=WD_HEADERS, timeout=30, params={
            "action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1, "exlimit": 20,
            "redirects": 1, "format": "json", "titles": "|".join(titles[i:i + 20])}).json()["query"]
        back = {x["to"]: x["from"] for x in r.get("redirects", []) + r.get("normalized", [])}
        for p in r.get("pages", {}).values():
            out[back.get(p.get("title"), p.get("title"))] = p.get("extract", "")
    return out


try:
    from deep_translator import GoogleTranslator
    _tr = GoogleTranslator(source="en", target="tr")
    def machine_tr(text):
        try:
            return _tr.translate(text)
        except Exception as e:
            print(f"   translation failed ({e}) for: {text[:50]}")
            return None
except ImportError:
    print("   deep-translator not installed: cards without Turkish Wikipedia stay in English. "
          "Run  pip install deep-translator  and rerun this cell.")
    machine_tr = lambda text: None

artist_qid = (all_cards[all_cards["relation_type"] == "Artist"]
              .drop_duplicates("artwork_qid").set_index("artwork_qid")["context_qid"].to_dict())
tr = wikidata_tr(list(survey["context_qid"]) + list(survey["artwork_qid"].unique())
                 + [artist_qid[q] for q in survey["artwork_qid"].unique() if q in artist_qid])
leads = trwiki_leads([v["trwiki"] for v in tr.values()])

label_tr, summary_tr, source = [], [], []
for r in survey.itertuples():
    t = tr.get(r.context_qid, {})
    lab = t.get("label") or machine_tr(r.context_label) or r.context_label
    lead = clean_summary(leads.get(t.get("trwiki"), ""), "") if t.get("trwiki") else ""
    if len(lead.split()) >= 8:
        summ, src = lead, "trwiki"
    else:
        mt = machine_tr(r.summary_clean)
        summ, src = (mt, "machine") if mt else (r.summary_clean, "english")
    label_tr.append(lab); summary_tr.append(summ); source.append(src)
survey["label_tr"], survey["summary_tr"], survey["summary_tr_source"] = label_tr, summary_tr, source
survey["artwork_title_tr"] = [tr.get(q, {}).get("label") or t for q, t in zip(survey["artwork_qid"], survey["artwork_title"])]
survey["artist_tr"] = [tr.get(artist_qid.get(q), {}).get("label") or a for q, a in zip(survey["artwork_qid"], survey["artist"])]

survey.to_csv("survey_cards_45_v2.csv", index=False)

form_data = {"artworks": [
    {"qid": q, "title": g["artwork_title_tr"].iloc[0], "artist": g["artist_tr"].iloc[0],
     "year": str(g["artwork_year"].iloc[0]), "image_url": g["image_url"].iloc[0],
     "cards": [{"code": r.card_code, "label": r.label_tr, "summary": r.summary_tr}
               for r in g.sort_values("display_pos").itertuples()]}
    for q, g in survey.groupby("artwork_qid", sort=False)]}
with open("survey_form_data.json", "w", encoding="utf-8") as f:
    json.dump(form_data, f, ensure_ascii=False, indent=1)

print(f"\nSaved survey_cards_45_v2.csv ({len(survey)} cards) and survey_form_data.json")
print("Types:", survey["relation_type"].value_counts().to_dict())
print("Layers:", survey["layer"].value_counts().sort_index().to_dict())
print("Selection slots:", survey["selection"].value_counts().to_dict())
print(survey[["artwork_title", "display_pos", "context_label", "relation_type", "layer",
              prior_col, "selection"]].round(2).to_string(index=False))
print("\nTurkish summary source:", survey["summary_tr_source"].value_counts().to_dict())
print("Check these by eye (machine translated or still English):")
print(survey.loc[survey["summary_tr_source"] != "trwiki", ["card_code", "label_tr", "summary_tr_source", "summary_tr"]]
      .to_string(index=False, max_colwidth=90))
print("\nNext: open survey_form_data.json, copy ALL of it, and paste it into the Apps Script (FORM_DATA).")
