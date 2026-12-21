# ==============================================================================
# CELL R2 — STANDARD BASELINES + CIRCULARITY CHECKS ON THE HELD-OUT CLICKSTREAM HALF
#
# Run:  python baselines_eval.py --big phase1_phase2_clean_1200artworks.csv \
#                                --prep ../clickstream/prep --out results/baselines
# Needs: final_model.py, final_tune_confirm.py, baselines_text.py (this folder),
#        ../ablation/ablation_study.py, ../clickstream/clickstream_ablation.py, lightgbm, scikit-learn, scipy.
# Standalone: no earlier file is changed. Labels, views, candidates, metrics and the split rule are
# imported from final_tune_confirm.py / clickstream_ablation.py, so seed 2026 gives exactly the
# held-out half used in final_report.md (520 COMBINED artworks, 351 ALL_ML).
#
# What it does, for each of N_SEEDS random tuning/test splits (seed 2026 first = the reported split):
#   1. Split the COMBINED artworks 50/50 (survey artworks always in test).
#   2. On the TUNING half only: re-tune the final model (same 120-setting grid), compute click
#      popularity of every context and every context type, and train two learning-to-rank models
#      (LightGBM LambdaMART, logistic regression) on the same card features the model has.
#   3. On the TEST half: score every method on COMBINED (pooled clicks, else article-link label) and
#      ALL_ML (real clicks only, 17 languages).
# Main table = seed 2026: mean [95% bootstrap CI over artworks], paired difference vs the final model
# [95% bootstrap CI], two-sided Wilcoxon signed-rank p and Holm-adjusted p (per view, all rows).
# Seed table = mean, SD, min and max over the N_SEEDS splits (each with its own re-tuning/training).
#
# Circularity ("Wikipedia predicting Wikipedia"): S_text compares the artwork's OWN Wikipedia lead with
# the card's lead (see baselines_text.py). The final model is re-scored with S_text rebuilt from
# (a) the lead with every linked word deleted and (b) no Wikipedia at all for the artwork (title +
# Wikidata facts), (c) title only, and (d) no text. Plus LambdaMART without any text feature.
# ==============================================================================
import argparse
import os
import sys
import time

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.getcwd()
for _p in (HERE, os.path.join(HERE, "..", "ablation"), os.path.join(HERE, "..", "clickstream")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import ablation_study as ab  # noqa: E402
import baselines_text as bt  # noqa: E402
import clickstream_ablation as cs  # noqa: E402
import final_tune_confirm as ftc  # noqa: E402
from final_model import FINAL, final_prior  # noqa: E402

SEEDS = [2026, 1, 2, 3, 4, 5, 6, 7, 8, 9]
VIEWS = ["COMBINED", "ALL_ML"]
N_BOOT = 2000
METS = ["ndcg5", "ndcg3", "ndcg10", "map5", "mrr", "entropy5"]
TYPES = None  # filled in main

MAIN = [
    "Final model",
    "Text only: LSA cosine (S_text)",
    "Text only: TF-IDF cosine",
    "Text only: BM25",
    "Graph only: PPR",
    "Graph only: Adamic-Adar",
    "Popularity: KG degree",
    "Popularity: context clicks (tuning half)",
    "Popularity: context type (tuning half)",
    "LTR: LambdaMART (LightGBM)",
    "LTR: logistic regression",
    "Random",
    "Reference: article link order",
]
CIRC = [
    "Final, S_text rebuilt from own lead (check)",
    "Final, own lead with linked words removed",
    "Final, no artwork Wikipedia text (title + Wikidata facts)",
    "Final, title only",
    "Final, no text similarity",
    "LTR: LambdaMART, no text features",
    "Text only: title + Wikidata facts",
]
EXTRA = [
    "Final + type prior learned from tuning-half clicks",
    "Final with LambdaMART score as prior (depth + MMR kept)",
]
TEXT_SWAP = {  # method -> column that replaces S_text_norm
    "Final, S_text rebuilt from own lead (check)": "S_text_lead_norm",
    "Final, own lead with linked words removed": "S_text_masked_norm",
    "Final, no artwork Wikipedia text (title + Wikidata facts)": "S_text_meta_norm",
    "Final, title only": "S_text_title_norm",
}
SCORE_COL = {
    "Text only: LSA cosine (S_text)": "S_text",
    "Text only: TF-IDF cosine": "S_tfidf",
    "Text only: BM25": "S_bm25",
    "Graph only: PPR": "S_PPR",
    "Graph only: Adamic-Adar": "S_AA",
    "Popularity: KG degree": "S_deg",
    "Text only: title + Wikidata facts": "S_text_meta",
}
TEXT_FEATS = ["S_text", "S_text_norm", "S_bm25", "S_tfidf", "r_text", "r_bm25"]


# ------------------------------------------------------------------ helpers
def split(arts, seed):
    if seed == ftc.SEED and os.path.exists(ftc.FIXED_SPLIT):      # same held-out half as final_tune_confirm.py
        was = pd.read_csv(ftc.FIXED_SPLIT).set_index("artwork_qid")["split"]
        tune = set(was.index[was == "tune"]) & set(arts)
        return tune, set(arts) - tune
    rng = np.random.default_rng(seed)
    rest = [a for a in sorted(arts) if a not in ftc.SURVEY_ARTS]
    rng.shuffle(rest)
    tune = set(rest[: len(rest) // 2])
    return tune, set(arts) - tune


def boot(v, seed=2026):
    v = np.asarray(v, float)
    v = v[~np.isnan(v)]
    if len(v) == 0:
        return np.nan, np.nan, np.nan
    b = np.random.default_rng(seed).choice(v, (N_BOOT, len(v))).mean(1)
    return float(v.mean()), *np.percentile(b, [2.5, 97.5])


def holm(p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = ~np.isnan(p)
    idx = np.argsort(p[ok])
    m = ok.sum()
    adj = np.minimum(1, np.maximum.accumulate((m - np.arange(m)) * p[ok][idx]))
    tmp = np.empty(m)
    tmp[idx] = adj
    out[ok] = tmp
    return out


def norm_gain(dv, rows):
    g = dv.loc[rows, "gain"].to_numpy(float)
    mx = g.max()
    return g / mx if mx > 0 else g


def features(df):
    """Card features available for an unseen artwork (no click data)."""
    art = df["artwork_qid"]
    X = pd.DataFrame(index=df.index)
    for c in ["S_text", "S_text_norm", "S_PPR", "S_PPR_norm", "S_AA", "hop_distance", "layer", "jfactor",
              "w_artemis", "S_bm25", "S_tfidf"]:
        X[c] = df[c].astype(float)
    X["log_deg"] = np.log1p(df["S_deg"])
    X["generic_hub"] = df["generic_hub"].astype(float)
    X["n_cards"] = art.map(art.value_counts()).astype(float)
    for c, n in [("S_text", "r_text"), ("S_PPR", "r_ppr"), ("S_deg", "r_deg"), ("S_bm25", "r_bm25")]:
        X[n] = df[c].groupby(art).rank(pct=True)
    for t in TYPES:
        X["type_" + t] = (df["relation_type"] == t).astype(float)
    return X


# ------------------------------------------------------------------ one split
class Run:
    def __init__(self, df, ix, d, views):
        self.df, self.ix, self.d, self.views = df, ix, d, views
        self.X = features(df)
        self._prior = {}
        self.ev = ftc.Evaluator(df, ix, d)   # its .views also hold the 5 views; we only use ours

    def prior(self, cfg, text_col=None):
        key = (text_col,) + tuple(cfg[k] for k in ("a_text", "hub_beta", "artemis_pow", "hop_era", "prior_col"))
        if key not in self._prior:
            dd = self.df if text_col is None else self.df.assign(S_text_norm=self.df[text_col])
            self._prior[key] = final_prior(dd, cfg)
        return self._prior[key]

    def model_order(self, cfg, art, cand, text_col=None, prior=None):
        prior = self.prior(cfg, text_col) if prior is None else prior
        full = ab.recommend_all(self.ix, art, prior, cfg, ab.lam_of(cfg, 0), cfg["u"])
        cset = set(cand.tolist())
        return np.array([x for x in full if x in cset])

    def tune(self, tune):
        best, best_v = None, -1
        for p in ftc.itertools.product(*ftc.GRID.values()):
            cfg = dict(FINAL, **dict(zip(ftc.GRID, p)))
            m = self.ev.per_artwork(cfg, "COMBINED", tune, fast=True)["ndcg5"].mean()
            if m > best_v + 1e-12:
                best, best_v = cfg, m
        return best, best_v

    def fit(self, tune, seed, cfg):
        """Popularity tables and LTR models from the TUNING half (COMBINED labels)."""
        dv, cands = self.views["COMBINED"]
        rows, groups, y = [], [], []
        for art in sorted(tune):
            if art not in cands:
                continue
            c = cands[art]
            rows.append(c)
            groups.append(len(c))
            y.append(norm_gain(dv, c))
        rows, y = np.concatenate(rows), np.concatenate(y)
        ctx = self.df.loc[rows, "context_qid"].to_numpy()
        typ = self.df.loc[rows, "relation_type"].to_numpy()
        mu = y.mean()
        tab = pd.DataFrame({"ctx": ctx, "y": y}).groupby("ctx")["y"].agg(["sum", "count"])
        self.ctx_tab, self.mu = tab, mu
        self.type_pop = pd.Series(y).groupby(typ).mean()
        # smoothed context popularity (m = 2); leave-one-out for the training rows themselves
        allc = self.df["context_qid"]
        s, n = allc.map(tab["sum"]).fillna(0).to_numpy(), allc.map(tab["count"]).fillna(0).to_numpy()
        self.ctx_pop = (s + 2 * mu) / (n + 2)
        X = self.X.copy()
        X["ctx_pop"] = self.ctx_pop
        Xtr = X.loc[rows].copy()
        ctx_series = pd.Series(ctx)
        s_tr = ctx_series.map(tab["sum"]).to_numpy() - y
        n_tr = ctx_series.map(tab["count"]).to_numpy() - 1
        Xtr["ctx_pop"] = (s_tr + 2 * mu) / (n_tr + 2)
        self.Xall = X
        lab = np.where(y > 0, np.ceil(4 * y), 0).astype(int)
        import lightgbm as lgb
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        self.models = {}
        for name, cols in [("full", list(X.columns)), ("notext", [c for c in X.columns if c not in TEXT_FEATS])]:
            m = lgb.LGBMRanker(objective="lambdarank", n_estimators=300, learning_rate=0.05, num_leaves=15,
                               min_child_samples=20, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                               random_state=seed, verbose=-1)
            m.fit(Xtr[cols], lab, group=groups)
            self.models[name] = (m, cols)
        lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
        lr.fit(Xtr, (y > 0).astype(int))
        self.models["logreg"] = (lr, list(X.columns))
        # diagnostics: (1) the final prior times a type prior from tuning-half clicks (power tuned on the
        # tuning half), in place of the dropped ArtEmis type prior; (2) LambdaMART's score min-maxed
        # within the artwork and used as the prior of the final model (depth term + MMR unchanged)
        tw = (self.df["relation_type"].map(self.type_pop).fillna(mu) / self.type_pop.max()).clip(lower=1e-3)
        dfw = self.df.assign(w_artemis=tw)
        best, best_v = None, -1
        dvc, cc = self.views["COMBINED"]
        g = dvc["gain"].to_numpy()
        for pw in [0.25, 0.5, 1.0, 2.0, 4.0]:
            pr = final_prior(dfw, dict(cfg, artemis_pow=pw))
            v = np.nanmean([cs.ndcg(g[o], g[o], 5) for o in
                            (self.model_order(cfg, a_, cc[a_], prior=pr) for a_ in tune if a_ in cc)])
            if v > best_v:
                best, best_v = (pw, pr), v
        self.type_pow = best[0]
        self.extra = {EXTRA[0]: best[1]}
        m, cols = self.models["full"]
        sc = pd.Series(m.predict(X[cols]), index=X.index)
        gg = sc.groupby(self.df["artwork_qid"])
        self.extra[EXTRA[1]] = ((sc - gg.transform("min")) / (gg.transform("max") - gg.transform("min") + 1e-9)).to_numpy()

    def orders(self, method, cfg, art, cand, dv):
        if method == "Final model":
            return [self.model_order(cfg, art, cand)]
        if method == "Final, no text similarity":
            return [self.model_order(dict(cfg, a_text=0.0), art, cand)]
        if method in EXTRA:
            return [self.model_order(cfg, art, cand, prior=self.extra[method])]
        if method in TEXT_SWAP:
            return [self.model_order(cfg, art, cand, TEXT_SWAP[method])]
        if method == "Random":
            rng = np.random.default_rng(2026 + int(art.lstrip("Q")) % 100000)
            return [cand[rng.permutation(len(cand))] for _ in range(ftc.N_RANDOM)]
        if method == "Reference: article link order":
            return [cand[np.argsort(dv.loc[cand, "link_pos"].fillna(1e9).to_numpy(), kind="stable")]]
        if method in SCORE_COL:
            s = self.df.loc[cand, SCORE_COL[method]].to_numpy(float)
        elif method == "Popularity: context clicks (tuning half)":
            s = self.ctx_pop[cand] + 1e-6 * np.log1p(self.ix.deg[cand])
        elif method == "Popularity: context type (tuning half)":
            s = self.df.loc[cand, "relation_type"].map(self.type_pop).fillna(self.mu).to_numpy() \
                + 1e-6 * np.log1p(self.ix.deg[cand])
        else:
            key = {"LTR: LambdaMART (LightGBM)": "full", "LTR: LambdaMART, no text features": "notext",
                   "LTR: logistic regression": "logreg"}[method]
            m, cols = self.models[key]
            Xc = self.Xall.loc[cand, cols]
            s = m.predict_proba(Xc)[:, 1] if key == "logreg" else m.predict(Xc)
        return [cand[np.argsort(-s, kind="stable")]]

    def evaluate(self, methods, cfg, test, seed):
        out = []
        for view in VIEWS:
            dv, cands = self.views[view]
            for art, cand in cands.items():
                if art not in test:
                    continue
                for meth in methods:
                    ms = pd.DataFrame([cs.metrics(o, dv) for o in self.orders(meth, cfg, art, cand, dv)]).mean()
                    out.append(dict(seed=seed, view=view, method=meth, artwork_qid=art, n_cands=len(cand), **ms.to_dict()))
        return pd.DataFrame(out)


# ------------------------------------------------------------------ summaries
def main_table(per, methods):
    rows = []
    for view in VIEWS:
        pv = per[per["view"] == view]
        base = pv[pv["method"] == "Final model"].set_index("artwork_qid")
        block = []
        for meth in methods:
            g = pv[pv["method"] == meth].set_index("artwork_qid")
            if g.empty:
                continue
            r = dict(view=view, method=meth, n_artworks=len(g))
            for m in METS:
                r[m], r[m + "_lo"], r[m + "_hi"] = boot(g[m])
                diff = g[m] - base.loc[g.index, m]
                r["d_" + m], r["d_" + m + "_lo"], r["d_" + m + "_hi"] = boot(diff)
            dd = (g["ndcg5"] - base.loc[g.index, "ndcg5"]).dropna()
            r["p_wilcoxon_ndcg5"] = np.nan if meth == "Final model" or (dd == 0).all() else float(wilcoxon(dd).pvalue)
            block.append(r)
        b = pd.DataFrame(block)
        b["p_holm_ndcg5"] = holm(b["p_wilcoxon_ndcg5"].to_numpy())
        rows.append(b)
    return pd.concat(rows, ignore_index=True)


def seed_table(per):
    m = per.groupby(["seed", "view", "method"])["ndcg5"].mean().rename("ndcg5").reset_index()
    f = m[m["method"] == "Final model"].set_index(["seed", "view"])["ndcg5"]
    m["d_ndcg5"] = m["ndcg5"] - m.set_index(["seed", "view"]).index.map(f)
    t = m.groupby(["view", "method"]).agg(ndcg5_mean=("ndcg5", "mean"), ndcg5_sd=("ndcg5", "std"),
                                          ndcg5_min=("ndcg5", "min"), ndcg5_max=("ndcg5", "max"),
                                          d_mean=("d_ndcg5", "mean"), d_sd=("d_ndcg5", "std"),
                                          d_max=("d_ndcg5", "max"), n_seeds=("seed", "nunique")).reset_index()
    return t, m


def ci(r, m):
    return f"{r[m]:.3f} [{r[m + '_lo']:.3f}, {r[m + '_hi']:.3f}]"


def dci(r, m):
    if r["method"] == "Final model":
        return "—"
    lo, hi = r[f"d_{m}_lo"], r[f"d_{m}_hi"]
    star = "*" if (lo > 0 or hi < 0) else ""
    return f"{r['d_' + m]:+.3f} [{lo:+.3f}, {hi:+.3f}]{star}"


def pfmt(p):
    if np.isnan(p):
        return "—"
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def write_report(path, mt, st, cfgs, circ_stats, n_split):
    L = ["# Baselines and circularity checks (held-out clickstream half)", "",
         f"Held-out test half of seed 2026 = the same split as `final_tune_confirm.py` ({n_split}). "
         "All learned parts (final-model tuning, click popularity, learning-to-rank) use the tuning half only. "
         "Model at n = 0. CI = 95% bootstrap over artworks. Δ = paired difference vs the final model on the "
         "same artworks; `*` = its CI excludes 0. p = two-sided Wilcoxon signed-rank on per-artwork NDCG@5, "
         "Holm-adjusted within the view.", ""]
    for title, methods in [("Standard baselines", MAIN), ("Circularity checks", CIRC),
                           ("Closing the gap (diagnostics, not the reported model)", EXTRA)]:
        for view in VIEWS:
            t = mt[(mt["view"] == view) & mt["method"].isin(methods + ["Final model"])]
            t = t.set_index("method").loc[[m for m in (["Final model"] + [x for x in methods if x != "Final model"]) if m in set(t["method"])]].reset_index()
            lab = "COMBINED (pooled clicks, else article-link label)" if view == "COMBINED" else "ALL_ML (real clicks only, 17 languages)"
            L += [f"## {title}: {lab}, {int(t['n_artworks'].max())} test artworks", "",
                  "| Method | NDCG@5 [95% CI] | Δ NDCG@5 vs final [95% CI] | p (Holm) | MAP@5 | Δ MAP@5 | MRR | NDCG@10 | Type entropy |",
                  "|---|---|---|---|---|---|---|---|---|"]
            for _, r in t.iterrows():
                L.append(f"| {r['method']} | {ci(r, 'ndcg5')} | {dci(r, 'ndcg5')} | {pfmt(r['p_holm_ndcg5'])} | "
                         f"{r['map5']:.3f} | {dci(r, 'map5') if r['method'] != 'Final model' else '—'} | {r['mrr']:.3f} | "
                         f"{r['ndcg10']:.3f} | {r['entropy5']:.2f} |")
            L.append("")
    L += [f"## Variance over {st['n_seeds'].max()} tuning/test splits (each re-tuned / re-trained on its own tuning half)", "",
          "| View | Method | NDCG@5 mean ± SD | min – max | Δ vs final mean ± SD | best Δ over seeds |", "|---|---|---|---|---|---|"]
    for view in VIEWS:
        for meth in MAIN + CIRC + EXTRA:
            r = st[(st["view"] == view) & (st["method"] == meth)]
            if r.empty:
                continue
            r = r.iloc[0]
            L.append(f"| {view} | {meth} | {r['ndcg5_mean']:.3f} ± {r['ndcg5_sd']:.3f} | {r['ndcg5_min']:.3f} – {r['ndcg5_max']:.3f} | "
                     + ("—" if meth == "Final model" else f"{r['d_mean']:+.3f} ± {r['d_sd']:.3f}") + " | "
                     + ("—" if meth == "Final model" else f"{r['d_max']:+.3f}") + " |")
    L += ["", "Final-model setting chosen on each tuning half:", "",
          "| Seed | prior | ArtEmis pow | hub beta | u | NDCG@5 (tune) | click type-prior power (diagnostic) |", "|---|---|---|---|---|---|---|"]
    for s, (c, v) in cfgs.items():
        L.append(f"| {s} | {c['prior_col']} | {c['artemis_pow']} | {c['hub_beta']} | {c['u']} | {v:.3f} | {c['type_pow']} |")
    L += ["", "## What S_text uses, and how much the artwork's own article matters", ""] + circ_stats + [""]
    open(path, "w").write("\n".join(L))


# ------------------------------------------------------------------ main
def main(argv=None):
    global TYPES
    ap = argparse.ArgumentParser()
    ap.add_argument("--big", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--prep", default=os.path.join(HERE, "..", "clickstream", "prep"))
    ap.add_argument("--survey-cards", default=os.path.join(HERE, "..", "survey", "six", "survey_cards_30_tr_v2.csv"))
    ap.add_argument("--out", default=os.path.join(HERE, "results", "baselines"))
    ap.add_argument("--labels-cache", default=None)
    ap.add_argument("--text-cache", default=None)
    ap.add_argument("--seeds", type=int, default=len(SEEDS))
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    if os.path.exists(a.survey_cards):
        ftc.SURVEY_ARTS.update(pd.read_csv(a.survey_cards, encoding="utf-8-sig")["artwork_qid"].unique())
    df = ab.load_cards(a.big)
    df, _ = bt.add_text_scores(df, a.prep, a.text_cache)
    TYPES = sorted(df["relation_type"].unique())
    ix = ab.Index(df)
    if a.labels_cache and os.path.exists(a.labels_cache):
        d = pd.read_pickle(a.labels_cache)
    else:
        d = cs.build_labels(df, a.prep)
        if a.labels_cache:
            d.to_pickle(a.labels_cache)
    views = {v: ftc.candidates(d, ix, v) for v in VIEWS}
    run = Run(df, ix, d, views)
    arts = sorted(views["COMBINED"][1])
    per, cfgs = [], {}
    for seed in SEEDS[: a.seeds]:
        t0 = time.time()
        tune, test = split(arts, seed)
        test = set(test) | (set(views["ALL_ML"][1]) - tune - set(arts))
        if seed == 2026:
            n_split = f"{len(tune)} tuning / {len(test & set(arts))} test artworks in COMBINED"
        cfg, v = run.tune(tune)
        cfgs[seed] = (cfg, v)
        run.fit(tune, seed, cfg)
        cfgs[seed] = (dict(cfg, type_pow=run.type_pow), v)
        if seed == SEEDS[0]:
            m, cols = run.models["full"]
            imp = pd.Series(m.booster_.feature_importance("gain"), index=cols)
            (imp / imp.sum()).sort_values(ascending=False).rename("gain_share").to_csv(
                os.path.join(a.out, "lambdamart_feature_importance_seed2026.csv"))
        per.append(run.evaluate(MAIN + CIRC + EXTRA, cfg, test, seed))
        print(f"seed {seed}: tuned {cfg['prior_col']}/{cfg['artemis_pow']}/{cfg['hub_beta']}/u{cfg['u']} "
              f"({v:.3f}), {time.time() - t0:.0f}s", flush=True)
    per = pd.concat(per, ignore_index=True)
    per.to_csv(os.path.join(a.out, "baselines_per_artwork.csv"), index=False)
    mt = main_table(per[per["seed"] == SEEDS[0]], MAIN + CIRC + EXTRA)
    mt.to_csv(os.path.join(a.out, "baselines_main_seed2026.csv"), index=False)
    st, sm = seed_table(per)
    st.to_csv(os.path.join(a.out, "baselines_seed_variance.csv"), index=False)
    sm.to_csv(os.path.join(a.out, "baselines_by_seed.csv"), index=False)
    pd.DataFrame([dict(seed=s, ndcg5_tune=v, **{k: c[k] for k in ["prior_col", "artemis_pow", "hub_beta", "u", "type_pow"]})
                  for s, (c, v) in cfgs.items()]).to_csv(os.path.join(a.out, "baselines_tuned_settings.csv"), index=False)
    # circularity statistics: does the artwork lead name the clicked cards?
    circ = []
    for view in VIEWS:
        dv, cands = views[view]
        rows = np.concatenate(list(cands.values()))
        x = df.loc[rows].assign(rel=dv.loc[rows, "rel"].to_numpy())
        a1 = x.groupby("rel")["card_named_in_lead"].mean()
        circ.append(f"- {view}: the card's name appears in the artwork's 2-sentence lead for {a1.get(True, np.nan):.0%} "
                    f"of clicked/linked candidates and {a1.get(False, np.nan):.0%} of the others "
                    f"({len(rows)} candidates).")
    x = df
    circ.append(f"- Within-artwork Spearman between the stored S_text and S_text rebuilt from the own lead: "
                f"median {x.groupby('artwork_qid').apply(lambda g: g['S_text'].rank().corr(g['S_text_lead'].rank())).median():.2f} "
                "(the rebuild is faithful, so the masked / no-Wikipedia variants change only the artwork text).")
    write_report(os.path.join(a.out, "baselines_report.md"), mt, st, cfgs, circ, n_split)
    print(open(os.path.join(a.out, "baselines_report.md")).read())


if __name__ == "__main__":
    main(sys.argv[1:] if "ipykernel" not in sys.modules else [])
