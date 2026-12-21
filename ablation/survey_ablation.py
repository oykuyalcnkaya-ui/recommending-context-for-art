# ==============================================================================
# CELL O — SURVEY -> ALPHA -> ABLATION ON REAL RATINGS (6 artworks x 5 cards)
#
# Ground truth = the survey ratings only. Nothing is simulated.
#
# Put these files next to the notebook:
#   responses.csv                         Google Sheet of responses -> File -> Download -> CSV
#   survey_cards_30_tr_v2.csv             the 30 survey cards (card_code -> artwork, context)
#   phase1_phase2_clean_1200artworks.csv  your 1,200 CSV (after cell J)
#   ablation_study.py                     (this cell reuses its recommender and switches)
# Run:  %run survey_ablation.py
#   or: python survey_ablation.py --responses responses.csv --cards survey_cards_30_tr_v2.csv \
#                                 --big phase1_phase2_clean_1200artworks.csv
#
# Steps
#   1. Read the form export: card columns by their [Cxx] code, S1-S3 -> u0 per respondent.
#   2. Krippendorff's alpha (ordinal), 95% CI by resampling cards, and alpha per u0 level.
#   3. Ablation. Every variant scores all of an artwork's cards in the 1,200 CSV (so prior ranks are
#      the real ones), then orders the 5 rated cards. Two views:
#      a) Personalised (main result): each respondent gets the list for their own u0 (n = 0),
#         and it is compared with THEIR OWN ratings. This is the "does u0 help" check:
#         "- Onboarding (u0 = 2)" uses the same u0 for everyone.
#      b) Group: one order per artwork, compared with the MEAN rating (for the prior switches).
#      Metrics: NDCG@5, NDCG@3, MAP@3 (relevant = rating >= RELEVANT_MIN), Spearman, type entropy of
#      the top 3. 95% CIs and paired differences vs the full model by bootstrap over respondents.
#   4. Feedback replay (OFF until the feedback design is decided): set FEEDBACK_REPLAY to a
#      function rating -> feedback label. Each respondent then sees the artworks in form order;
#      their ratings of earlier artworks update u_global / delta_m / n before the next artwork is ranked.
#
# Limit: the ablation can only re-order the 5 surveyed cards per artwork. It shows which parts put
# the better-rated cards on top; it cannot judge cards that were not in the survey.
# ==============================================================================
import argparse
import os
import re
import sys

import numpy as np
import pandas as pd

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.getcwd()
sys.path.insert(0, HERE)
import ablation_study as ab  # noqa: E402

RELEVANT_MIN = 4             # a rating of 4 or 5 counts as "useful" for MAP (per respondent)
RELEVANT_MIN_GROUP = 3.5     # same for the mean rating in the group view
N_BOOT = 2000
SEED = 2026
CORRECT_MOVEMENT = "İzlenimcilik"
LEVELS = [("novice", 0.99, 1.67), ("intermediate", 1.67, 2.33), ("advanced", 2.33, 3.01)]

# Variants used here: everything from ablation_study.py except the simulation baselines
VARIANTS = {k: v for k, v in ab.VARIANTS.items() if v[0] != "baseline"}
VARIANTS["Baseline: most-linked (S_deg)"] = ab.VARIANTS["Baseline: most-linked (S_deg)"]
# these only differ from the full model once feedback is replayed (n > 0)
REPLAY_ONLY = ["- Feedback updates", "- Per-movement offset", "- Global update", "- lambda decay (fixed 0.70)"]
GROUP_VARIANTS = [k for k, (g, _) in VARIANTS.items() if g in ("full", "prior")] + ["- Depth term (prior only)"]


# ------------------------------------------------------------------ feedback replay (pluggable)
def example_rating_to_feedback(rating, card):
    """ONE POSSIBLE mapping, not decided. Return None to skip a card.
    Low rating on a deep card = too hard; low rating on a basic card = too easy."""
    if rating >= 4:
        return "just_right"
    if rating <= 2:
        return "need_basics" if card["layer"] == 3 else ("too_basic" if card["layer"] == 1 else "pass")
    return None


FEEDBACK_REPLAY = None   # e.g. example_rating_to_feedback, or the function from the feedback thread


