"""Rebuild the card CSV with the directed influence graph (influence_graph.py). About 15 seconds, no internet.

    python rebuild_cards.py --old phase1_phase2_clean_1200artworks.csv --out phase1_phase2_clean_1200artworks.csv

Reads the Wikidata entities and card texts saved next to this file (data/). Works on the CSV from before
the fix and also on its own output (same result)."""
import argparse
import gzip
import json
import os

import pandas as pd

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.getcwd()
import influence_graph as ig


def load(name):
    with gzip.open(os.path.join(HERE, "data", name), "rt", encoding="utf-8") as f:
        return json.load(f)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--out", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--extra", default=None, help="folder for the edge list and the list of removed cards")
    a = ap.parse_args(argv)
    old = pd.read_csv(a.old)
    texts = load("card_texts.json.gz")
    texts.update(old.drop_duplicates("context_qid").set_index("context_qid")["summary_card"].to_dict())
    cards, edges, removed = ig.rebuild(old, load("entities.json.gz"), load("artwork_texts.json.gz"), texts)
    cards.to_csv(a.out, index=False)
    if a.extra:
        os.makedirs(a.extra, exist_ok=True)
        edges.to_csv(os.path.join(a.extra, "directed_edges.csv"), index=False)
        removed.to_csv(os.path.join(a.extra, "removed_cards.csv"), index=False)
    print(f"   Saved {a.out}: {len(cards)} cards, "
          f"{(cards['relation_type'] == 'CulturalInfluence').sum()} influence cards on "
          f"{cards.loc[cards['relation_type'] == 'CulturalInfluence', 'artwork_qid'].nunique()} artworks.")
    return cards


if __name__ == "__main__":
    main()
