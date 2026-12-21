# ==============================================================================
# CELL Q3 — CONFIRM THE FINAL MODEL ON THE SURVEY (88 clean respondents, 6 artworks x 5 cards)
#
# Run:  python final_survey_confirm.py --responses ../survey/six/responses_clean.csv \
#            --cards ../survey/six/survey_cards_30_tr_v2.csv --big phase1_phase2_clean_1200artworks.csv
#
# Ground truth = the real survey ratings only (nothing simulated). Reuses the reader and metrics of
# survey_ablation.py (cell O) and the session / feedback code of feedback_motifs.py, with the final
# prior from final_model.py. The 6 survey artworks were kept out of the clickstream tuning.
#
#   a) Personalised, n = 0: each respondent's list (start level from the variant's rule) vs their own
#      ratings. NDCG@5, NDCG@3, MAP@3 (rating >= 4), Spearman; paired bootstrap over respondents.
#   b) Start-level rule chosen on half of the respondents, checked on the other half:
#      shifted formula 1 + (formula - 1) / 2 (final), u0 = 1 for everyone, old formula, u0 = 2.
#   c) Group view: one order per artwork vs the mean rating.
#   d) Feedback replay with the final model (design C): ratings of earlier artworks -> feedback events
#      (5 deep_dive, 4 just_right, 3 none, 1-2 need_basics / too_basic / pass), NDCG@5 on artworks 2-6.
# Outputs: survey_final_summary.csv, survey_final_u0_rule.csv, survey_final_group.csv,
#          survey_final_replay.csv, survey_final_report.md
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
for _p in (HERE, os.path.join(HERE, "..", "ablation"), os.path.join(HERE, "..", "feedback")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import ablation_study as ab  # noqa: E402
import survey_ablation as sa  # noqa: E402
import feedback_motifs as fm  # noqa: E402
from final_model import FINAL, OLD, final_prior, u0_from_formula_value  # noqa: E402

SEED = 2026
N_BOOT = 2000
N_RANDOM = 200


def variants():
    F = dict(FINAL)
    return {
        "Final model": F,
        "Final, u0 = 1 for everyone": dict(F, u0_rule="beginner"),
        "Old model": dict(OLD),
        "Final, old onboarding formula": dict(F, u0_rule="formula"),
        "Final, u0 = 2 for everyone": dict(F, u0_rule="beginner", u_default=2.0),
        "Final, rank prior": dict(F, prior_col="rank"),
        "Final, full ArtEmis prior (pow 1)": dict(F, artemis_pow=1.0),
        "Final, old hub dampening (beta 1)": dict(F, hub_beta=1.0),
        "Final, no hub dampening (beta 0)": dict(F, hub_beta=0.0),
        "Final - depth term (prior only)": dict(F, lam_fixed=1.0),
        "Baseline: most-linked (S_deg)": dict(F, order="popularity"),
        "Baseline: random order": dict(F, order="random"),
    }


def boot(v, seed=SEED):
    v = np.asarray(v, float)
    v = v[~np.isnan(v)]
    if len(v) < 2:
        return np.nan, np.nan, np.nan
    b = v[np.random.default_rng(seed).integers(0, len(v), (N_BOOT, len(v)))].mean(1)
    return float(v.mean()), float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))


def personalised(df, ix, cards, people, R, V):
    arts = cards.sort_values("artwork_order")["artwork_qid"].unique()
    rows_of = {a: cards.loc[cards["artwork_qid"] == a, "row"].tolist() for a in arts}
    code_of = dict(zip(cards["row"], cards["card_code"]))
    priors = {}
    out = []
    for name, cfg in V.items():
        key = (cfg["a_text"], cfg["hub_beta"], cfg["artemis_pow"], cfg["hop_era"], cfg["prior_col"])
        prior = priors.setdefault(key, final_prior(df, cfg))
        for _, p in people.iterrows():
            ue = u0_from_formula_value(p["u0"], cfg)
            for art in arts:
                rows = rows_of[art]
                rating = {r: R.at[p["rid"], code_of[r]] for r in rows}
                if any(pd.isna(x) for x in rating.values()):
                    continue
                if cfg["order"] == "random":
                    rng = np.random.default_rng(SEED + int(p["rid"][1:]) * 7 + int(art.lstrip("Q")) % 997)
                    ms = pd.DataFrame([sa.list_metrics(list(rng.permutation(rows)), rating, ix)
                                       for _ in range(N_RANDOM)]).mean().to_dict()
                else:
                    order = sa.order_cards(ix, art, rows, prior, cfg, ab.lam_of(cfg, 0), ue)
                    ms = sa.list_metrics(order, rating, ix)
                out.append(dict(variant=name, rid=p["rid"], artwork_qid=art, u0=ue, **ms))
    return pd.DataFrame(out)