def apply_feedback(user, card, fb, movement, cfg):
    """Same update as cell H's update_user, with the variant's learning rates."""
    L, ue = int(card["layer"]), float(np.clip(user["u_global"] + user["delta"].get(movement, 0.0), 1, 3))
    step = {"need_basics": -1.0, "too_basic": 1.0, "just_right": 0.5 * (L - ue), "deep_dive": 0.5 * (L - ue),
            "pass": -0.5 if L == 3 else (0.5 if L == 1 else 0.0)}[fb]
    user["delta"][movement] = user["delta"].get(movement, 0.0) + cfg["eta_local"] * step
    user["u_global"] = float(np.clip(user["u_global"] + cfg["eta_global"] * step, 1, 3))
    user["n"] += 1


# ------------------------------------------------------------------ 1. read the form export
def find_col(cols, n):
    """S1 / S2 / S3 column: 'S1. ...' (Google Forms) or 'S1_...' (template)."""
    hits = [c for c in cols if re.match(rf"\s*[SQ]{n}[._\s]", str(c))]
    return hits[0] if hits else None


def read_responses(path, cards):
    resp = pd.read_csv(path, encoding="utf-8-sig")
    resp = resp.dropna(how="all")
    code_col = {}
    for col in resp.columns:
        m = re.search(r"\[(C\d{2})\]", str(col))
        if m:
            code_col[m.group(1)] = col
    codes = [c for c in cards["card_code"] if c in code_col]
    missing = sorted(set(cards["card_code"]) - set(codes))
    R = resp[[code_col[c] for c in codes]].apply(pd.to_numeric, errors="coerce")
    R.columns = codes
    keep = R.notna().any(axis=1)
    resp, R = resp[keep].reset_index(drop=True), R[keep].reset_index(drop=True)

    def first_digit(col):
        return resp[col].astype(str).str.extract(r"^\s*(\d)")[0].astype(float) if col else pd.Series(np.nan, index=resp.index)

    q1, q3 = first_digit(find_col(resp.columns, 1)), first_digit(find_col(resp.columns, 2 + 1))
    c2 = find_col(resp.columns, 2)
    q2 = resp[c2].astype(str).str.strip().str.startswith(CORRECT_MOVEMENT).astype(int) if c2 else 0
    u0 = np.clip(0.45 * q1 + 0.25 * (1 + 2 * q2) + 0.30 * q3, 1, 3)
    people = pd.DataFrame({"rid": [f"R{i + 1:02d}" for i in range(len(resp))], "q1": q1, "q2": q2, "q3": q3, "u0": u0})
    people["level"] = pd.cut(people["u0"], [l for _, l, _ in LEVELS] + [LEVELS[-1][2]], labels=[n for n, _, _ in LEVELS])
    print(f"1. {len(resp)} respondents, {len(codes)} of {len(cards)} card columns found"
          + (f", MISSING: {missing}" if missing else ""))
    if people["u0"].isna().any():
        print(f"   {people['u0'].isna().sum()} respondents have no S1/S3 answer: they get u0 = 2.")
        people["u0"] = people["u0"].fillna(2.0)
    print(f"   By u0 level: {people['level'].value_counts().sort_index().to_dict()} | quiz correct: {np.mean(q2):.0%}")
    R.index = people["rid"]
    return people, R


# ------------------------------------------------------------------ 2. alpha
def kalpha(M):
    import krippendorff
    M = M[~np.all(np.isnan(M), axis=1)]
    if M.shape[0] < 2 or np.unique(M[~np.isnan(M)]).size < 2:
        return np.nan
    return float(krippendorff.alpha(reliability_data=M, level_of_measurement="ordinal"))


def alpha_report(R, people):
    M = R.to_numpy(float)
    a = kalpha(M)
    rng = np.random.default_rng(SEED)
    boots = [kalpha(M[:, rng.integers(0, M.shape[1], M.shape[1])]) for _ in range(1000)]
    lo, hi = np.nanpercentile(boots, [2.5, 97.5])
    rows = [dict(group="all", n_raters=M.shape[0], alpha=a, ci_low=lo, ci_high=hi)]
    for lv, _, _ in LEVELS:
        mask = (people["level"] == lv).to_numpy()
        rows.append(dict(group=lv, n_raters=int(mask.sum()), alpha=kalpha(M[mask]) if mask.sum() >= 2 else np.nan,
                         ci_low=np.nan, ci_high=np.nan))
    out = pd.DataFrame(rows)
    print(f"2. Krippendorff's alpha (ordinal): {a:.3f} [{lo:.3f}, {hi:.3f}]  "
          "(>= 0.80 reliable, 0.667-0.80 tentative, < 0.667 low agreement)")
    return out


