# ==============================================================================
# CELL P — ABLATION ON WIKIPEDIA CLICKSTREAM (real reader behaviour, no simulation)
#
# Ground truth: Wikimedia's English Wikipedia clickstream, 12 months (Dec 2025 - Nov 2026).
# For artwork A and candidate card c: clicks(A -> c) = how many readers of A's article went
# straight to c's article. That is implicit feedback from real readers choosing which context
# they wanted next. Prepare the inputs with clickstream_prep.py first.
#
# Run:  %run clickstream_ablation.py
#   or: python clickstream_ablation.py --big phase1_phase2_clean_1200artworks.csv --prep prep/ --out results/
#
# Labels
#   gain   = log2(1 + clicks)              graded relevance for NDCG
#   rel    = clicks > 0                    binary relevance for MAP / Recall
#   (the clickstream only lists a pair when it had >= 10 clicks in a month, so 0 = "fewer than ~10/month")
# Candidate sets (two views)
#   ALL:    every card of the artwork that has an English Wikipedia article (cards without one cannot
#           be clicked, so they are dropped from the list before scoring).
#   LINKED: only cards whose article is linked from the artwork's article. Readers can only click
#           what is linked, so this is the fair view: every candidate had a chance. (Main result.)
# An artwork counts if it has >= MIN_CANDS candidates and >= 1 clicked candidate in that view.
# Metrics: NDCG@5, NDCG@10, MAP@5, Recall@5, top-5 type entropy. 95% CI and paired difference vs
# the full model by bootstrap over artworks. The model runs at n = 0 with u = 2 (population view):
# clickstream is anonymous, so per-user parts (onboarding, feedback, lambda decay) cannot be judged.
# Reference baselines: most-linked (S_deg), random (mean of 20 shuffles), and "article link order"
# (cards in the order their first link appears in the artwork's article). Article order is NOT a
# system the recommender could use for unseen artworks; it shows how much position bias explains.
# ==============================================================================
import argparse
import json
import os
import re
import sys

import numpy as np
import pandas as pd

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.getcwd()
for p in (HERE, os.path.join(HERE, "..", "ablation")):
    sys.path.insert(0, p)
import ablation_study as ab  # noqa: E402

MIN_CANDS = 3
N_BOOT = 2000
N_RANDOM = 20
SEED = 2026
U_POP = 2.0

VARIANTS = {k: v for k, v in ab.VARIANTS.items() if v[0] in ("full", "prior", "diversity")}
for k in ["- Depth term (prior only)", "- Prior (depth only)", "- Generic-hub rule",
          "Baseline: random", "Baseline: most-linked (S_deg)"]:
    VARIANTS[k] = ab.VARIANTS[k]
VARIANTS["Reference: article link order"] = ("reference", {})
VIEWS = ["COMBINED", "ALL_ML", "ALL", "LINKS", "LINKED", "LINKED_POSADJ"]


# ------------------------------------------------------------------ inputs
def norm_title(t):
    t = str(t).strip().replace(" ", "_")
    return t[:1].upper() + t[1:] if t else t


def wikilinks(text):
    """Article links in order of first appearance -> {normalised title: position}."""
    pos = {}
    for m in re.finditer(r"\[\[([^\]\[|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]", text):
        t = norm_title(m.group(1))
        if ":" in t and t.split(":", 1)[0].lower() in ("file", "image", "category", "wikt", "commons"):
            continue
        pos.setdefault(t, len(pos))
    return pos


