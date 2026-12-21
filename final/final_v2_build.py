# ==============================================================================
# CELL Q-v2 BUILD — LEARN THE CLICK TYPE PRIOR ON THE TUNING HALF, CONFIRM v2 ON THE HELD-OUT HALF
#
# Run:  python final_v2_build.py --big phase1_phase2_clean_1200artworks.csv --out results_v2
# Standalone: writes type_prior_clicks.csv (read by final_model_v2.py) and results_v2/clickstream_v2_*.
# Same split, labels, views and metrics as final_tune_confirm.py (seed 2026: 514 tuning / 520 test).
# ==============================================================================
import argparse
import os
import sys

import numpy as np
import pandas as pd

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.getcwd()
for _p in (HERE, os.path.join(HERE, "..", "ablation"), os.path.join(HERE, "..", "clickstream")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import ablation_study as ab  # noqa: E402
import baselines_eval as be  # noqa: E402
import clickstream_ablation as cs  # noqa: E402
import final_model_v2 as v2  # noqa: E402
import final_tune_confirm as ftc  # noqa: E402
from final_model import FINAL, OLD  # noqa: E402

POW_GRID = [0.25, 0.5, 1.0, 2.0, 4.0]


class EvaluatorV2(ftc.Evaluator):
    def prior(self, cfg):
        key = (cfg["a_text"], cfg["hub_beta"], cfg.get("artemis_pow", 1.0), cfg["hop_era"], cfg["prior_col"],
               cfg.get("type_pow", 0.0))
        if key not in self._priors:
            self._priors[key] = v2.final_prior_v2(self.df, cfg)
        return self._priors[key]


def variants(final):
    F = dict(final, u=final["u_default"])
    V1 = dict(FINAL, u=FINAL["u_default"])
    return {
        "Final model": F,
        "Final v1 (no type prior)": V1,
        "Old model (rank, ArtEmis, hub 1, u=2)": dict(OLD, u=2.0),
        "v2, type prior power 0.5": dict(F, type_pow=0.5),
        "v2, type prior power 2": dict(F, type_pow=2.0),
        "v2, rank prior": dict(F, prior_col="rank"),
        "v2, start level u=2": dict(F, u=2.0),
        "v2 - text similarity": dict(F, a_text=0.0),
        "v2 - PPR": dict(F, a_text=1.0),
        "v2 - hub dampening": dict(F, hub_beta=0.0),
        "v2 - MMR (no penalty, no cap)": dict(F, gamma_div=0.0, max_per_type=99),
        "v2 - depth term (prior only)": dict(F, lam_fixed=1.0),
        "Baseline: random": dict(F, order="random"),
        "Reference: article link order": dict(F, order="article"),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--big", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--prep", default=os.path.join(HERE, "..", "clickstream", "prep"))
    ap.add_argument("--survey-cards", default=os.path.join(HERE, "..", "survey", "six", "survey_cards_30_tr_v2.csv"))
    ap.add_argument("--out", default=os.path.join(HERE, "results_v2"))
    ap.add_argument("--labels-cache", default=None)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    if os.path.exists(a.survey_cards):
        ftc.SURVEY_ARTS.update(pd.read_csv(a.survey_cards, encoding="utf-8-sig")["artwork_qid"].unique())
    df = ab.load_cards(a.big)
    ix = ab.Index(df)
    if a.labels_cache and os.path.exists(a.labels_cache):
        d = pd.read_pickle(a.labels_cache)
    else:
        d = cs.build_labels(df, a.prep)
        if a.labels_cache:
            d.to_pickle(a.labels_cache)
    ev = EvaluatorV2(df, ix, d)
    tune, test = ftc.split(ev)
    print(f"Split: {len(tune)} tuning / {len(test)} test")

    # 1. learn w_click(type) on the tuning half (COMBINED labels)
    dv, cands = ev.views["COMBINED"]
    tw = v2.learn_type_weights(df, dv, cands, tune)
    tw.to_csv(v2.TYPE_PRIOR_CSV, index=False)
    tw.to_csv(os.path.join(a.out, "type_prior_clicks.csv"), index=False)
    v2.TYPE_W.clear()
    v2.TYPE_W.update(dict(zip(tw["relation_type"], tw["w_click"])))
    print(tw.to_string(index=False))

    # 2. tune the power on the tuning half (other settings = v1 final)
    rows = []
    for pw in [0.0] + POW_GRID:
        cfg = dict(FINAL, type_pow=pw, u=FINAL["u_default"])
        rows.append(dict(type_pow=pw, ndcg5_tune=ev.per_artwork(cfg, "COMBINED", tune, fast=True)["ndcg5"].mean()))
    grid = pd.DataFrame(rows)
    grid.to_csv(os.path.join(a.out, "type_pow_grid.csv"), index=False)
    best = float(grid.loc[grid["ndcg5_tune"].idxmax(), "type_pow"])
    print(grid.to_string(index=False), "\nbest power:", best)
    if best != v2.TYPE_POW:
        print(f"NOTE: final_model_v2.TYPE_POW = {v2.TYPE_POW}, tuning best = {best}")
    final = dict(v2.FINAL_V2, type_pow=best)

    # 3. confirm on the held-out half, all five views
    ftc.variants = variants
    all_arts = set(ev.views["COMBINED"][1]) | set().union(*[set(c) for _, c in ev.views.values()])
    test_set = test | (all_arts - tune - test)
    per, summ = ftc.confirm(ev, final, {"test": test_set, "all": all_arts})
    per.to_csv(os.path.join(a.out, "clickstream_v2_per_artwork.csv"), index=False)
    summ.to_csv(os.path.join(a.out, "clickstream_v2_summary.csv"), index=False)
    # Wilcoxon + Holm on the test half (same helper as the baselines)
    be.VIEWS = ftc.VIEWS
    mt = be.main_table(per[per["artwork_qid"].isin(test_set)].rename(columns={"variant": "method"}),
                       list(variants(final)))
    mt.to_csv(os.path.join(a.out, "clickstream_v2_test_wilcoxon.csv"), index=False)
    L = ["# Final model v2 (click-learned type prior): held-out clickstream check", "",
         f"Type prior learned on the tuning half ({len(tune)} artworks), power tuned there: {best}. "
         f"Test half: {len(test)} COMBINED artworks. `*` = 95% bootstrap CI of the paired difference vs v2 excludes 0; "
         "p = Wilcoxon signed-rank, Holm-adjusted within the view.", "",
         "## Learned type weights", "", "| Type | mean normalised gain | cards | w_click |", "|---|---|---|---|"]
    for _, r in tw.sort_values("w_click", ascending=False).iterrows():
        L.append(f"| {r['relation_type']} | {r['mean_norm_gain']:.3f} | {r['n_cards']} | {r['w_click']:.3f} |")
    L += ["", "Power grid (tuning half): " + ", ".join(f"{r.type_pow} -> {r.ndcg5_tune:.3f}" for r in grid.itertuples()), ""]
    for view in ftc.VIEWS:
        t = mt[mt["view"] == view]
        L += [f"## Held-out half, {view} ({int(t['n_artworks'].max())} artworks)", "",
              "| Variant | NDCG@5 [95% CI] | Δ vs v2 [95% CI] | p (Holm) | MAP@5 | MRR | Type entropy |", "|---|---|---|---|---|---|---|"]
        for _, r in t.iterrows():
            L.append(f"| {r['method']} | {be.ci(r, 'ndcg5')} | {be.dci(r, 'ndcg5')} | {be.pfmt(r['p_holm_ndcg5'])} | "
                     f"{r['map5']:.3f} | {r['mrr']:.3f} | {r['entropy5']:.2f} |")
        L.append("")
    s_all = summ[(summ["split"] == "all") & (summ["variant"].isin(["Final model", "Final v1 (no type prior)"]))]
    L += ["## All artworks (tuning + test; the tuning half is in-sample for the type prior)", ""]
    for _, r in s_all.iterrows():
        L.append(f"- {r['view']}, {r['variant']}: NDCG@5 {r['ndcg5']:.3f} ({int(r['n_artworks'])} artworks)")
    open(os.path.join(a.out, "clickstream_v2_report.md"), "w").write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1:] if "ipykernel" not in sys.modules else [])
