"""Replays the real study swipes with today's level rule ("layer") and the proposed one ("type").

    python replay_real_swipes.py --events events.csv --participants participants.csv --cards study_cards.csv

The study ran on an earlier card file, and row numbers refer to it. Get it with:
    git show 2245265:demo/backend/data/phase1_phase2_clean_1200artworks.csv > study_cards.csv

Everyone with >= 5 swipes. The replay starts everybody at the same level, so the onboarding answers cannot leak into
the result, then checks how well the level reached matches the onboarding knowledge answers (familiarity 1-3 + movement
quiz 0/1). Also counts how often a liked card (Good fit / More detail) LOWERED the level of a knowledgeable person
(quiz correct and familiarity >= 2), starting from their own level.
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--project", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ap.add_argument("--cards", help="card file the study used (default: the current one)")
ap.add_argument("--events", required=True)
ap.add_argument("--participants", required=True)
ap.add_argument("--out", default="results")
a = ap.parse_args()
for d in ("final", "feedback", "ablation"):
    sys.path.insert(0, os.path.join(a.project, d))
import ablation_study as ab  # noqa: E402
import feedback_motifs as fm  # noqa: E402
from final_model_v2 import FINAL_V2 as F  # noqa: E402
import level_rules  # noqa: E402

level_rules.install(fm)
df = ab.load_cards(a.cards or os.path.join(a.project, "demo/backend/data/phase1_phase2_clean_1200artworks.csv"))
model = fm.MotifModel(df, cfg={k: F[k] for k in ("hub_beta", "prior_col", "a_text", "hop_era")})
cfg = {k: F[k] for k in ("eta_global", "eta_local")}
P = pd.read_csv(a.participants).set_index("pid")
E = pd.read_csv(a.events).query("kind == 'feedback'").sort_values(["ts", "id"])
E = E[E.groupby("pid")["pid"].transform("size") >= 5]
E["row_id"] = E["row_id"].astype(int)
assert (df["context_qid"].to_numpy()[E["row_id"]] == E["context_qid"]).all(), "events and card file do not match"
people = dict(list(E.groupby("pid")))
know = np.array([P.at[q, "q1"] + P.at[q, "q2"] for q in people])


def play(g, rule, u0):
    s = model.session(u0=u0, cfg=dict(cfg, level_rule=rule))
    moves = []
    for r in g.itertuples():
        before = s.u_eff(r.artwork)
        s.feedback(r.row_id, r.event)
        moves.append(s.u_eff(r.artwork) - before)
    return np.mean([s.u_eff(q) for q in g["artwork"].unique()]), moves


def rho(x, y):
    return pd.Series(x).rank().corr(pd.Series(y).rank())


rows = []
for u0 in (1.0, 1.5, 2.0):
    lv = {r: np.array([play(g, r, u0)[0] for g in people.values()]) for r in ("layer", "type")}
    rng, diff = np.random.default_rng(0), []
    for _ in range(2000):
        i = rng.integers(0, len(know), len(know))
        diff.append(rho(lv["type"][i], know[i]) - rho(lv["layer"][i], know[i]))
    lo, hi = np.nanpercentile(diff, [2.5, 97.5])
    rows.append(dict(start=u0, people=len(know), today=rho(lv["layer"], know), proposed=rho(lv["type"], know),
                     diff_ci_low=lo, diff_ci_high=hi))
os.makedirs(a.out, exist_ok=True)
t = pd.DataFrame(rows).round(3)
t.to_csv(os.path.join(a.out, "level_vs_knowledge.csv"), index=False)
print(t.to_string(index=False))

m = []
for q, g in people.items():
    if P.at[q, "q2"] == 1 and P.at[q, "q1"] >= 2:
        for rule in ("layer", "type"):
            m.append(g[["event"]].assign(rule=rule, move=play(g, rule, P.at[q, "u0"])[1], card=np.where(
                model.generic[g["row_id"]], "Oil paint, canvas etc.", g["card_type"])))
m = pd.concat(m)
m = m[m["event"].isin(["just_right", "deep_dive"])].assign(lowered=lambda x: x["move"] < -1e-9)
w = m.groupby(["card", "rule"])["lowered"].agg(["sum", "size"]).unstack()
w.to_csv(os.path.join(a.out, "liked_cards_that_lowered_level.csv"))
print(w, m.groupby("rule")["lowered"].agg(["sum", "size"]), sep="\n")