def summarise(per, ref, rids=None):
    if rids is not None:
        per = per[per["rid"].isin(rids)]
    mets = ["ndcg5", "ndcg3", "map3", "spearman"]
    pu = per.groupby(["variant", "rid"], sort=False)[mets].mean().reset_index()
    base = pu[pu["variant"] == ref].set_index("rid")
    rows = []
    for v in pu["variant"].unique():
        d = pu[pu["variant"] == v].set_index("rid")
        r = dict(variant=v, n_respondents=len(d))
        for m in mets:
            r[m], r[m + "_lo"], r[m + "_hi"] = boot(d[m])
            r["d_" + m], r["d_" + m + "_lo"], r["d_" + m + "_hi"] = boot(d[m] - base.loc[d.index, m])
        rows.append(r)
    return pd.DataFrame(rows)


def group(df, ix, cards, R, V):
    mean = R.mean()
    code_of = dict(zip(cards["row"], cards["card_code"]))
    out = []
    for name, cfg in V.items():
        if cfg["order"] == "random":
            continue
        prior = final_prior(df, cfg)
        for art, g in cards.groupby("artwork_qid"):
            rows = g["row"].tolist()
            rating = {r: mean[code_of[r]] for r in rows}
            if cfg["order"] == "popularity":
                order = sorted(rows, key=lambda r: -ix.deg[r])
            else:
                order = sa.order_cards(ix, art, rows, prior, cfg, ab.lam_of(cfg, 0), cfg["u_default"])
            out.append(dict(variant=name, artwork_qid=art, **sa.list_metrics(order, rating, ix, sa.RELEVANT_MIN_GROUP)))
    return pd.DataFrame(out)


def replay(df, cards, R, people):
    """Survey replay through the design-C session, with the final prior (feedback_motifs.py logic)."""
    model = fm.MotifModel(df, cfg={k: FINAL[k] for k in ("hub_beta", "prior_col", "a_text", "hop_era")})
    model.prior = final_prior(df, FINAL)
    base = {k: FINAL[k] for k in ("lam0", "lam_min", "decay", "lam_fixed", "sigma_l", "gamma_div", "max_per_type",
                                  "eta_global", "eta_local", "generic_rule")}
    V = {"Final + feedback (depth + type + motifs)": dict(base),
         "Final, no feedback": dict(base, feedback=False),
         "Final + feedback, no lambda decay": dict(base, lam_fixed=FINAL["lam0"]),
         "Final + feedback, - node motifs": dict(base, motifs=False),
         "Final + feedback, - type taste": dict(base, type_taste=False)}
    arts = cards.sort_values("artwork_order")["artwork_qid"].unique()
    by_art = {a: g for a, g in cards.groupby("artwork_qid")}
    out = []
    for name, over in V.items():
        for i, p in people.reset_index(drop=True).iterrows():
            s = model.session(u0=u0_from_formula_value(p["u0"], FINAL), cfg=over)
            for pos, art in enumerate(arts, 1):
                g = by_art[art]
                ratings = dict(zip(g["row"], R.loc[p["rid"], g["card_code"]].to_numpy(float)))
                order, _ = s.rank(art, candidates=g["row"].to_numpy())
                y = np.array([ratings[r] for r in order]) - 1.0
                ok = ~np.isnan(y)
                out.append(dict(variant=name, rid=p["rid"], position=pos,
                                ndcg=fm.ndcg(y[ok]) if ok.sum() >= 2 else np.nan))
                s.seen.update(int(r) for r in g["row"])
                s._nodes_this_art.update(int(model.node_id[r]) for r in g["row"])
                for r in g["row"]:
                    s.feedback(r, fm.rating_to_event(ratings[r], model.layer[r], model.generic[r]))
                s.next_artwork()
    per = pd.DataFrame(out)
    later = per[per["position"] >= 2].groupby(["variant", "rid"])["ndcg"].mean().unstack(0)
    ref = "Final, no feedback"
    rows = []
    for v in V:
        m, lo, hi = boot(later[v])
        dm, dlo, dhi = boot(later[v] - later[ref])
        rows.append(dict(variant=v, ndcg_art2_6=m, lo=lo, hi=hi, d_vs_no_feedback=dm, d_lo=dlo, d_hi=dhi))
    return pd.DataFrame(rows)


def fmt_row(r, m, ref_star=True):
    s = "*" if not (np.isnan(r[f"d_{m}_lo"]) or r[f"d_{m}_lo"] <= 0 <= r[f"d_{m}_hi"]) else ""
    return f"{r['d_' + m]:+.3f} [{r['d_' + m + '_lo']:+.3f}, {r['d_' + m + '_hi']:+.3f}]{s}"