def build_labels(df, prep):
    titles = json.load(open(os.path.join(prep, "enwiki_titles.json")))
    redirects = json.load(open(os.path.join(prep, "art_redirects.json")))
    cs = pd.concat([pd.read_csv(os.path.join(prep, "clickstream_filtered", f), sep="\t", header=None,
                                names=["month", "prev", "curr", "type", "n"], quoting=3)
                    for f in sorted(os.listdir(os.path.join(prep, "clickstream_filtered"))) if f.endswith(".tsv")])
    cs = cs[cs["type"].isin(["link", "other"])]
    clicks = cs.groupby(["prev", "curr"])["n"].sum()
    link_clicks = cs[cs["type"] == "link"].groupby(["prev", "curr"])["n"].sum()
    months = cs.groupby(["prev", "curr"])["month"].nunique()

    d = df.copy()
    d["art_title"] = d["artwork_qid"].map(titles).map(lambda t: norm_title(t) if isinstance(t, str) else None)
    d["ctx_title"] = d["context_qid"].map(titles).map(lambda t: norm_title(t) if isinstance(t, str) else None)
    # artworks whose Wikidata link is a redirect (often to the artist's page) are dropped
    bad = {norm_title(t) for t in redirects}
    d["art_ok"] = d["art_title"].notna() & ~d["art_title"].isin(bad)
    # artworks sharing one article (e.g. several versions of a painting) are dropped too
    share = d.drop_duplicates("artwork_qid").groupby("art_title")["artwork_qid"].nunique()
    d.loc[d["art_title"].isin(share[share > 1].index), "art_ok"] = False

    links = {}
    wdir = os.path.join(prep, "wikitext")
    for a, t in d.drop_duplicates("artwork_qid")[["artwork_qid", "art_title"]].itertuples(index=False):
        if not isinstance(t, str):
            continue
        fn = os.path.join(wdir, t.replace("/", "%2F") + ".txt")
        if os.path.exists(fn):
            links[a] = wikilinks(open(fn, encoding="utf-8").read())

    def lab(r):
        if not (r.art_ok and isinstance(r.ctx_title, str)):
            return pd.Series([np.nan, np.nan, np.nan, False, np.nan])
        key = (r.art_title, r.ctx_title)
        c = float(clicks.get(key, 0))
        lp = links.get(r.artwork_qid, {})
        low = {k.lower(): v for k, v in lp.items()}
        p = lp.get(r.ctx_title, low.get(r.ctx_title.lower(), np.nan))
        linked = (not np.isnan(p)) or link_clicks.get(key, 0) > 0
        return pd.Series([c, float(link_clicks.get(key, 0)), float(months.get(key, 0)), bool(linked), p])

    d[["clicks", "clicks_link", "months_seen", "linked", "link_pos"]] = d.apply(lab, axis=1)
    d["gain"] = np.log2(1 + d["clicks"].fillna(0))
    d["rel"] = d["clicks"].fillna(0) > 0
    add_multilingual(d, df, prep)
    # position-adjusted gain (examination model): readers see early links more often, so clicks are
    # divided by the average click share of the link's position bucket (estimated over all artworks)
    out_total = cs.groupby("prev")["n"].sum()
    d["click_share"] = d["clicks"] / d["art_title"].map(out_total)
    d["pos_bucket"] = pd.cut(d["link_pos"], [-1, 0, 2, 5, 10, 20, 50, 1e9],
                             labels=["1st", "2-3", "4-6", "7-11", "12-21", "22-51", "52+"]).astype(str)
    d.loc[d["linked"] & d["link_pos"].isna(), "pos_bucket"] = "unknown"
    lk = d[d["linked"] & d["clicks"].notna()]
    prop = lk.groupby("pos_bucket")["click_share"].mean().fillna(0)
    prop = (prop / prop.max()).clip(lower=0.01)
    d["propensity"] = d["pos_bucket"].map(prop)
    d["gain_adj"] = np.where(d["linked"], np.log2(1 + d["clicks"].fillna(0) / d["propensity"].fillna(1)), d["gain"])
    d.attrs["propensity"] = prop
    return d


