# ==============================================================================
# CELL Q — FINAL MODEL (roadmap: "update the model with what the evaluation showed")
#
# Standalone. It does NOT change any earlier cell or file. It imports the data loading and the
# greedy-MMR recommender from ablation_study.py (cells H + J + K) and changes four things that the
# clickstream (1,034 artworks) and survey (88 respondents) results pointed to:
#
#   1. Prior normalisation: min-max within the artwork instead of rank percentiles.
#   2. ArtEmis type prior: weakened to w_ArtEmis(type) ** ARTEMIS_POW (0 = dropped, 1 = old model).
#   3. Hub dampening: softer, S_hub = R_base / (1 + ln(1 + S_deg)) ** HUB_BETA (old model: 1).
#   4. New users start at the beginner level: u0 = U_DEFAULT (1.0) when there are no onboarding
#      answers; with answers, the old formula is squeezed into 1..2 (U0_RULE = "shifted"), so the
#      order of users is kept but nobody starts above the intermediate level.
#
# The values below were chosen by final_tune_confirm.py on a TUNING half of the clickstream artworks
# (the 6 survey artworks are kept out of it) and then checked on the other, held-out half, on the
# clicks-only views and on the survey. See final/results/final_report.md.
#
# Use:
#   from final_model import FINAL, OLD, final_prior, start_level
#   prior = final_prior(df, FINAL)            # one number per card row of the 1,200 CSV
#   u0 = start_level(answers=None)            # 1.0 (beginner)
#   rows = ab.recommend(ix, art, prior, FINAL, ab.lam_of(FINAL, n), u_eff)
# ==============================================================================
import os
import sys

import numpy as np

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.getcwd()
for _p in (HERE, os.path.join(HERE, "..", "ablation")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import ablation_study as ab  # noqa: E402

# ------------------------------------------------------------------ final settings (from tuning)
ARTEMIS_POW = 0.0        # chosen on the tuning half; see report
HUB_BETA = 0.75
U_DEFAULT = 1.0          # beginner start when there are no onboarding answers (anonymous readers ~ u = 1)
U0_RULE = "shifted"      # with answers: 1 + (formula - 1) / 2, i.e. the old formula squeezed into 1..2.
                         # Other rules: "beginner" (everyone U_DEFAULT), "formula" (old cell H formula)

FINAL = dict(ab.FULL, prior_col="minmax", artemis_pow=ARTEMIS_POW, hub_beta=HUB_BETA,
             u_default=U_DEFAULT, u0_rule=U0_RULE)
# the model before this update (cells H + J + K as evaluated so far)
OLD = dict(ab.FULL, prior_col="rank", artemis_pow=1.0, hub_beta=1.0, u_default=2.0, u0_rule="formula")


def final_prior(df, cfg=FINAL):
    """S_prior of every card row, normalised within its artwork (cell J with the new switches).
    cfg keys used: a_text, hub_beta, artemis_pow (or the old bool `artemis`), hop_era, prior_col."""
    a = cfg["a_text"]
    r_base = a * df["S_text_norm"] + (1 - a) * df["S_PPR_norm"]
    s = r_base / (1 + np.log1p(df["S_deg"])) ** cfg["hub_beta"]
    pw = cfg.get("artemis_pow", 1.0 if cfg.get("artemis", True) else 0.0)
    if pw:
        s = s * df["w_artemis"] ** pw
    if cfg["hop_era"]:
        s = s * df["jfactor"]
    g = s.groupby(df["artwork_qid"])
    if cfg["prior_col"] == "rank":
        return g.rank(pct=True, method="average").to_numpy()
    return ((s - g.transform("min")) / (g.transform("max") - g.transform("min") + 1e-9)).to_numpy()


def start_level(answers=None, cfg=FINAL):
    """u0 for a new user. answers = (q1 familiarity 1-3, q2 movement quiz 0/1, q3 depth 1-3) or None."""
    if answers is None:
        return float(cfg.get("u_default", 2.0))
    return u0_from_formula_value(ab.u0_formula(*answers), cfg)


def u0_from_formula_value(u_formula, cfg=FINAL):
    """Same as start_level but from an already computed formula value (survey files store u0)."""
    rule = cfg.get("u0_rule", "formula")
    if rule == "beginner" or not cfg.get("onboarding", True):
        return float(cfg.get("u_default", 2.0))
    if rule == "shifted":
        return 1.0 + (float(u_formula) - 1.0) / 2.0
    return float(u_formula)


def recommend(ix, art, prior, n=0, u_eff=None, cfg=FINAL, k=ab.K):
    """Top-k card rows for one artwork (n = artworks seen so far, u_eff = user level)."""
    ue = cfg.get("u_default", 1.0) if u_eff is None else u_eff
    return ab.recommend(ix, art, prior, cfg, ab.lam_of(cfg, n), ue, np.random.default_rng(0), k=k)
