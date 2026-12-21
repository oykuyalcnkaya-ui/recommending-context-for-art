"""Turn frontend/src/data/mock.json (the 9 survey artworks, built in Turkish) into English (2026-12-21).
Titles/labels use the *_en fields, card text = English Wikipedia summary from the 1,200 CSV, relation lines =
the backend's English templates, quiz choices in English. Run: python english_mock.py path/to/mock.json [csv]"""
import json
import sys

import pandas as pd

TEMPL = {
    "Artist": "The artist who made this work: {x}.",
    "Genre": "The genre of this work: {x}.",
    "ArtMovement": "This work belongs to the {x} movement.",
    "MainSubject": "Part of what this work shows or is about: {x}.",
    "MaterialTechnique": "A material or technique used in this work: {x}.",
    "HistoricalContext": "Historical context of this work: {x}.",
    "CulturalInfluence": "The painter of this work, {artist}, was influenced by {x}.",
}
TEMPL_2HOP = {"CulturalInfluence": "An influence two steps away from this work in the knowledge graph: {x}.",
              "Genre": "A style linked to this work two steps away in the knowledge graph: {x}."}
OVERRIDE = {("Q45585", "Q80113"): "A later movement that Van Gogh is seen as a forerunner of: Expressionism."}

path = sys.argv[1]
csv = sys.argv[2] if len(sys.argv) > 2 else None
d = json.load(open(path, encoding="utf-8"))
summ = {}
if csv:
    df = pd.read_csv(csv, usecols=["artwork_qid", "context_qid", "context_label", "summary_card"])
    for r in df.itertuples():
        s = str(r.summary_card or "")
        pre = f"{r.context_label}: "
        summ[(r.artwork_qid, r.context_qid)] = s[len(pre):] if s.startswith(pre) else s
labels = {}
for a in d["artworks"]:
    a["title"] = a.get("title_en") or a["title"]
    for c in a["cards"]:
        c["label"] = c.get("label_en") or c["label"]
        labels[c["context_qid"]] = c["label"]
        t = (TEMPL_2HOP.get(c["type"]) if c.get("hop", 1) >= 2 else None) or TEMPL.get(c["type"], "{x}")
        c["relation"] = OVERRIDE.get((a["qid"], c["context_qid"])) or t.format(x=c["label"], artist=a.get("artist", "the painter"))
        c["summary"] = summ.get((a["qid"], c["context_qid"]), c["summary"])
        c["lang"] = "en"
def fix_nodes(obj):
    if isinstance(obj, dict):
        if obj.get("label_en"):
            obj["label"] = obj["label_en"]
        elif obj.get("id") in labels and "label" in obj:
            obj["label"] = labels[obj["id"]]
        if obj.get("title_en"):
            obj["title"] = obj["title_en"]
        for v in obj.values():
            fix_nodes(v)
    elif isinstance(obj, list):
        for v in obj:
            fix_nodes(v)
fix_nodes({k: v for k, v in d.items() if k != "quiz"})
d["quiz"].update(choices=["Baroque", "Impressionism", "Cubism", "Renaissance"], correct="Impressionism")
json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ok", sum(len(a["cards"]) for a in d["artworks"]), "cards")