def write_report(path, people, summ, rule_tbl, chosen_rule, grp, rep):
    L = ["# Final model on the survey (real ratings, 88 clean respondents)", "",
         "The 6 survey artworks were not used for tuning. `*` = 95% bootstrap CI of the paired difference "
         "excludes 0. With 5 cards per list even a random order scores high NDCG@5, so read the differences.", "",
         "## a) Personalised, n = 0 (each respondent's list vs their own ratings)", "",
         "| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | dNDCG@3 | MAP@3 | dMAP@3 | Spearman |",
         "|---|---|---|---|---|---|---|---|"]
    for _, r in summ.iterrows():
        L.append(f"| {r['variant']} | {r['ndcg5']:.3f} [{r['ndcg5_lo']:.3f}, {r['ndcg5_hi']:.3f}] | {fmt_row(r, 'ndcg5')} | "
                 f"{r['ndcg3']:.3f} | {fmt_row(r, 'ndcg3')} | {r['map3']:.3f} | {fmt_row(r, 'map3')} | {r['spearman']:.3f} |")
    L += ["", "## b) Start-level rule: chosen on half of the respondents, checked on the other half", "",
          "| Rule | NDCG@5 tune half | NDCG@5 test half | dNDCG@5 test vs final (shifted) | MAP@3 test half |", "|---|---|---|---|---|"]
    for _, r in rule_tbl.iterrows():
        L.append(f"| {r['variant']} | {r['ndcg5_tune']:.4f} | {r['ndcg5']:.4f} | {fmt_row(r, 'ndcg5')} | {r['map3']:.3f} |")
    L += ["", f"Best rule on the tuning half: **{chosen_rule}**.", "",
          "## c) Group view (one order per artwork vs the mean rating, 6 artworks, no CI)", "",
          "| Variant | NDCG@5 | NDCG@3 | MAP@3 | Spearman |", "|---|---|---|---|---|"]
    for v, g in grp.groupby("variant", sort=False):
        L.append(f"| {v} | {g['ndcg5'].mean():.3f} | {g['ndcg3'].mean():.3f} | {g['map3'].mean():.3f} | {g['spearman'].mean():.3f} |")
    L += ["", "## d) Feedback replay with the final model (artworks 2-6, NDCG@5 on gains rating - 1)", "",
          "| Variant | NDCG@5 [95% CI] | d vs no feedback [95% CI] |", "|---|---|---|"]
    for _, r in rep.iterrows():
        s = "*" if not (np.isnan(r["d_lo"]) or r["d_lo"] <= 0 <= r["d_hi"]) else ""
        L.append(f"| {r['variant']} | {r['ndcg_art2_6']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}] | "
                 f"{r['d_vs_no_feedback']:+.4f} [{r['d_lo']:+.4f}, {r['d_hi']:+.4f}]{s} |")
    L.append("")
    open(path, "w", encoding="utf-8").write("\n".join(L))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--responses", default=os.path.join(HERE, "..", "survey", "six", "responses_clean.csv"))
    ap.add_argument("--cards", default=os.path.join(HERE, "..", "survey", "six", "survey_cards_30_tr_v2.csv"))
    ap.add_argument("--big", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    cards = pd.read_csv(a.cards, encoding="utf-8-sig")
    people, R = sa.read_responses(a.responses, cards)
    df = ab.load_cards(a.big)
    ix = ab.Index(df)
    cards = cards.merge(df[["artwork_qid", "context_qid"]].reset_index().rename(columns={"index": "row"}),
                        on=["artwork_qid", "context_qid"], how="left")
    cards = cards[cards["row"].notna() & cards["card_code"].isin(R.columns)].astype({"row": int})
    V = variants()
    per = personalised(df, ix, cards, people, R, V)
    per.to_csv(os.path.join(a.out, "survey_final_per_list.csv"), index=False)
    ref = "Final model"
    summ = summarise(per, ref)
    summ.to_csv(os.path.join(a.out, "survey_final_summary.csv"), index=False)

    rng = np.random.default_rng(SEED)
    rids = people["rid"].to_numpy().copy()
    rng.shuffle(rids)
    tune_r, test_r = set(rids[: len(rids) // 2]), set(rids[len(rids) // 2:])
    rules = [ref, "Final, u0 = 1 for everyone", "Final, old onboarding formula", "Final, u0 = 2 for everyone"]
    pr = per[per["variant"].isin(rules)]
    t_tune = summarise(pr, ref, tune_r).set_index("variant")
    rule_tbl = summarise(pr, ref, test_r)
    rule_tbl["ndcg5_tune"] = rule_tbl["variant"].map(t_tune["ndcg5"])
    rule_tbl.to_csv(os.path.join(a.out, "survey_final_u0_rule.csv"), index=False)
    chosen = t_tune["ndcg5"].idxmax()

    grp = group(df, ix, cards, R, V)
    grp.to_csv(os.path.join(a.out, "survey_final_group.csv"), index=False)
    rep = replay(df, cards, R, people)
    rep.to_csv(os.path.join(a.out, "survey_final_replay.csv"), index=False)
    write_report(os.path.join(a.out, "survey_final_report.md"), people, summ, rule_tbl, chosen, grp, rep)
    print(open(os.path.join(a.out, "survey_final_report.md"), encoding="utf-8").read())


if __name__ == "__main__":
    main(sys.argv[1:] if "ipykernel" not in sys.modules else [])