def add_multilingual(d, df, prep):
    """clicks_ml = clicks pooled over English + the other Wikipedia languages in prep/.
    A card is a candidate if the artwork and the card have an article in at least one common language.
    In each language, artworks that share one article are skipped."""
    tfile, cdir = os.path.join(prep, "titles_ml.json"), os.path.join(prep, "clickstream_filtered_ml")
    d["clicks_ml"] = d["clicks"]
    if not (os.path.exists(tfile) and os.path.isdir(cdir)):
        return
    tml = json.load(open(tfile))
    langs = sorted({k.split("|")[0] for k in tml})
    total = d["clicks"].fillna(0).to_numpy(float).copy()
    avail = d["clicks"].notna().to_numpy().copy()
    for lang in langs:
        files = [f for f in sorted(os.listdir(cdir)) if f.startswith(lang + "-") and f.endswith(".tsv")]
        if not files:
            continue
        cs = pd.concat([pd.read_csv(os.path.join(cdir, f), sep="\t", header=None, quoting=3,
                                    names=["month", "prev", "curr", "type", "n"]) for f in files])
        cs = cs[cs["type"].isin(["link", "other"])]
        clicks = cs.groupby(["prev", "curr"])["n"].sum()
        at = d["artwork_qid"].map(lambda q: tml.get(f"{lang}|{q}"))
        ct = d["context_qid"].map(lambda q: tml.get(f"{lang}|{q}"))
        share = d.drop_duplicates("artwork_qid").assign(t=at).groupby("t")["artwork_qid"].nunique()
        ok = at.notna() & ct.notna() & ~at.isin(share[share > 1].index)
        c = pd.Series([clicks.get((a, b), 0) for a, b in zip(at, ct)], index=d.index).where(ok, 0)
        total += c.to_numpy(float)
        avail |= ok.to_numpy()
        d[f"clicks_{lang}"] = c.where(ok)
    d["clicks_ml"] = np.where(avail, total, np.nan)
    d.attrs["langs"] = ["en"] + langs


# ------------------------------------------------------------------ metrics
def ndcg(g_order, g_all, k):
    disc = 1 / np.log2(np.arange(2, k + 2))
    top = np.asarray(g_order[:k]); ideal = np.sort(g_all)[::-1][:k]
    idcg = (ideal * disc[:len(ideal)]).sum()
    return (top * disc[:len(top)]).sum() / idcg if idcg > 0 else np.nan


def ap_at(rel_order, k, n_rel):
    rel = np.asarray(rel_order[:k], float)
    if n_rel == 0:
        return np.nan
    prec = np.cumsum(rel) / np.arange(1, len(rel) + 1)
    return (prec * rel).sum() / min(n_rel, k)


def entropy(types):
    _, c = np.unique(types, return_counts=True)
    p = c / c.sum()
    return float(-(p * np.log2(p)).sum())


def metrics(order_rows, d):
    g, r, t = d["gain"].to_numpy(), d["rel"].to_numpy(), d["relation_type"].to_numpy()
    go, ro = g[order_rows], r[order_rows]
    allg = g[order_rows]
    n_rel = int(ro.sum())
    first = np.flatnonzero(ro)
    return dict(ndcg3=ndcg(go, allg, 3), ndcg5=ndcg(go, allg, 5), ndcg10=ndcg(go, allg, 10),
                map5=ap_at(ro, 5, n_rel), mrr=1 / (first[0] + 1) if len(first) else np.nan,
                entropy5=entropy(t[order_rows][:5]))


def boot(v, seed=SEED):
    v = np.asarray(v, float); v = v[~np.isnan(v)]
    if len(v) == 0:
        return np.nan, np.nan, np.nan
    rng = np.random.default_rng(seed)
    b = rng.choice(v, (N_BOOT, len(v))).mean(1)
    return v.mean(), *np.percentile(b, [2.5, 97.5])


# ------------------------------------------------------------------ ablation
def view_frame(d, view):
    """Labels for one view: `clicks` (NaN = not a candidate), `gain` (NDCG) and `rel` (MAP/MRR)."""
    if view in ("ALL", "LINKED"):
        return d
    if view == "LINKED_POSADJ":
        return d.assign(gain=d["gain_adj"])
    ml = d.assign(clicks=d["clicks_ml"], gain=np.log2(1 + d["clicks_ml"].fillna(0)), rel=d["clicks_ml"].fillna(0) > 0)
    if view == "ALL_ML":
        return ml
    # LINKS (silver label): cards the artwork's English article links, earlier links count more
    cand = d["art_ok"].astype(bool) & d["ctx_title"].notna()
    lk = d.assign(clicks=np.where(cand, 0.0, np.nan),
                  gain=np.where(d["linked"], 1 / np.log2(2 + d["link_pos"].fillna(10)), 0.0),
                  rel=d["linked"].astype(bool))
    if view == "LINKS":
        return lk
    # COMBINED: pooled clicks where the artwork has any, otherwise the link label
    has_click = ml["rel"].groupby(d["artwork_qid"]).transform("any")
    return ml.where(has_click, lk)


