"""Makes the three small input files of the notebook from the survey files.
People become P001, P002, ...; timestamps and comments are left out.
    python prepare_data.py ../survey/six
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

src = Path(sys.argv[1])
cards = pd.read_csv(src / "survey_cards_30_tr_v2.csv")
art = {1: "The Starry Night", 2: "The Birth of Venus", 3: "The Third of May 1808", 4: "The Milkmaid",
       5: "The Dance Lesson", 6: "The Sleeping Gypsy"}
cards["artwork"] = cards["artwork_order"].map(art)
cards.rename(columns={"card_code": "card", "label_en": "context", "relation_type": "type"})[
    ["card", "artwork", "context", "type"]].to_csv("cards_30.csv", index=False)

r = pd.read_csv(src / "responses.csv")
num = lambda c: r[c].astype(str).str.extract(r"^\s*(\d)")[0].astype(float)          # noqa: E731
quiz = r["S2_movement_quiz"].astype(str).str.strip().str.startswith("İzlenimcilik")
u0 = np.clip(0.45 * num("S1_familiarity") + 0.25 * (1 + 2 * quiz) + 0.30 * num("S3_depth"), 1, 3)   # project's start level
out = pd.DataFrame({"person": [f"P{i + 1:03d}" for i in range(len(r))],
                    "level": pd.cut(u0, [0.99, 1.67, 2.33, 3.01], labels=["novice", "intermediate", "advanced"])})
for c in cards["card_code"]:
    out[c] = r[[k for k in r.columns if f"[{c}]" in k][0]].astype(int)
same = out[cards["card_code"]].nunique(axis=1) == 1
out.to_csv("ratings_107.csv", index=False)
out[~same].to_csv("ratings_88.csv", index=False)
print(len(out), (~same).sum(), out["level"].value_counts().to_dict(), out.isna().sum().sum())
