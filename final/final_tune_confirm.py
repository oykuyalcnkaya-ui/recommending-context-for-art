# ==============================================================================
# CELL Q2 — TUNE THE FINAL MODEL ON HALF OF THE CLICKSTREAM ARTWORKS, CONFIRM ON THE OTHER HALF
#
# Run:  python final_tune_confirm.py --big phase1_phase2_clean_1200artworks.csv \
#                                    --prep ../clickstream/prep --out results
# Needs: final_model.py (this folder), ../ablation/ablation_study.py, ../clickstream/clickstream_ablation.py
#        (labels, views and metrics are reused from cell P unchanged, so numbers are comparable).
#
# 1. Split. Artworks of the COMBINED view (pooled clicks, else article-link label) are split 50/50 at
#    random (seed 2026) into TUNE and TEST. The 6 survey artworks always go to TEST, so the survey
#    check stays independent of tuning.
# 2. Tune (TUNE half, COMBINED view, NDCG@5, model at n = 0):
#      prior normalisation {rank, min-max} x ArtEmis power {0, 0.25, 0.5, 1}
#      x hub beta {0, 0.25, 0.5, 0.75, 1} x reader level u {1, 1.5, 2}      = 120 settings.
# 3. Confirm (TEST half, and all artworks) on COMBINED and the clicks-only views ALL_ML, ALL, LINKED,
#    LINKED_POSADJ: the final model against the old model and one-change-at-a-time variants,
#    with 95% bootstrap CIs of the paired difference (over artworks).
# Outputs: tuning_grid.csv, clickstream_final_per_artwork.csv, clickstream_final_summary.csv,
#          clickstream_final_report.md
# ==============================================================================
import argparse
import itertools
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
import clickstream_ablation as cs  # noqa: E402
from final_model import FINAL, OLD, final_prior  # noqa: E402

SEED = 2026
N_BOOT = 2000
N_RANDOM = 20
VIEWS = ["COMBINED", "ALL_ML", "ALL", "LINKED", "LINKED_POSADJ"]
GRID = dict(prior_col=["rank", "minmax"], artemis_pow=[0.0, 0.25, 0.5, 1.0],
            hub_beta=[0.0, 0.25, 0.5, 0.75, 1.0], u=[1.0, 1.5, 2.0])
FIXED_SPLIT = os.path.join(HERE, "split_fixed.csv")   # optional; delete it for a fresh random split
SURVEY_ARTS = {"Q45585"}   # completed from the survey cards file in main()


def variants(final):
    """name -> cfg. Every cfg carries the population reader level `u` used at n = 0."""
    F = dict(final, u=final["u_default"])
    return {
        "Final model": F,
        "Old model (rank, ArtEmis, hub 1, u=2)": dict(OLD, u=2.0),
        "Final, rank prior": dict(F, prior_col="rank"),
        "Final, full ArtEmis prior (pow 1)": dict(F, artemis_pow=1.0),
        "Final, half ArtEmis prior (pow 0.5)": dict(F, artemis_pow=0.5),
        "Final, old hub dampening (beta 1)": dict(F, hub_beta=1.0),
        "Final, no hub dampening (beta 0)": dict(F, hub_beta=0.0),
        "Final, start level u=2": dict(F, u=2.0),
        "Final - text similarity": dict(F, a_text=0.0),
        "Final - PPR": dict(F, a_text=1.0),
        "Final - 2-hop/era down-weighting": dict(F, hop_era=False),
        "Final - MMR (no penalty, no cap)": dict(F, gamma_div=0.0, max_per_type=99),
        "Final - depth term (prior only)": dict(F, lam_fixed=1.0),
        "Baseline: random": dict(F, order="random"),
        "Baseline: most-linked (S_deg)": dict(F, order="popularity"),
        "Reference: article link order": dict(F, order="article"),
    }