def run(d, ix, view):
    d = view_frame(d, view)
    cfgs = {v: {**ab.FULL, **o} for v, (_, o) in VARIANTS.items()}
    priors = {v: ab.prior_scores(ix.df, c) for v, c in cfgs.items()}
    rows_out = []
    for art, rows in ix.rows.items():
        sub = d.loc[rows]
        keep = sub["clicks"].notna() & (sub["linked"] if view.startswith("LINKED") else True)
        cand = rows[keep.to_numpy()]
        if len(cand) < MIN_CANDS or d.loc[cand, "rel"].sum() == 0:
            continue
        cset = set(cand.tolist())
        for v, (grp, _) in VARIANTS.items():
            cfg = cfgs[v]
            if v == "Reference: article link order":
                lp = d.loc[cand, "link_pos"].fillna(1e9).to_numpy()
                orders = [cand[np.argsort(lp, kind="stable")]]
            elif v == "Baseline: random":
                rng = np.random.default_rng(SEED + hash(art) % 1000)
                orders = [cand[rng.permutation(len(cand))] for _ in range(N_RANDOM)]
            else:
                full = ab.recommend_all(ix, art, priors[v], cfg, ab.lam_of(cfg, 0), U_POP)
                orders = [np.array([x for x in full if x in cset])]
            ms = pd.DataFrame([metrics(o, d) for o in orders]).mean()
            rows_out.append(dict(view=view, variant=v, group=grp, artwork_qid=art, n_cands=len(cand),
                                 n_clicked=int(d.loc[cand, "rel"].sum()), **ms.to_dict()))
    return pd.DataFrame(rows_out)


def u_sweep(d, ix, us=(1.0, 1.5, 2.0, 2.5, 3.0)):
    """Full model at different population reader levels u (which depth fits Wikipedia readers?)."""
    prior = ab.prior_scores(ix.df, ab.FULL)
    out = []
    for view in ["COMBINED", "ALL_ML", "ALL", "LINKED"]:
        dv = view_frame(d, view)
        for u in us:
            vals = []
            for art, rows in ix.rows.items():
                sub = dv.loc[rows]
                keep = sub["clicks"].notna() & (sub["linked"] if view == "LINKED" else True)
                cand = rows[keep.to_numpy()]
                if len(cand) < MIN_CANDS or dv.loc[cand, "rel"].sum() == 0:
                    continue
                cset = set(cand.tolist())
                full = ab.recommend_all(ix, art, prior, ab.FULL, ab.lam_of(ab.FULL, 0), u)
                vals.append(metrics(np.array([x for x in full if x in cset]), dv))
            m = pd.DataFrame(vals)
            r = dict(view=view, u=u, n_artworks=len(m))
            for k in ["ndcg5", "map5"]:
                r[k], r[k + "_lo"], r[k + "_hi"] = boot(m[k])
            out.append(r)
    return pd.DataFrame(out)


def summarise(per):
    out = []
    mets = ["ndcg3", "ndcg5", "ndcg10", "map5", "mrr", "entropy5"]
    for view, pv in per.groupby("view"):
        base = pv[pv["variant"] == "Full model"].set_index("artwork_qid")
        for v, g in pv.groupby("variant", sort=False):
            g = g.set_index("artwork_qid")
            row = dict(view=view, variant=v, group=VARIANTS[v][0], n_artworks=len(g))
            for m in mets:
                row[m], row[m + "_lo"], row[m + "_hi"] = boot(g[m])
                diff = (g[m] - base.loc[g.index, m]).to_numpy()
                row["d_" + m], row["d_" + m + "_lo"], row["d_" + m + "_hi"] = boot(diff)
            out.append(row)
    s = pd.DataFrame(out)
    order = {v: i for i, v in enumerate(VARIANTS)}
    return s.sort_values(["view", "variant"], key=lambda c: c.map(order) if c.name == "variant" else c)


