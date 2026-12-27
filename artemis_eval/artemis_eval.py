# ==============================================================================
# CELL R2 — EVALUATION ON ARTEMIS VIEWER MENTIONS (human check #2, next to the survey)
#
# Standalone. Changes no earlier file. ArtEmis is used ONLY as an evaluation label here; the final model
# does not use it for scoring (ArtEmis type prior dropped after tuning, final_model.py ARTEMIS_POW = 0).
#
# Run:  python artemis_labels.py --big <1,200 CSV> --out results        (labels, once)
#       python artemis_eval.py   --big <1,200 CSV> --out results
#
# Label views (from artemis_labels.py):
#   MENTION        gain = log2(1 + utterances that mention the card), rel = mentioned >= once.
#                  Artworks with >= 1 mentioned card. Main ArtEmis view.
#   MENTION_STRICT same, only artworks whose ArtEmis painting matched strictly (title check).
#   SEMANTIC       gain = max(0, sem_lift) (MiniLM closeness of the viewers' sentences to the card,
#                  above the card's average closeness to any utterance), rel = sem_lift >= REL_LIFT.
#                  Threshold-free, covers every matched artwork; noisier.
# Candidates: every card of the artwork (no Wikipedia-article requirement). >= 3 candidates and
# >= 1 relevant card. Model at n = 0.
# Two variant families, same as the clickstream work:
#   A. final_tune_confirm.variants(FINAL): final model, old model, one change at a time, baselines.
#   B. clickstream_ablation.VARIANTS (cell P): ablation around the OLD model (u = 2).
# Agreement: within-artwork Spearman of the ArtEmis labels with clickstream (COMBINED gain, ALL_ML
# clicks) and with the 88-respondent survey (mean fit score); type-level shares.
# CAVEAT: the old model's type prior w_artemis was built from ArtEmis (context-type salience in the
# same kind of utterances), so the old model and the "+ArtEmis prior" variants are partly fitted to
# this label. A win for them here is expected and is not independent evidence.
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
for _p in (HERE, os.path.join(HERE, "..", "ablation"), os.path.join(HERE, "..", "clickstream"),
           os.path.join(HERE, "..", "final")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import ablation_study as ab  # noqa: E402
import clickstream_ablation as cs  # noqa: E402
import final_tune_confirm as ftc  # noqa: E402
from final_model import FINAL  # noqa: E402

SEED = 2026
N_BOOT = 2000
REL_LIFT = 0.05
VIEWS = ["MENTION", "MENTION_STRICT", "SEMANTIC"]
METS = ["ndcg5", "ndcg3", "ndcg10", "map5", "mrr", "entropy5"]


# ------------------------------------------------------------------ labels -> views
def attach(df, lab, clicks_csv):
    """One frame on the row order of the 1,200 CSV with ArtEmis labels (+ clickstream link_pos for the
    'article link order' reference and for agreement)."""
    d = df.copy()
    lab = lab.set_index("row")
    for c in ["n_utt", "n_alias", "n_sem", "n_mention", "sem_mean", "sem_lift", "match_quality", "painting"]:
        d[c] = lab[c].reindex(d.index)
    d["link_pos"] = np.nan
    if clicks_csv and os.path.exists(clicks_csv):
        ck = pd.read_csv(clicks_csv, usecols=["artwork_qid", "context_qid", "relation_type", "clicks", "clicks_ml",
                                              "gain", "rel", "linked", "link_pos", "art_ok", "ctx_title"],
                         low_memory=False)
        for c in ("linked", "art_ok", "rel"):
            ck[c] = ck[c].astype(str).str.lower().eq("true")
        assert len(ck) == len(d) and (ck["artwork_qid"].values == d["artwork_qid"].values).all()
        d["link_pos"] = ck["link_pos"].values
        d["cs_clicks"], d["cs_clicks_ml"], d["cs_linked"] = ck["clicks"].values, ck["clicks_ml"].values, ck["linked"].values
        cv = cs.view_frame(ck, "COMBINED")
        d["cs_gain_combined"] = cv["gain"].values
    return d


def view_frame(d, view):
    has = d["n_utt"].notna()
    if view.startswith("MENTION"):
        v = d.assign(clicks=np.where(has, d["n_mention"], np.nan), gain=np.log2(1 + d["n_mention"].fillna(0)),
                     rel=d["n_mention"].fillna(0) > 0)
        if view == "MENTION_STRICT":
            v.loc[v["match_quality"] != "strict", "clicks"] = np.nan
        return v
    return d.assign(clicks=np.where(has, d["sem_lift"], np.nan), gain=d["sem_lift"].clip(lower=0).fillna(0),
                    rel=d["sem_lift"].fillna(-1) >= REL_LIFT)


def candidates(d, ix, view):
    dv = view_frame(d, view)
    out = {}
    for art, rows in ix.rows.items():
        cand = rows[dv.loc[rows, "clicks"].notna().to_numpy()]
        if len(cand) >= cs.MIN_CANDS and dv.loc[cand, "rel"].sum() > 0:
            out[art] = cand
    return dv, out


class ArtEmisEvaluator(ftc.Evaluator):
    """final_tune_confirm.Evaluator (same orders, metrics and prior cache) on ArtEmis labels."""
    def __init__(self, df, ix, d):
        self.df, self.ix, self.d = df, ix, d
        self._priors = {}
        self.views = {v: candidates(d, ix, v) for v in VIEWS}


# ------------------------------------------------------------------ variant families
def family_final():
    return {name: cfg for name, cfg in ftc.variants(FINAL).items()}


def family_cellP():
    out = {}
    for name, (grp, o) in cs.VARIANTS.items():
        cfg = {**ab.FULL, **o, "u": cs.U_POP}
        cfg["artemis_pow"] = 1.0 if cfg.get("artemis", True) else 0.0
        if grp == "reference":
            cfg["order"] = "article"
        out[name] = cfg
    return out


def boot(v, seed=SEED):
    v = np.asarray(v, float)
    v = v[~np.isnan(v)]
    if len(v) == 0:
        return np.nan, np.nan, np.nan
    b = np.random.default_rng(seed).choice(v, (N_BOOT, len(v))).mean(1)
    return float(v.mean()), *np.percentile(b, [2.5, 97.5])


def evaluate(ev, family, base_name):
    per = []
    for view in VIEWS:
        for name, cfg in family.items():
            m = ev.per_artwork(cfg, view)
            m["view"], m["variant"] = view, name
            per.append(m)
    per = pd.concat(per, ignore_index=True)
    rows = []
    for view in VIEWS:
        pv = per[per["view"] == view]
        base = pv[pv["variant"] == base_name].set_index("artwork_qid")
        for name in family:
            g = pv[pv["variant"] == name].set_index("artwork_qid")
            r = dict(view=view, variant=name, n_artworks=len(g))
            for mm in METS:
                r[mm], r[mm + "_lo"], r[mm + "_hi"] = boot(g[mm])
                r["d_" + mm], r["d_" + mm + "_lo"], r["d_" + mm + "_hi"] = boot(g[mm] - base.loc[g.index, mm])
            rows.append(r)
    return per, pd.DataFrame(rows)


# ------------------------------------------------------------------ agreement
def spearman_within(d, a_col, b_col, mask=None, min_n=3):
    x = d if mask is None else d[mask]
    out = []
    for art, g in x.groupby("artwork_qid"):
        g = g.dropna(subset=[a_col, b_col])
        if len(g) >= min_n and g[a_col].nunique() > 1 and g[b_col].nunique() > 1:
            out.append(dict(artwork_qid=art, n=len(g), rho=g[a_col].rank().corr(g[b_col].rank())))
    return pd.DataFrame(out)


def agreement(d, survey_csv):
    has = d["n_utt"].notna()
    rows = []
    pairs = [("mention count", "n_mention", "clickstream COMBINED gain", "cs_gain_combined", None),
             ("mention count", "n_mention", "clicks, 17 languages", "cs_clicks_ml", d["cs_clicks_ml"].notna()),
             ("semantic lift", "sem_lift", "clickstream COMBINED gain", "cs_gain_combined", None),
             ("semantic lift", "sem_lift", "clicks, 17 languages", "cs_clicks_ml", d["cs_clicks_ml"].notna())]
    sv = None
    if survey_csv and os.path.exists(survey_csv):
        s = pd.read_csv(survey_csv)[["artwork_qid", "context_qid", "mean_fit_score"]]
        sv = d.reset_index().merge(s, on=["artwork_qid", "context_qid"], how="inner").set_index("index")
        dd = d.join(sv["mean_fit_score"])
        d = dd
        pairs += [("mention count", "n_mention", "survey mean rating", "mean_fit_score", None),
                  ("semantic lift", "sem_lift", "survey mean rating", "mean_fit_score", None),
                  ("clickstream COMBINED gain", "cs_gain_combined", "survey mean rating", "mean_fit_score", has)]
    for an, a, bn, b, extra in pairs:
        mask = has if extra is None else (has & extra)
        t = spearman_within(d, a, b, mask)
        if len(t):
            r, lo, hi = boot(t["rho"])
            rows.append(dict(label_a=an, label_b=bn, n_artworks=len(t), mean_rho=r, lo=lo, hi=hi))
        else:
            rows.append(dict(label_a=an, label_b=bn, n_artworks=0, mean_rho=np.nan, lo=np.nan, hi=np.nan))
    # top-1 agreement: is the most-mentioned card also the most-clicked one?
    return pd.DataFrame(rows), d


def type_table(d):
    x = d[d["n_utt"].notna()]
    t = x.groupby("relation_type").agg(n_cards=("n_mention", "size"), mentions=("n_mention", "sum"),
                                       pct_mentioned=("n_mention", lambda v: (v > 0).mean()),
                                       sem_lift=("sem_lift", "mean"), w_artemis=("w_artemis", "mean"))
    t["mention_share"] = t["mentions"] / t["mentions"].sum()
    t["card_share"] = t["n_cards"] / t["n_cards"].sum()
    t["lift"] = t["mention_share"] / t["card_share"]
    if "cs_clicks" in x:
        y = x[x["cs_clicks"].notna() & x["cs_linked"].astype(bool)]
        cl = y.groupby("relation_type")["cs_clicks"].sum()
        t["click_share"] = (cl / cl.sum()).reindex(t.index)
    return t.sort_values("lift", ascending=False)


# ------------------------------------------------------------------ report
def star(r, m):
    lo, hi = r[f"d_{m}_lo"], r[f"d_{m}_hi"]
    return "*" if not (np.isnan(lo) or lo <= 0 <= hi) else ""


def table(s, view, base):
    t = s[s["view"] == view]
    L = [f"| Variant | NDCG@5 [95% CI] | dNDCG@5 vs {base} | MAP@5 [95% CI] | dMAP@5 | MRR | Type entropy top-5 |",
         "|---|---|---|---|---|---|---|"]
    for _, r in t.iterrows():
        L.append(f"| {r['variant']} | {r['ndcg5']:.3f} [{r['ndcg5_lo']:.3f}, {r['ndcg5_hi']:.3f}] | "
                 f"{r['d_ndcg5']:+.3f}{star(r, 'ndcg5')} | {r['map5']:.3f} [{r['map5_lo']:.3f}, {r['map5_hi']:.3f}] | "
                 f"{r['d_map5']:+.3f}{star(r, 'map5')} | {r['mrr']:.3f} | {r['entropy5']:.2f} |")
    return L, int(t["n_artworks"].max()) if len(t) else 0


def md(t, index=True):
    t = t.reset_index() if index else t
    L = ["| " + " | ".join(map(str, t.columns)) + " |", "|" + "---|" * len(t.columns)]
    for row in t.itertuples(index=False):
        L.append("| " + " | ".join(f"{x:.3f}" if isinstance(x, float) else str(x) for x in row) + " |")
    return "\n".join(L)


def write_report(path, d, m, sA, sB, agr, types):
    has = d["n_utt"].notna()
    n_ment = d[has].groupby("artwork_qid")["n_mention"].apply(lambda v: (v > 0).any()).sum()
    L = ["# ArtEmis viewer mentions as an evaluation label", "",
         "ArtEmis (Contrastive release) holds short sentences in which viewers explain the emotion a painting "
         "gives them. For each artwork of our pool that ArtEmis covers, every candidate card is labelled by how "
         "many of those sentences mention it (label or alias as a whole word, or MiniLM cosine >= 0.55 to the "
         "label/alias). The model is run at n = 0. `*` = 95% bootstrap CI of the paired difference (over "
         "artworks) excludes 0.", "",
         "**Caveat.** The old model's ArtEmis type prior (w_artemis) was estimated from ArtEmis utterances, so "
         "the old model and every variant that keeps that prior are partly fitted to this label. Their advantage "
         "here is expected, not independent evidence. The final model does not use ArtEmis for scoring.", "",
         f"- Artworks matched to an ArtEmis painting: {len(m)} of {d['artwork_qid'].nunique()} "
         f"({(m['match_quality'] == 'strict').sum()} strict title matches); utterances: {int(m['n_utt'].sum())} "
         f"(median {m['n_utt'].median():.0f} per artwork).",
         f"- Cards of matched artworks: {int(has.sum())}; mentioned at least once: {d.loc[has, 'n_mention'].gt(0).mean():.1%}; "
         f"artworks with at least one mentioned card: {n_ment}.", ""]
    titles = {"MENTION": "MENTION (mention counts, main ArtEmis view)",
              "MENTION_STRICT": "MENTION, strict artwork matches only",
              "SEMANTIC": f"SEMANTIC (graded MiniLM lift, relevant if lift >= {REL_LIFT})"}
    L += ["## A. Final model vs old model and one-change variants", ""]
    for view in VIEWS:
        tl, n = table(sA, view, "final")
        L += [f"### {titles[view]}: {n} artworks", ""] + tl + [""]
    L += ["## B. Ablation around the old model (cell P variants, u = 2)", ""]
    for view in VIEWS:
        tl, n = table(sB, view, "full")
        L += [f"### {titles[view]}: {n} artworks", ""] + tl + [""]
    L += ["## C. Agreement between labels (within-artwork Spearman, mean over artworks, 95% CI)", "",
          md(agr, index=False), "",
          "## D. Which context types do viewers mention?", "", md(types), "",
          "mention_share vs card_share -> lift. w_artemis = the old model's ArtEmis type prior. "
          "click_share = share of clickstream clicks on linked cards of the same artworks.", ""]
    open(path, "w").write("\n".join(L))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--big", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--labels", default=os.path.join(HERE, "results", "artemis_labels.csv"))
    ap.add_argument("--match", default=os.path.join(HERE, "results", "artemis_artwork_match.csv"))
    ap.add_argument("--clicks", default=os.path.join(HERE, "..", "clickstream", "results", "clickstream_labels.csv"))
    ap.add_argument("--survey", default=os.path.join(HERE, "..", "ablation", "results_survey", "clean_88",
                                                     "survey_calibration_by_card.csv"))
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    df = ab.load_cards(a.big)
    ix = ab.Index(df)
    d = attach(df, pd.read_csv(a.labels), a.clicks)
    m = pd.read_csv(a.match)
    ev = ArtEmisEvaluator(df, ix, d)
    perA, sA = evaluate(ev, family_final(), "Final model")
    perB, sB = evaluate(ev, family_cellP(), "Full model")
    agr, d2 = agreement(d, a.survey)
    types = type_table(d)
    pd.concat([perA.assign(family="final"), perB.assign(family="cellP")]).to_csv(
        os.path.join(a.out, "artemis_eval_per_artwork.csv"), index=False)
    pd.concat([sA.assign(family="final"), sB.assign(family="cellP")]).to_csv(
        os.path.join(a.out, "artemis_eval_summary.csv"), index=False)
    agr.to_csv(os.path.join(a.out, "artemis_agreement.csv"), index=False)
    types.to_csv(os.path.join(a.out, "artemis_by_type.csv"))
    write_report(os.path.join(a.out, "artemis_eval_report.md"), d, m, sA, sB, agr, types)
    print(open(os.path.join(a.out, "artemis_eval_report.md")).read())


if __name__ == "__main__":
    main(sys.argv[1:] if "ipykernel" not in sys.modules else [])