# ------------------------------------------------------------------ evaluation core
def candidates(d, ix, view):
    """artwork -> candidate rows (same rule as cell P's run())."""
    dv = cs.view_frame(d, view)
    out = {}
    for art, rows in ix.rows.items():
        sub = dv.loc[rows]
        keep = sub["clicks"].notna() & (sub["linked"] if view.startswith("LINKED") else True)
        cand = rows[keep.to_numpy()]
        if len(cand) >= cs.MIN_CANDS and dv.loc[cand, "rel"].sum() > 0:
            out[art] = cand
    return dv, out


class Evaluator:
    def __init__(self, df, ix, d):
        self.df, self.ix, self.d = df, ix, d
        self._priors = {}
        self.views = {v: candidates(d, ix, v) for v in VIEWS}

    def prior(self, cfg):
        key = (cfg["a_text"], cfg["hub_beta"], cfg.get("artemis_pow", 1.0), cfg["hop_era"], cfg["prior_col"])
        if key not in self._priors:
            self._priors[key] = final_prior(self.df, cfg)
        return self._priors[key]

    def orders(self, cfg, art, cand, dv):
        if cfg["order"] == "article":
            return [cand[np.argsort(dv.loc[cand, "link_pos"].fillna(1e9).to_numpy(), kind="stable")]]
        if cfg["order"] == "random":
            rng = np.random.default_rng(SEED + int(art.lstrip("Q")) % 100000)
            return [cand[rng.permutation(len(cand))] for _ in range(N_RANDOM)]
        if cfg["order"] == "popularity":
            return [cand[np.argsort(-self.ix.deg[cand], kind="stable")]]
        full = ab.recommend_all(self.ix, art, self.prior(cfg), cfg, ab.lam_of(cfg, 0), cfg["u"])
        cset = set(cand.tolist())
        return [np.array([x for x in full if x in cset])]

    def per_artwork(self, cfg, view, arts=None, fast=False):
        dv, cands = self.views[view]
        rows = []
        for art, cand in cands.items():
            if arts is not None and art not in arts:
                continue
            if fast:            # NDCG@5 only (tuning)
                o = self.orders(cfg, art, cand, dv)[0]
                g = dv["gain"].to_numpy()
                rows.append(dict(artwork_qid=art, ndcg5=cs.ndcg(g[o], g[o], 5)))
            else:
                ms = pd.DataFrame([cs.metrics(o, dv) for o in self.orders(cfg, art, cand, dv)]).mean()
                rows.append(dict(artwork_qid=art, **ms.to_dict()))
        return pd.DataFrame(rows)


def boot(v, seed=SEED):
    v = np.asarray(v, float)
    v = v[~np.isnan(v)]
    if len(v) == 0:
        return np.nan, np.nan, np.nan
    b = np.random.default_rng(seed).choice(v, (N_BOOT, len(v))).mean(1)
    return float(v.mean()), *np.percentile(b, [2.5, 97.5])