# ------------------------------------------------------------------ 3. ablation
def ndcg(gains_in_order, k):
    g = np.asarray(gains_in_order, float)
    disc = 1 / np.log2(np.arange(2, len(g) + 2))
    ideal = (np.sort(g)[::-1] * disc)[:k].sum()
    return (g * disc)[:k].sum() / ideal if ideal > 0 else np.nan


def ap_at(rel_in_order, k):
    rel = np.asarray(rel_in_order, bool)
    n_rel = rel.sum()
    if n_rel == 0:
        return np.nan
    hits = np.flatnonzero(rel[:k]) + 1
    return (np.arange(1, len(hits) + 1) / hits).sum() / min(k, n_rel)


def spearman(a, b):
    a, b = pd.Series(a).rank(), pd.Series(b).rank()
    return float(a.corr(b)) if a.nunique() > 1 and b.nunique() > 1 else np.nan


def order_cards(ix, art, rated_rows, prior, cfg, lam, ue):
    """Rank ALL of the artwork's cards with the variant, then keep the rated ones in that order."""
    full_order = ab.recommend_all(ix, art, prior, cfg, lam, ue)
    pos = {r: i for i, r in enumerate(full_order)}
    return sorted(rated_rows, key=lambda r: pos.get(r, 1e9))


def list_metrics(order, rating_of, ix, rel_min=RELEVANT_MIN):
    y = [rating_of[r] for r in order]
    types = ix.type_id[order[:3]]
    _, c = np.unique(types, return_counts=True)
    p = c / c.sum()
    return dict(ndcg5=ndcg(y, 5), ndcg3=ndcg(y, 3), map3=ap_at(np.array(y) >= rel_min, 3),
                spearman=spearman(-np.arange(len(order)), y), entropy3=float(-(p * np.log2(p)).sum()))


def run_ablation(df, ix, cards, people, R, cfgs, priors):
    cards = cards.merge(df[["artwork_qid", "context_qid"]].reset_index().rename(columns={"index": "row"}),
                        on=["artwork_qid", "context_qid"], how="left")
    lost = cards["row"].isna().sum()
    if lost:
        print(f"   {lost} survey cards are not in the 1,200 CSV and are left out: "
              f"{cards.loc[cards['row'].isna(), 'card_code'].tolist()}")
    cards = cards[cards["row"].notna()].astype({"row": int})
    cards = cards[cards["card_code"].isin(R.columns)]
    if "artwork_order" in cards:
        arts = cards.sort_values("artwork_order")["artwork_qid"].unique()
    else:
        arts = cards["artwork_qid"].unique()
    code_of_row = dict(zip(cards["row"], cards["card_code"]))
    rows_of_art = {a: cards.loc[cards["artwork_qid"] == a, "row"].tolist() for a in arts}

    # a) personalised: each respondent, own u0 (and optional feedback replay), own ratings
    per = []
    for v, cfg in cfgs.items():
        for _, p in people.iterrows():
            user = {"u_global": float(p["u0"]) if cfg["onboarding"] else 2.0, "delta": {}, "n": 0}
            for art in arts:
                rows = rows_of_art[art]
                rating_of = {r: R.at[p["rid"], code_of_row[r]] for r in rows}
                if any(pd.isna(x) for x in rating_of.values()):
                    continue
                m = ix.art_mov[art]
                ue = float(np.clip(user["u_global"] + user["delta"].get(m, 0.0), 1, 3))
                order = order_cards(ix, art, rows, priors[v], cfg, ab.lam_of(cfg, user["n"]), ue)
                per.append(dict(variant=v, rid=p["rid"], level=p["level"], artwork_qid=art, n=user["n"],
                                **list_metrics(order, rating_of, ix)))
                if FEEDBACK_REPLAY is not None:
                    for r in rows:
                        card = {"layer": ix.layer[r]}
                        fb = FEEDBACK_REPLAY(rating_of[r], card)
                        if fb:
                            apply_feedback(user, card, fb, m, cfg)
    per = pd.DataFrame(per)

    # b) group: one order per artwork (user at u0 = 2, n = 0) vs the mean rating
    mean_rating = R.mean()
    grp = []
    for v in GROUP_VARIANTS:
        cfg = cfgs[v]
        for art in arts:
            rows = rows_of_art[art]
            rating_of = {r: mean_rating[code_of_row[r]] for r in rows}
            order = order_cards(ix, art, rows, priors[v], cfg, ab.lam_of(cfg, 0), 2.0)
            grp.append(dict(variant=v, artwork_qid=art, **list_metrics(order, rating_of, ix, RELEVANT_MIN_GROUP)))
    grp = pd.DataFrame(grp)
    return per, grp


