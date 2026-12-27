# ==============================================================================
# OVERLOAD CHECK: how much of what Wikipedia readers open is already in the five cards we show?
#
# Run:  python overload_check.py            (reads the current dataset and model v2, writes results/)
# Standalone and read-only for the rest of the project: nothing is tuned here, no other file changes.
#
# Artworks: held-out half (final/split_fixed.csv), real clicks only (view ALL_ML: 17 Wikipedia languages,
#   12 months). Article-link fallback labels are NOT used. Same artworks as the ALL_ML table of
#   final/results/v2/clickstream_v2_report.md.
# Top five: taken from ALL cards of the artwork. (The NDCG tables first remove cards without a Wikipedia
#   article. Here such a card still uses up a place, because it does so on the screen.)
#   "model" = model v2, new user (n = 0, start level 1). "app" = the same without oil paint / canvas / panel,
#   which is what the app shows on the first artwork (tour variety and swipes play no role there yet).
# Numbers
#   click share = clicks on the five cards / clicks on the chosen denominator
#   card share  = clicked cards among the five / all clicked cards of the artwork
#   mean = every artwork counts the same (95% bootstrap CI over artworks); pooled = all clicks in one pot.
# Denominators: own = the artwork's own cards; catalogue = any context in our catalogue, also when it is not
#   a card of this artwork; any = every Wikipedia article opened from the artwork's article.
# ==============================================================================
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
for p in ("final", "ablation", "clickstream"):
    sys.path.insert(0, os.path.join(ROOT, p))
import ablation_study as ab  # noqa: E402
import clickstream_ablation as cs  # noqa: E402
import final_tune_confirm as ftc  # noqa: E402
import final_model_v2 as v2  # noqa: E402

BIG = os.path.join(ROOT, "demo/backend/data/phase1_phase2_clean_1200artworks.csv")
PREP = os.path.join(ROOT, "clickstream/prep")
OUT = os.path.join(HERE, "results")
CACHE = os.environ.get("LABELS_CACHE", "")
K, N_BOOT, SEED = 5, 5000, 2026
NAMES = {"model": "Model v2", "app": "App, first artwork", "random": "Random five",
         "random_app": "Random five (oil paint, canvas, panel hidden)", "links": "Most connected in our graph",
         "links_app": "Most connected (oil paint, canvas, panel hidden)",
         "ctx_clicks": "Most clicked contexts (tuning half)", "type_clicks": "Most clicked card types (tuning half)",
         "best": "Best possible five"}


def outgoing_clicks(d):
    """Per artwork: clicks to any catalogue context, and to any article, with cell P's language rules."""
    ctx, arts = d["context_qid"].unique(), d["artwork_qid"].unique()
    en = json.load(open(os.path.join(PREP, "enwiki_titles.json")))
    ml = json.load(open(os.path.join(PREP, "titles_ml.json")))
    cat, anyc = pd.Series(0.0, arts), pd.Series(0.0, arts)
    ok_en = d.drop_duplicates("artwork_qid").set_index("artwork_qid")["art_ok"].astype(bool)
    for lang in d.attrs["langs"]:
        sub = "clickstream_filtered" if lang == "en" else "clickstream_filtered_ml"
        files = [f for f in sorted(os.listdir(os.path.join(PREP, sub)))
                 if f.endswith(".tsv") and (lang == "en" or f.startswith(lang + "-"))]
        c = pd.concat([pd.read_csv(os.path.join(PREP, sub, f), sep="\t", header=None, quoting=3,
                                   names=["month", "prev", "curr", "type", "n"]) for f in files])
        c = c[c["type"].isin(["link", "other"])]
        if lang == "en":
            get = lambda q: cs.norm_title(en[q]) if isinstance(en.get(q), str) else None  # noqa: E731
        else:
            get = lambda q: ml.get(f"{lang}|{q}")  # noqa: E731
        at = pd.Series({a: get(a) for a in arts})
        if lang == "en":
            at = at[ok_en.reindex(at.index)]
        else:
            at = at[at.notna() & ~at.duplicated(keep=False)]
        titles = {get(q) for q in ctx} - {None}
        tot = c.groupby("prev")["n"].sum()
        tcat = c[c["curr"].isin(titles)].groupby("prev")["n"].sum()
        anyc = anyc.add(at.map(tot).fillna(0), fill_value=0)
        cat = cat.add(at.map(tcat).fillna(0), fill_value=0)
    return cat, anyc