# ------------------------------------------------------------------ steps
def split(ev):
    arts = sorted(ev.views["COMBINED"][1])
    rng = np.random.default_rng(SEED)
    rest = [a for a in arts if a not in SURVEY_ARTS]
    rng.shuffle(rest)
    if os.path.exists(FIXED_SPLIT):
        # keep every artwork in the half it was in before the influence-card fix (2026-12-21), so held-out
        # artworks stay held out; artworks that only now have labels are split at random
        was = pd.read_csv(FIXED_SPLIT).set_index("artwork_qid")["split"].to_dict()
        fresh = [a for a in rest if a not in was]
        tune = {a for a in rest if was.get(a) == "tune"} | set(fresh[: len(fresh) // 2])
        return tune, set(arts) - tune
    tune = set(rest[: len(rest) // 2])
    test = set(arts) - tune
    return tune, test


def tune_grid(ev, tune):
    out = []
    keys = list(GRID)
    for vals in itertools.product(*GRID.values()):
        p = dict(zip(keys, vals))
        cfg = dict(FINAL, **p)
        m = ev.per_artwork(cfg, "COMBINED", tune, fast=True)
        out.append(dict(p, ndcg5_tune=m["ndcg5"].mean(), n_artworks=len(m)))
    g = pd.DataFrame(out).sort_values("ndcg5_tune", ascending=False).reset_index(drop=True)
    return g


def confirm(ev, final, sets):
    V = variants(final)
    per = []
    for view in VIEWS:
        for name, cfg in V.items():
            m = ev.per_artwork(cfg, view)
            m["view"], m["variant"] = view, name
            per.append(m)
    per = pd.concat(per, ignore_index=True)
    mets = ["ndcg5", "ndcg3", "ndcg10", "map5", "mrr", "entropy5"]
    rows = []
    for split_name, arts in sets.items():
        for view in VIEWS:
            pv = per[(per["view"] == view) & per["artwork_qid"].isin(arts)]
            base = pv[pv["variant"] == "Final model"].set_index("artwork_qid")
            for name in V:
                g = pv[pv["variant"] == name].set_index("artwork_qid")
                r = dict(split=split_name, view=view, variant=name, n_artworks=len(g))
                for mm in mets:
                    r[mm], r[mm + "_lo"], r[mm + "_hi"] = boot(g[mm])
                    r["d_" + mm], r["d_" + mm + "_lo"], r["d_" + mm + "_hi"] = boot(g[mm] - base.loc[g.index, mm])
                rows.append(r)
    return per, pd.DataFrame(rows)


# ------------------------------------------------------------------ report
def star(r, m):
    lo, hi = r[f"d_{m}_lo"], r[f"d_{m}_hi"]
    return "*" if not (np.isnan(lo) or lo <= 0 <= hi) else ""


def table(s, split_name, view):
    t = s[(s["split"] == split_name) & (s["view"] == view)]
    L = ["| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | MAP@5 | dMAP@5 | MRR | Type entropy top-5 |",
         "|---|---|---|---|---|---|---|---|"]
    for _, r in t.iterrows():
        L.append(f"| {r['variant']} | {r['ndcg5']:.3f} [{r['ndcg5_lo']:.3f}, {r['ndcg5_hi']:.3f}] | "
                 f"{r['d_ndcg5']:+.3f}{star(r, 'ndcg5')} | {r['ndcg3']:.3f} | {r['map5']:.3f} | "
                 f"{r['d_map5']:+.3f}{star(r, 'map5')} | {r['mrr']:.3f} | {r['entropy5']:.2f} |")
    return L, int(t["n_artworks"].max())


def write_report(path, grid, final, s, tune, test):
    best = grid.iloc[0]
    L = ["# Final model: tuning and clickstream confirmation", "",
         f"Tuning half: {len(tune)} artworks, held-out test half: {len(test)} artworks (COMBINED view; "
         "the 6 survey artworks are always in the test half). Model at n = 0. `*` = 95% bootstrap CI of "
         "the paired difference vs the final model excludes 0.", "",
         "## 1. Tuning (120 settings, tuning half, COMBINED, NDCG@5)", "",
         f"Best setting: prior = {best['prior_col']}, ArtEmis power = {best['artemis_pow']}, "
         f"hub beta = {best['hub_beta']}, reader level u = {best['u']} -> NDCG@5 {best['ndcg5_tune']:.3f}.", "",
         f"Final model uses: prior = {final['prior_col']}, ArtEmis power = {final['artemis_pow']}, "
         f"hub beta = {final['hub_beta']}, start level u = {final['u_default']}.", "",
         "Top 10 settings:", "", "| prior | ArtEmis pow | hub beta | u | NDCG@5 (tune) |", "|---|---|---|---|---|"]
    for _, r in grid.head(10).iterrows():
        L.append(f"| {r['prior_col']} | {r['artemis_pow']} | {r['hub_beta']} | {r['u']} | {r['ndcg5_tune']:.3f} |")
    L += ["", "Mean NDCG@5 (tune) over the grid, one setting at a time (min-max prior only):", ""]
    mm = grid[grid["prior_col"] == "minmax"]
    for k in ["artemis_pow", "hub_beta", "u"]:
        t = mm.groupby(k)["ndcg5_tune"].agg(["mean", "max"])
        L.append(f"- {k}: " + ", ".join(f"{i} -> mean {r['mean']:.3f} / best {r['max']:.3f}" for i, r in t.iterrows()))
    L.append("")
    titles = {"COMBINED": "COMBINED (pooled clicks, else article-link label): main table",
              "ALL_ML": "ALL_ML: clicks pooled over 17 languages, all candidates (clicks only)",
              "ALL": "ALL: English clicks, all candidates (clicks only)",
              "LINKED": "LINKED: English clicks, only cards linked in the article (clicks only)",
              "LINKED_POSADJ": "LINKED, position-adjusted clicks (clicks only)"}
    n = 2
    for split_name in ["test", "all"]:
        for view in VIEWS:
            tl, na = table(s, split_name, view)
            L += [f"## {n}. {'Held-out TEST half' if split_name == 'test' else 'All artworks'}: {titles[view]} ({na} artworks)", ""] + tl + [""]
            n += 1
    open(path, "w").write("\n".join(L))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--big", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--prep", default=os.path.join(HERE, "..", "clickstream", "prep"))
    ap.add_argument("--survey-cards", default=os.path.join(HERE, "..", "survey", "six", "survey_cards_30_tr_v2.csv"))
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    ap.add_argument("--labels-cache", default=None, help="optional pickle of cell P's labels (speed)")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    if os.path.exists(a.survey_cards):
        SURVEY_ARTS.update(pd.read_csv(a.survey_cards, encoding="utf-8-sig")["artwork_qid"].unique())
    df = ab.load_cards(a.big)
    ix = ab.Index(df)
    if a.labels_cache and os.path.exists(a.labels_cache):
        d = pd.read_pickle(a.labels_cache)
    else:
        d = cs.build_labels(df, a.prep)
        if a.labels_cache:
            d.to_pickle(a.labels_cache)
    ev = Evaluator(df, ix, d)
    tune, test = split(ev)
    print(f"Split: {len(tune)} tuning / {len(test)} test artworks")
    grid = tune_grid(ev, tune)
    grid.to_csv(os.path.join(a.out, "tuning_grid.csv"), index=False)
    best = grid.iloc[0]
    print("Best on tuning half:\n", grid.head(10).to_string())
    chosen = {k: FINAL[k] if k != "u" else FINAL["u_default"] for k in GRID}
    if any(chosen[k] != best[k] for k in GRID):
        print(f"NOTE: final_model.py uses {chosen}, the tuning best is {best[list(GRID)].to_dict()}.")
    all_arts = set(ev.views["COMBINED"][1]) | set().union(*[set(c) for _, c in ev.views.values()])
    per, summ = confirm(ev, FINAL, {"test": test | (all_arts - tune - test), "all": all_arts})
    per.to_csv(os.path.join(a.out, "clickstream_final_per_artwork.csv"), index=False)
    summ.to_csv(os.path.join(a.out, "clickstream_final_summary.csv"), index=False)
    pd.DataFrame({"artwork_qid": sorted(tune | test), "split": ["tune" if x in tune else "test" for x in sorted(tune | test)]}) \
        .to_csv(os.path.join(a.out, "split.csv"), index=False)
    write_report(os.path.join(a.out, "clickstream_final_report.md"), grid, FINAL, summ, tune, test)
    print(open(os.path.join(a.out, "clickstream_final_report.md")).read()[:6000])


if __name__ == "__main__":
    main(sys.argv[1:] if "ipykernel" not in sys.modules else [])