def boot(v, seed=SEED):
    v = np.asarray(v, float)
    v = v[~np.isnan(v)]
    if len(v) < 2:
        return np.nan, np.nan
    m = v[np.random.default_rng(seed).integers(0, len(v), (N_BOOT, len(v)))].mean(axis=1)
    return float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def summarise(per):
    mets = ["ndcg5", "ndcg3", "map3", "spearman", "entropy3"]
    pu = per.groupby(["variant", "rid"], sort=False)[mets].mean().reset_index()   # one value per respondent
    full = pu[pu["variant"] == "Full model"].set_index("rid")
    rows = []
    for v in pu["variant"].unique():
        d = pu[pu["variant"] == v].set_index("rid")
        row = {"variant": v, "group": VARIANTS[v][0], "n_respondents": len(d)}
        for m in mets:
            row[m] = d[m].mean()
            row[f"{m}_lo"], row[f"{m}_hi"] = boot(d[m])
        for m in ("ndcg5", "ndcg3", "map3"):
            diff = (d[m] - full.loc[d.index, m]).to_numpy()
            row[f"d_{m}"] = np.nanmean(diff)
            row[f"d_{m}_lo"], row[f"d_{m}_hi"] = boot(diff)
        lv = per[per["variant"] == v].groupby(["level", "rid"], observed=True)["ndcg5"].mean().groupby(level=0, observed=True).mean()
        for name, _, _ in LEVELS:
            row[f"ndcg5_{name}"] = lv.get(name, np.nan)
        rows.append(row)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ report