def type_table(d):
    """Share of clicks per context type vs the share of candidates and the ArtEmis prior."""
    x = d[d["clicks"].notna() & d["linked"]]
    t = x.groupby("relation_type").agg(n_cards=("clicks", "size"), clicks=("clicks", "sum"),
                                         pct_clicked=("rel", "mean"), w_artemis=("w_artemis", "mean"))
    t["click_share"] = t["clicks"] / t["clicks"].sum()
    t["card_share"] = t["n_cards"] / t["n_cards"].sum()
    t["clicks_per_card"] = t["clicks"] / t["n_cards"]
    t["lift"] = t["click_share"] / t["card_share"]
    return t.sort_values("lift", ascending=False)


def layer_table(d):
    x = d[d["clicks"].notna() & d["linked"]]
    return x.groupby("layer").agg(n_cards=("clicks", "size"), pct_clicked=("rel", "mean"),
                                  median_clicks=("clicks", "median"), mean_gain=("gain", "mean"))


def survey_check(d, survey_cards):
    """Do the 107-person survey ratings agree with what readers click?"""
    if not survey_cards or not os.path.exists(survey_cards):
        return None
    s = pd.read_csv(survey_cards)
    m = s.merge(d[["artwork_qid", "context_qid", "clicks", "linked", "gain"]],
                on=["artwork_qid", "context_qid"], how="left").drop_duplicates(["artwork_qid", "context_qid"])
    rows = []
    for a, g in m.groupby("artwork_qid"):
        g = g.dropna(subset=["clicks", "mean_fit_score"])
        if len(g) >= 3 and g["clicks"].nunique() > 1:
            rows.append(dict(artwork_qid=a, n=len(g),
                             spearman=g["mean_fit_score"].rank().corr(g["clicks"].rank())))
    return m, pd.DataFrame(rows)