def main():
    os.makedirs(OUT, exist_ok=True)
    df = ab.load_cards(BIG)
    ix = ab.Index(df)
    if CACHE and os.path.exists(CACHE):
        d = pd.read_pickle(CACHE)
    else:
        d = cs.build_labels(df, PREP)
        if CACHE:
            d.to_pickle(CACHE)
    was = pd.read_csv(ftc.FIXED_SPLIT).set_index("artwork_qid")["split"]
    survey = set(pd.read_csv(os.path.join(ROOT, "survey/six/survey_cards_30_tr_v2.csv"),
                             encoding="utf-8-sig")["artwork_qid"])
    ftc.SURVEY_ARTS.update(survey)
    views = {v: ftc.candidates(d, ix, v) for v in ("COMBINED", "ALL_ML")}

    class Ev:                                        # just enough for ftc.split
        pass
    ev = Ev(); ev.views = views
    tune, _ = ftc.split(ev)
    dv, cands = views["ALL_ML"]
    test = [a for a in cands if a not in tune]
    assert not any(was.get(a) == "tune" for a in test)
    print("held-out artworks with real clicks:", len(test))

    prior = v2.final_prior_v2(df, v2.FINAL_V2)
    cfg = v2.FINAL_V2
    clicks = dv["clicks"].fillna(0).to_numpy(float)
    is_artist = (df["relation_type"] == "Artist").to_numpy()
    is_infl = (df["relation_type"] == "CulturalInfluence").to_numpy()
    typ, ctx = df["relation_type"].to_numpy(), df["context_qid"].to_numpy()
    clickable = dv["clicks"].notna().to_numpy()
    # popularity from the tuning half only, real clicks only
    tr = np.concatenate([ix.rows[a] for a in cands if a in tune])
    pc = pd.Series(clicks[tr]).groupby(ctx[tr]).sum()
    share = np.concatenate([clicks[ix.rows[a]] / clicks[ix.rows[a]].sum() for a in cands if a in tune])
    pt = pd.Series(share).groupby(typ[tr]).mean()
    print(pt.sort_values(ascending=False).round(3).to_string())

    cat, anyc = outgoing_clicks(d)

    def top_probs(rows, score, k):
        """P(card is in the top k) with ties broken at random."""
        s = np.asarray(score, float); p = np.zeros(len(rows)); left = min(k, len(rows))
        for v in np.unique(s)[::-1]:
            i = np.flatnonzero(s == v); take = min(left, len(i))
            p[i] = take / len(i); left -= take
            if left == 0:
                break
        return p

    out = []
    for a in test:
        R = ix.rows[a]
        order = ab.recommend_all(ix, a, prior, cfg, ab.lam_of(cfg, 0), cfg["u_default"])
        gen = ix.generic[R]
        app_order = order[~ix.generic[order]]
        for k in range(1, 11):
            sel = {
                "model": np.isin(R, order[:k]).astype(float),
                "app": np.isin(R, app_order[:k]).astype(float),
                "random": np.full(len(R), min(1, k / len(R))),
                "random_app": np.where(gen, 0, min(1, k / max(1, (~gen).sum()))),
                "links": top_probs(R, ix.deg[R], k),
                "links_app": np.where(gen, 0, top_probs(R, np.where(gen, -1, ix.deg[R]), k)),
                "ctx_clicks": top_probs(R, pd.Series(ctx[R]).map(pc).fillna(0), k),
                "type_clicks": top_probs(R, pd.Series(typ[R]).map(pt).fillna(0), k),
                "best": top_probs(R, clicks[R], k),
                # sensitivity: only cards that have a Wikipedia article compete (rule of the NDCG tables)
                "model_clickable": np.isin(R, order[clickable[order]][:k]).astype(float),
                "random_clickable": np.where(clickable[R], min(1, k / clickable[R].sum()), 0),
            }
            for m, p in sel.items():
                for sub, keep in (("all", np.ones(len(R), bool)), ("no_artist", ~is_artist[R])):
                    c = clicks[R] * keep
                    if c.sum() == 0:
                        continue
                    out.append(dict(artwork_qid=a, k=k, method=m, cards=sub, n_cards=len(R),
                                    n_shown_app=int((~gen).sum()), top_clicks=(c * p).sum(), own_clicks=c.sum(),
                                    top_clicked=((c > 0) * p).sum(), n_clicked=int((c > 0).sum()),
                                    cat_clicks=cat[a], any_clicks=anyc[a]))
    per = pd.DataFrame(out)
    per.to_csv(os.path.join(OUT, "overload_per_artwork.csv"), index=False)

    def summ(g):
        g = g.sort_values("artwork_qid")
        r = np.random.default_rng(SEED).integers(0, len(g), (N_BOOT, len(g)))
        res = dict(artworks=len(g))
        pairs = {"click_share": ("top_clicks", "own_clicks"), "card_share": ("top_clicked", "n_clicked")}
        if g["cards"].iloc[0] == "all":
            pairs.update(catalogue_share=("top_clicks", "cat_clicks"), any_share=("top_clicks", "any_clicks"))
        for nm, (x, y) in pairs.items():
            x, y = g[x].to_numpy(float), g[y].to_numpy(float)
            v = x / y
            res[nm] = v.mean(); res[nm + "_lo"], res[nm + "_hi"] = np.percentile(v[r].mean(1), [2.5, 97.5])
            res[nm + "_pooled"] = x.sum() / y.sum()
            res[nm + "_pooled_lo"], res[nm + "_pooled_hi"] = np.percentile(x[r].sum(1) / y[r].sum(1), [2.5, 97.5])
        return pd.Series(res)

    keys = ["k", "cards", "method"]
    s = pd.DataFrame([dict(zip(keys, kk), **summ(g)) for kk, g in per.groupby(keys)])
    s.to_csv(os.path.join(OUT, "overload_summary.csv"), index=False)
    big = per[(per["k"] == K) & (per["n_shown_app"] > K)]
    s2 = pd.DataFrame([dict(zip(keys, kk), **summ(g)) for kk, g in big.groupby(keys)])
    s2.to_csv(os.path.join(OUT, "overload_summary_more_than_5_cards.csv"), index=False)

    R = np.concatenate([ix.rows[a] for a in test])
    t = pd.DataFrame(dict(type=typ[R], clicks=clicks[R], clicked=clicks[R] > 0,
                          top5=np.concatenate([np.isin(ix.rows[a], [x for x in ab.recommend_all(
                              ix, a, prior, cfg, ab.lam_of(cfg, 0), cfg["u_default"]) if not ix.generic[x]][:K])
                              for a in test])))
    t["clicks_top5"] = t["clicks"] * t["top5"]; t["clicked_top5"] = t["clicked"] & t["top5"]
    bt = t.groupby("type").agg(cards=("clicks", "size"), clicked=("clicked", "sum"), clicks=("clicks", "sum"),
                               shown=("top5", "sum"), clicked_shown=("clicked_top5", "sum"), clicks_shown=("clicks_top5", "sum"))
    bt.to_csv(os.path.join(OUT, "overload_by_type.csv"))
    one = per[(per.k == K) & (per.method == "app") & (per.cards == "all")]
    print("cards per artwork", one.n_cards.mean(), "shown-able", one.n_shown_app.mean(), "clicked per artwork",
          one.n_clicked.mean(), "median", one.n_clicked.median(), "with <=5 showable", (one.n_shown_app <= 5).sum())
    print("clicks own/catalogue/any", one.own_clicks.sum(), one.cat_clicks.sum(), one.any_clicks.sum())
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50)
    cols = ["cards", "method", "artworks", "click_share", "click_share_lo", "click_share_hi", "click_share_pooled",
            "card_share", "card_share_lo", "card_share_hi", "card_share_pooled", "catalogue_share",
            "catalogue_share_pooled", "any_share", "any_share_pooled"]
    print(s[s.k == K][cols].round(3).to_string()); print("\n> 5 showable cards\n", s2[cols].round(3).to_string())
    print(bt.to_string())
    print(s[(s.method == "app")][["k", "cards", "click_share", "card_share"]].round(3).to_string())


if __name__ == "__main__":
    main()