def write_report(people, alpha_tbl, summ, grp, cards, R):
    def ci(r, m):
        return f"{r[m]:.3f} [{r[m + '_lo']:.3f}, {r[m + '_hi']:.3f}]"

    def dl(r, m):
        lo, hi = r[f"d_{m}_lo"], r[f"d_{m}_hi"]
        star = " *" if not (np.isnan(lo) or lo <= 0 <= hi) else ""
        return f"{r[f'd_{m}']:+.3f} [{lo:+.3f}, {hi:+.3f}]{star}"

    L = ["# Survey ablation (ground truth = survey ratings)", "",
         f"{len(people)} respondents, {R.shape[1]} cards on {cards['artwork_qid'].nunique()} artworks. "
         f"Relevant for MAP = rating >= {RELEVANT_MIN}. {N_BOOT} bootstrap resamples over respondents. "
         "`*` = 95% CI of the paired difference excludes 0.",
         f"Feedback replay: {'ON (' + FEEDBACK_REPLAY.__name__ + ')' if FEEDBACK_REPLAY else 'OFF (every artwork ranked at n = 0, so the feedback / lambda-decay switches are left out)'}.", "",
         "## 1. Respondents", "",
         f"By u0 level: {people['level'].value_counts().sort_index().to_dict()}. Mean u0 = {people['u0'].mean():.2f}.", "",
         "## 2. Agreement (Krippendorff's alpha, ordinal)", "", "| Group | Raters | alpha | 95% CI |", "|---|---|---|---|"]
    for _, r in alpha_tbl.iterrows():
        c = "" if np.isnan(r["ci_low"]) else f"[{r['ci_low']:.3f}, {r['ci_high']:.3f}]"
        L.append(f"| {r['group']} | {r['n_raters']} | {r['alpha']:.3f} | {c} |")
    L += ["", "## 3a. Personalised ablation (each respondent's own u0 vs their own ratings)", "",
          "| Variant | NDCG@5 [95% CI] | ΔNDCG@5 vs full | NDCG@3 | ΔNDCG@3 | MAP@3 | ΔMAP@3 | Spearman | Type entropy top-3 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for _, r in summ.iterrows():
        L.append(f"| {r['variant']} | {ci(r, 'ndcg5')} | {dl(r, 'ndcg5')} | {r['ndcg3']:.3f} | {dl(r, 'ndcg3')} | "
                 f"{r['map3']:.3f} | {dl(r, 'map3')} | {r['spearman']:.3f} | {r['entropy3']:.2f} |")
    L += ["", "NDCG@5 by respondent level (does u0 help each group?):", "",
          "| Variant | " + " | ".join(n for n, _, _ in LEVELS) + " |", "|---|" + "---|" * len(LEVELS)]
    for _, r in summ.iterrows():
        L.append(f"| {r['variant']} | " + " | ".join(f"{r[f'ndcg5_{n}']:.3f}" for n, _, _ in LEVELS) + " |")
    L += ["", "## 3b. Group ablation (one order per artwork vs the mean rating)", "",
          f"Relevant for MAP here = mean rating >= {RELEVANT_MIN_GROUP}.", "", "| Variant | NDCG@5 | NDCG@3 | MAP@3 | Spearman |", "|---|---|---|---|---|"]
    for v, g in grp.groupby("variant", sort=False):
        L.append(f"| {v} | {g['ndcg5'].mean():.3f} | {g['ndcg3'].mean():.3f} | {g['map3'].mean():.3f} | {g['spearman'].mean():.3f} |")
    L += ["", f"Only {grp['artwork_qid'].nunique()} artworks, so 3b has no CI; read it next to 3a.", "",
          "## Limits", "",
          "- Each variant can only re-order the 5 surveyed cards per artwork. It cannot judge cards outside the survey.",
          "- With 5 cards per list even a random order scores high NDCG@5; compare variants with the paired differences, not raw values.",
          "- With few respondents per level, the per-level columns are indicative only.", ""]
    return "\n".join(L)


# ------------------------------------------------------------------ main
def main(argv=None):
    ap_ = argparse.ArgumentParser()
    ap_.add_argument("--responses", default="responses.csv")
    ap_.add_argument("--cards", default="survey_cards_30_tr_v2.csv")
    ap_.add_argument("--big", default="phase1_phase2_clean_1200artworks.csv")
    ap_.add_argument("--out", default="survey_ablation_out")
    args, _ = ap_.parse_known_args(argv)
    os.makedirs(args.out, exist_ok=True)

    cards = pd.read_csv(args.cards, encoding="utf-8-sig")
    people, R = read_responses(args.responses, cards)
    if len(people) < 2:
        print("Need at least 2 filled-in responses. Nothing else to do yet.")
        return None
    alpha_tbl = alpha_report(R, people)

    df = ab.load_cards(args.big)
    ix = ab.Index(df)
    cfgs = {v: {**ab.FULL, **o} for v, (_, o) in VARIANTS.items()
            if FEEDBACK_REPLAY is not None or v not in REPLAY_ONLY}
    priors = {v: ab.prior_scores(df, c) for v, c in cfgs.items()}
    print("3. Ablation on the ratings ...")
    per, grp = run_ablation(df, ix, cards, people, R, cfgs, priors)
    summ = summarise(per)

    # per-card table (same as cell M's survey_calibration_by_card.csv, plus levels)
    by_card = pd.DataFrame({"card_code": R.columns, "n_raters": R.notna().sum().values,
                            "mean_fit_score": R.mean().values, "sd": R.std().values,
                            "pct_useful_4_5": (R >= 4).sum().values / R.notna().sum().values})
    for lv, _, _ in LEVELS:
        by_card[f"mean_{lv}"] = R[(people["level"] == lv).to_numpy()].mean().values
    by_card = cards.drop(columns=[c for c in by_card.columns if c in cards and c != "card_code"]).merge(by_card, on="card_code")

    by_card.to_csv(os.path.join(args.out, "survey_calibration_by_card.csv"), index=False)
    people.to_csv(os.path.join(args.out, "survey_respondents_u0.csv"), index=False)
    alpha_tbl.to_csv(os.path.join(args.out, "survey_alpha.csv"), index=False)
    per.to_csv(os.path.join(args.out, "survey_ablation_per_list.csv"), index=False)
    summ.to_csv(os.path.join(args.out, "survey_ablation_summary.csv"), index=False)
    grp.to_csv(os.path.join(args.out, "survey_ablation_group.csv"), index=False)
    report = write_report(people, alpha_tbl, summ, grp, cards, R)
    with open(os.path.join(args.out, "survey_ablation_report.md"), "w", encoding="utf-8") as f:
        f.write(report)
    print(report)
    return summ


if __name__ == "__main__":
    main()
