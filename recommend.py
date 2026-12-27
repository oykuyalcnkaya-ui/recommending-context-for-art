"""Print the recommended context cards for one artwork (final model v2, new user).

    python recommend.py "The Starry Night"
    python recommend.py "Las Meninas" --level 2.5     reader level: 1 beginner ... 3 expert
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("final", "ablation", "feedback")]
import ablation_study as ab  # noqa: E402
from final_model_v2 import FINAL_V2, final_prior_v2  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("title")
ap.add_argument("--level", type=float, default=FINAL_V2["u_default"])
a = ap.parse_args()

df = ab.load_cards(os.path.join(ROOT, "demo/backend/data/phase1_phase2_clean_1200artworks.csv"))
arts = df.drop_duplicates("artwork_qid")
hit = arts[arts.artwork_label.str.lower() == a.title.lower()]
if hit.empty:
    hit = arts[arts.artwork_label.str.contains(a.title, case=False, regex=False)]
if hit.empty:
    sys.exit(f"No artwork with '{a.title}' in its title.")
if len(hit) > 1:
    print("Several matches, showing the first:", "; ".join(hit.artwork_label.head(8)))
art = hit.iloc[0]
rows = ab.recommend(ab.Index(df), art.artwork_qid, final_prior_v2(df, FINAL_V2), FINAL_V2,
                    ab.lam_of(FINAL_V2, 0), a.level)
print(f"\n{art.artwork_label} ({art.artwork_qid}), reader level {a.level}")
for i, r in enumerate(list(rows)[:5], 1):
    c = df.iloc[int(r)]
    print(f"{i}. [{c.relation_type}, layer {c.layer}] {c.context_label}")
