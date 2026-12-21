# ==============================================================================
# CELL Q-v2 — FINAL MODEL v2: FINAL MODEL + CONTEXT-TYPE PRIOR LEARNED FROM READER CLICKS
#
# Standalone. It does NOT change final_model.py or any other file; v1 stays importable as before.
# Chosen by the user on 2026-12-21 after baselines_eval.py showed that ranking cards by how often
# readers click their context type beats the v1 model at n = 0 (0.942 vs 0.914 NDCG@5, held-out).
#
# The only change: the type prior that v1 dropped (ArtEmis, power 0) is replaced by one learned from
# Wikipedia clickstream on the TUNING half of the clickstream artworks only (seed 2026 split, the same
# split as final_tune_confirm.py; the 6 survey artworks are never in it):
#
#   w_click(type) = mean over tuning-half candidate cards of that type of gain / max gain in its artwork
#                   (COMBINED labels), divided by the largest type mean  -> in (0, 1]
#   S_prior_v2    = S_prior_v1(before normalisation) * w_click(type) ** TYPE_POW,  then min-max within artwork
#
# TYPE_POW was tuned on the same tuning half (grid 0.25 / 0.5 / 1 / 2 / 4): 1.0 for seed 2026 and for
# 6 of 10 random splits (baselines_eval.py). The weights are in type_prior_clicks.csv (written by
# final_v2_build.py); the constants below are the same numbers, used if the CSV is missing.
#
# Use exactly like final_model.py:
#   from final_model_v2 import FINAL_V2, final_prior_v2
#   prior = final_prior_v2(df, FINAL_V2)
# ==============================================================================
import os
import sys

import numpy as np
import pandas as pd

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.getcwd()
for _p in (HERE, os.path.join(HERE, "..", "ablation")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import final_model as fm1  # noqa: E402
from final_model import FINAL, OLD, start_level, u0_from_formula_value  # noqa: E402,F401

TYPE_POW = 1.0
TYPE_PRIOR_CSV = os.path.join(HERE, "type_prior_clicks.csv")
# filled from type_prior_clicks.csv; these defaults are overwritten by final_v2_build.py's output
TYPE_W_DEFAULT = {}


def load_type_weights(path=TYPE_PRIOR_CSV):
    if os.path.exists(path):
        t = pd.read_csv(path)
        return dict(zip(t["relation_type"], t["w_click"]))
    return dict(TYPE_W_DEFAULT)


TYPE_W = load_type_weights()
_V1_PRIOR = fm1.final_prior          # kept so a runner can patch final_model.final_prior safely
FINAL_V2 = dict(FINAL, type_pow=TYPE_POW)


def final_prior_v2(df, cfg=FINAL_V2, type_w=None):
    """S_prior of every card row. cfg without `type_pow` (or 0) gives exactly v1's final_prior."""
    pw = cfg.get("type_pow", 0.0)
    if not pw:
        return _V1_PRIOR(df, cfg)
    tw = TYPE_W if type_w is None else type_w
    mu = np.mean(list(tw.values())) if tw else 1.0
    w = df["relation_type"].map(tw).fillna(mu).clip(lower=1e-3)
    a = cfg["a_text"]
    r_base = a * df["S_text_norm"] + (1 - a) * df["S_PPR_norm"]
    s = r_base / (1 + np.log1p(df["S_deg"])) ** cfg["hub_beta"]
    ap = cfg.get("artemis_pow", 1.0 if cfg.get("artemis", True) else 0.0)
    if ap:
        s = s * df["w_artemis"] ** ap
    s = s * w ** pw
    if cfg["hop_era"]:
        s = s * df["jfactor"]
    g = s.groupby(df["artwork_qid"])
    if cfg["prior_col"] == "rank":
        return g.rank(pct=True, method="average").to_numpy()
    return ((s - g.transform("min")) / (g.transform("max") - g.transform("min") + 1e-9)).to_numpy()


def learn_type_weights(df, dv, cands, arts):
    """w_click(type) from the candidates of `arts` in one clickstream view (dv, cands from
    final_tune_confirm.candidates)."""
    ys, ts = [], []
    for a in arts:
        if a not in cands:
            continue
        c = cands[a]
        g = dv.loc[c, "gain"].to_numpy(float)
        if g.max() <= 0:
            continue
        ys.append(g / g.max())
        ts.append(df.loc[c, "relation_type"].to_numpy())
    s = pd.Series(np.concatenate(ys)).groupby(np.concatenate(ts)).agg(["mean", "size"])
    s["w_click"] = s["mean"] / s["mean"].max()
    return s.rename(columns={"mean": "mean_norm_gain", "size": "n_cards"}).rename_axis("relation_type").reset_index()


def recommend(ix, art, prior, n=0, u_eff=None, cfg=FINAL_V2, k=None):
    return fm1.recommend(ix, art, prior, n=n, u_eff=u_eff, cfg=cfg, k=k or fm1.ab.K)
