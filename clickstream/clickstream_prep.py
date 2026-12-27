# ==============================================================================
# CLICKSTREAM PREP — builds the inputs of clickstream_ablation.py (already done; outputs in prep/)
#
#   python clickstream_prep.py --big phase1_phase2_clean_1200artworks.csv --out prep/
#
# 1. English Wikipedia title of every artwork and context node (Wikidata sitelinks, via
#    Special:GoToLinkedPage, which is not rate-limited like the API)       -> enwiki_titles.json
# 2. Downloads 12 monthly clickstream files from dumps.wikimedia.org (~6 GB) into raw/ and keeps
#    only rows whose source article is one of the artworks                  -> clickstream_filtered/
# 3. Wikitext of every artwork article (to know which cards it links, and where) -> wikitext/
#    Artwork titles that turn out to be redirects are listed               -> art_redirects.json
# ==============================================================================
import argparse, gzip, json, os, re, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote

import pandas as pd
import requests

MONTHS = [f"2025-12"] + [f"2026-{m:02d}" for m in range(1, 12)]
UA = {"User-Agent": "VBA343E-course-research/0.1 (student project)"}
S = requests.Session(); S.headers.update(UA)


def sitelink(q):
    for t in range(5):
        r = S.get(f"https://www.wikidata.org/wiki/Special:GoToLinkedPage/enwiki/{q}", allow_redirects=False, timeout=30)
        loc = r.headers.get("Location", "")
        if r.status_code in (301, 302) and "en.wikipedia" in loc and "/wiki/" in loc:
            return q, unquote(loc.split("/wiki/", 1)[1])
        if r.status_code != 429 and "GoToLinkedPage" not in loc:
            return q, None
        time.sleep(5 * (t + 1))
    return q, None


def raw_text(t):
    r = S.get("https://en.wikipedia.org/w/index.php", params={"title": t, "action": "raw"}, timeout=30)
    return r.text if r.status_code == 200 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--big", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--out", default="prep")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    df = pd.read_csv(a.big)
    qs = sorted(set(df.artwork_qid) | set(df.context_qid))
    with ThreadPoolExecutor(4) as ex:
        titles = dict(ex.map(sitelink, qs))
    json.dump(titles, open(os.path.join(a.out, "enwiki_titles.json"), "w"))
    arts = sorted({titles[q] for q in set(df.artwork_qid) if titles.get(q)})

    wdir = os.path.join(a.out, "wikitext"); os.makedirs(wdir, exist_ok=True)
    redirects = {}
    for t in arts:
        txt = raw_text(t) or ""
        if txt.lower().startswith("#redirect"):
            tgt = re.search(r"\[\[([^\]|#]+)", txt).group(1).strip().replace(" ", "_")
            redirects[t] = tgt
            txt = raw_text(tgt) or ""
        open(os.path.join(wdir, t.replace("/", "%2F") + ".txt"), "w", encoding="utf-8").write(txt)
    json.dump(redirects, open(os.path.join(a.out, "art_redirects.json"), "w"))

    keep = set(arts) | set(redirects.values())
    rdir, fdir = os.path.join(a.out, "raw"), os.path.join(a.out, "clickstream_filtered")
    os.makedirs(rdir, exist_ok=True); os.makedirs(fdir, exist_ok=True)
    for m in MONTHS:
        fn = os.path.join(rdir, f"clickstream-enwiki-{m}.tsv.gz")
        if not os.path.exists(fn):
            with S.get(f"https://dumps.wikimedia.org/other/clickstream/{m}/clickstream-enwiki-{m}.tsv.gz",
                       stream=True, timeout=120) as r, open(fn, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        with gzip.open(fn, "rt", encoding="utf-8") as f, open(os.path.join(fdir, f"{m}.tsv"), "w") as o:
            for line in f:
                if line.split("\t", 1)[0] in keep:
                    o.write(f"{m}\t{line}")


if __name__ == "__main__":
    main()


# ------------------------------------------------------------------ other languages (ALL_ML / COMBINED views)
# python -c "import clickstream_prep as c; c.prep_multilingual('phase1_phase2_clean_1200artworks.csv', 'prep')"
LANGS = ["de", "fr", "es", "it", "ru", "ja", "pt", "nl", "pl", "zh", "tr", "sv", "uk", "cs", "ca", "hu"]


def prep_multilingual(big, out, langs=LANGS):
    df = pd.read_csv(big)
    qs = sorted(set(df.artwork_qid) | set(df.context_qid))

    def ent(q):  # all sitelinks of one item in one request
        r = S.get(f"https://www.wikidata.org/wiki/Special:EntityData/{q}.json", params={"flavor": "simple"}, timeout=60)
        sl = list(r.json()["entities"].values())[0].get("sitelinks", {})
        return q, {l: sl[l + "wiki"]["title"].replace(" ", "_") for l in langs if l + "wiki" in sl}

    with ThreadPoolExecutor(6) as ex:
        got = dict(ex.map(ent, qs))
    tml = {f"{l}|{q}": got[q].get(l) for q in qs for l in langs}
    json.dump(tml, open(os.path.join(out, "titles_ml.json"), "w"))
    rdir, fdir = os.path.join(out, "raw"), os.path.join(out, "clickstream_filtered_ml")
    os.makedirs(fdir, exist_ok=True)
    for l in langs:
        keep = {tml[f"{l}|{q}"] for q in set(df.artwork_qid) if tml.get(f"{l}|{q}")}
        for m in MONTHS:
            fn = os.path.join(rdir, f"clickstream-{l}wiki-{m}.tsv.gz")
            if not os.path.exists(fn):
                with S.get(f"https://dumps.wikimedia.org/other/clickstream/{m}/clickstream-{l}wiki-{m}.tsv.gz",
                           stream=True, timeout=120) as r, open(fn, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            with gzip.open(fn, "rt", encoding="utf-8") as f, open(os.path.join(fdir, f"{l}-{m}.tsv"), "w") as o:
                for line in f:
                    if line.split("\t", 1)[0] in keep:
                        o.write(f"{m}\t{line}")
