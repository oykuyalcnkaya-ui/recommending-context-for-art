"""Build the final card file (14,015 cards) from the one before the fix. No internet, about 15 seconds.

    python build_final.py            writes ../phase1_phase2_final_14015cards.csv

Puts back the main subjects in build_inputs/restored_subjects.csv, removes the Wikipedia gap-fill subjects
they replace (except the 21 pairs in keep.py), then rescores every card with influence_graph.rebuild()."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(HERE), str(ROOT / "influence_cards")]
import pandas as pd
import influence_graph as ig
import rebuild_cards as rb
from keep import KEEP

IN = HERE / "build_inputs"
out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "phase1_phase2_final_14015cards.csv"
text = json.loads((IN / "cards_text.json").read_text(encoding="utf-8"))
old = pd.read_csv(HERE.parent / "before" / "cards_before_subject_fix.csv")
add = pd.read_csv(IN / "restored_subjects.csv")
source = pd.read_csv(IN / "cur_src.csv")

gap = source[~source.wikidata & source.art.isin(set(add.art))]
drop = set(zip(gap.art, gap.q)) - KEEP
is_subject = old.relation_type == "MainSubject"
dropped = pd.Series([k in drop for k in zip(old.artwork_qid, old.context_qid)], index=old.index)
base = old[~(is_subject & dropped)]
title = old.drop_duplicates("artwork_qid").set_index("artwork_qid").artwork_label
template = old[is_subject].iloc[0].to_dict()
new = pd.DataFrame([dict(template, artwork_qid=a, artwork_label=title[a], context_qid=q, context_label=l, via_qid=a,
                         via_label=title[a], summary_card=text[q], hop_distance=1)
                    for a, q, l in zip(add.art, add.q, add.label)])
cards = pd.concat([new, base], ignore_index=True)      # a subject wins over an influence row for the same pair
texts = rb.load("card_texts.json.gz")
texts.update(cards.drop_duplicates("context_qid").set_index("context_qid").summary_card.to_dict())
cards, _, _ = ig.rebuild(cards, rb.load("entities.json.gz"), rb.load("artwork_texts.json.gz"), texts)
order = {a: i for i, a in enumerate(title.index)}
cards = cards.sort_values("artwork_qid", key=lambda c: c.map(order), kind="stable").reset_index(drop=True)
cards.to_csv(out, index=False)
print(f"{len(old)} -> {len(cards)} cards, saved to {out}")