def md_table(t, index=True):
    t = t.reset_index() if index else t
    cols = [str(c) for c in t.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in t.itertuples(index=False):
        out.append("| " + " | ".join(f"{x:.3f}" if isinstance(x, float) else str(x) for x in row) + " |")
    return "\n".join(out)


def fmt(r, m, d=3):
    return f"{r[m]:.{d}f} [{r[m + '_lo']:.{d}f}, {r[m + '_hi']:.{d}f}]"


def fmtd(r, m):
    lo, hi = r["d_" + m + "_lo"], r["d_" + m + "_hi"]
    star = "*" if (lo > 0 or hi < 0) else ""
    return f"{r['d_' + m]:+.3f}{star}"


def write_report(path, d, summ, types, layers, surv, survey_summary):
    L = ["# Ablation on Wikipedia clickstream labels", "",
         "Ground truth: Wikipedia clickstream, Dec 2025 - Nov 2026 (12 monthly files per language). "
         "Relevance of a card = log2(1 + clicks from the artwork's article to the card's article). "
         "Artworks whose articles get too little traffic (the clickstream drops pairs under 10 clicks a month) "
         "fall back to a silver label: the cards the English article links, earlier links counting more. "
         "Article link order matches the clicks closely (see the reference row of the click views), which is why "
         "it is a reasonable stand-in. Model run at n = 0, u = 2. `*` = 95% bootstrap CI of the paired "
         "difference excludes 0. Main table: COMBINED.", ""]
    n_art = d.loc[d["art_ok"], "artwork_qid"].nunique()
    L += [f"- Artworks with a usable English article: {n_art} of {d['artwork_qid'].nunique()}",
          f"- Cards with an English article: {d['clicks'].notna().mean():.0%}; linked from the artwork's "
          f"article: {d['linked'].mean():.0%}; clicked (>=10 in some month): {d['rel'].mean():.0%}",
          f"- Languages pooled in ALL_ML: {', '.join(d.attrs.get('langs', ['en']))}", ""]
    titles = {"COMBINED": "COMBINED: pooled clicks where an artwork has them, else the article-link label (widest coverage)",
              "LINKS": "LINKS: silver label from the English article (linked cards, earlier link = more relevant)",
              "ALL_ML": "ALL candidates, clicks pooled over " + str(len(d.attrs.get("langs", ["en"]))) +
                        " Wikipedia languages (main ranking test)",
              "ALL": "ALL candidates, English Wikipedia only",
              "LINKED": "LINKED candidates only (every card was clickable)",
              "LINKED_POSADJ": "LINKED, position-adjusted clicks (corrects for early links being seen more)"}
    for view in VIEWS:
        s = summ[summ["view"] == view]
        if s.empty:
            continue
        n = int(s["n_artworks"].iloc[0])
        L += [f"## {titles[view]}: {n} artworks", "",
              "| Variant | NDCG@5 | dNDCG@5 | NDCG@3 | dNDCG@3 | NDCG@10 | MAP@5 | dMAP@5 | MRR | Type entropy top-5 |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for _, r in s.iterrows():
            L.append(f"| {r['variant']} | {fmt(r, 'ndcg5')} | {fmtd(r, 'ndcg5')} | {r['ndcg3']:.3f} | "
                     f"{fmtd(r, 'ndcg3')} | {r['ndcg10']:.3f} | {r['map5']:.3f} | {fmtd(r, 'map5')} | "
                     f"{r['mrr']:.3f} | {r['entropy5']:.2f} |")
        L.append("")
    L += ["Position propensity used for LINKED_POSADJ (relative click share by link position):", "",
          md_table(d.attrs["propensity"].rename("propensity").to_frame()), ""]
    L += ["## Which context types do readers click? (linked cards)", "", md_table(types), "",
          "lift = click share / card share. w_artemis = the ArtEmis type prior the model uses.", "",
          "## Clicks by depth layer (linked cards)", "", md_table(layers), "",
          "Full model at different reader levels u (n = 0):", "", md_table(layers.attrs["sweep"], index=False), ""]
    if survey_summary is not None and len(survey_summary):
        L += ["## Survey vs clickstream (30 survey cards)", "",
              f"Mean within-artwork Spearman(mean survey rating, clicks): {survey_summary['spearman'].mean():.2f} "
              f"over {len(survey_summary)} artworks.", "", md_table(survey_summary, index=False), ""]
    open(path, "w").write("\n".join(L))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--big", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--prep", default=os.path.join(HERE, "prep"))
    ap.add_argument("--survey-cards", default=os.path.join(HERE, "..", "survey", "six", "survey_cards_30_tr_v2.csv"))
    ap.add_argument("--survey-calibration", default=os.path.join(HERE, "..", "ablation", "results_survey",
                                                                  "clean_88", "survey_calibration_by_card.csv"))
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    df = ab.load_cards(a.big)
    ix = ab.Index(df)
    d = build_labels(df, a.prep)
    d.drop(columns=["summary_card"], errors="ignore").to_csv(os.path.join(a.out, "clickstream_labels.csv"), index=False)
    per = pd.concat([run(d, ix, v) for v in VIEWS])
    per.to_csv(os.path.join(a.out, "clickstream_ablation_per_artwork.csv"), index=False)
    summ = summarise(per)
    summ.to_csv(os.path.join(a.out, "clickstream_ablation_summary.csv"), index=False)
    types, layers = type_table(d), layer_table(d)
    sweep = u_sweep(d, ix)
    sweep.to_csv(os.path.join(a.out, "clickstream_u_sweep.csv"), index=False)
    layers.attrs["sweep"] = sweep
    types.to_csv(os.path.join(a.out, "clickstream_by_type.csv"))
    sv = survey_check(d, a.survey_calibration)
    if sv is not None:
        sv[0].to_csv(os.path.join(a.out, "survey_vs_clicks_cards.csv"), index=False)
    write_report(os.path.join(a.out, "clickstream_report.md"), d, summ, types, layers,
                 *(sv if sv is not None else (None, None)))
    print(open(os.path.join(a.out, "clickstream_report.md")).read())


if __name__ == "__main__":
    main(sys.argv[1:] if "ipykernel" not in sys.modules else [])
