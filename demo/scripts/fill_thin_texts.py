"""Fill demo/backend/data/card_text_override.json with fuller English Wikipedia texts for context cards whose
stored summary is only a few words (display only; the model never reads it).

    python demo/scripts/fill_thin_texts.py            # from the project folder; safe to re-run, keeps what it has

Which article: the Wikidata item's English Wikipedia page; if it has none, a Wikipedia page whose title is the
card label itself (or label + " painting" / " (art)" / " (painting)"), only on an exact title match.
Wikipedia rate-limits shared cloud addresses; from a home connection it takes a few minutes.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACK = HERE.parent / "backend"
sys.path.insert(0, str(BACK))
import meta  # noqa: E402  (User-Agent and certificate handling)
import pandas as pd  # noqa: E402

OUT = BACK / "data" / "card_text_override.json"
SKIP = {"Q1137547"}   # Venus Anadyomene: its Wikidata page is Ingres's painting, not the subject


def get(url):
    for k in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": meta.UA})
            with urllib.request.urlopen(req, timeout=30, context=meta.SSL_CTX) as r:
                return json.load(r)
        except Exception as e:                      # noqa: BLE001
            if "404" in str(e):
                return None
            time.sleep(5 * (k + 1))
    return None


def summary(title):
    d = get("https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title.replace(" ", "_"), safe=""))
    if not d or d.get("type") == "disambiguation":
        return None, None
    return d.get("extract", "").strip(), d.get("content_urls", {}).get("desktop", {}).get("page")


def main():
    df = pd.read_csv(BACK / "data" / "phase1_phase2_clean_1200artworks.csv")
    body = [s[len(f"{l}: "):] if str(s).startswith(f"{l}: ") else str(s)
            for s, l in zip(df["summary_card"].fillna(""), df["context_label"])]
    df["body"] = body
    u = df.drop_duplicates("context_qid")
    thin = u[u["body"].str.split().str.len() < 25]
    enwiki = json.loads((BACK / "data" / "enwiki.json").read_text(encoding="utf-8"))
    have = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    todo = [r for r in thin.itertuples() if r.context_qid not in have and r.context_qid not in SKIP]
    print(f"{len(thin)} thin cards, {len(have)} already filled, {len(todo)} to try", flush=True)
    for i, r in enumerate(todo):
        label = r.context_label
        titles = [enwiki[r.context_qid]] if enwiki.get(r.context_qid) else []
        titles += [label[:1].upper() + label[1:], f"{label} painting", f"{label} (art)", f"{label} (painting)"]
        for t in titles:
            text, url = summary(t)
            if text and len(text.split()) >= 25 and len(text.split()) > len(r.body.split()):
                have[r.context_qid] = dict(label=label, text=text, source=url)
                break
            time.sleep(0.5)
        if i % 10 == 9:
            OUT.write_text(json.dumps(have, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"  {i + 1}/{len(todo)} tried, {len(have)} filled", flush=True)
    OUT.write_text(json.dumps(have, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"done: {len(have)} cards have a fuller text in {OUT}")


if __name__ == "__main__":
    main()
