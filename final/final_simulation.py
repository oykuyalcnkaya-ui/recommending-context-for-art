# ==============================================================================
# CELL Q4 — USER SIMULATION WITH THE FINAL MODEL (roadmap step 3: behaviour check of the adaptive parts)
#
# Run:  python final_simulation.py --big phase1_phase2_clean_1200artworks.csv \
#            --responses ../survey/six/responses_clean.csv --cards ../survey/six/survey_cards_30_tr_v2.csv \
#            --prep ../clickstream/prep --out results
#
# What it tests (things the clickstream cannot test, because clicks are anonymous):
#   onboarding start level u0, lambda(n) decay, depth learning (u_global + per-movement offset),
#   type taste and graph-motif feedback (design C, feedback_motifs.py), over n = 0..15 artworks.
#
# Simulated users are built from REAL data (no survey answers are simulated; the survey is only read):
#   * Each simulated user is a copy of one real survey respondent (88 clean respondents, drawn with
#     replacement) with small noise:
#       - onboarding answers S1-S3 = that respondent's real answers
#       - depth taste = their own mean rating per layer minus their overall mean (3 numbers);
#         a user who rated all layers alike gets no depth preference (not a fake "level 2")
#         preferred level u* (for the depth-error metric) = softmax(LAYER_BETA * depth taste)-weighted layer
#       - type taste = mean rating of each card type minus the mean of that type's layer
#         (in the survey each type sits in one layer, so this keeps type taste apart from depth)
#       - per-movement offset of u* ~ N(0, MOVEMENT_SD)  (assumption: not measurable in the survey)
#   * Which card a user clicks comes from the clickstream: a card's base appeal is its real
#     Wikipedia click share from the artwork's article (COMBINED label of cell P, scaled 0-1 per
#     artwork). Users click shown cards with probability proportional to their personal gain.
#   * Node taste (for the motif test): 3 favourite context nodes drawn in proportion to how often
#     readers click into them (clickstream), plus their 25 closest graph neighbours (the "region").
#     This part is an assumption: no per-user node data exists.
#   * Artwork sequence: 60% artworks that contain a favourite node, 40% drawn in proportion to the
#     artwork's clickstream traffic (only artworks with a clickstream / link label).
#
#   personal gain of card c = (0.3 + 0.7 * appeal_c) * exp(LAYER_BETA * depth_taste(L_c - offset_m))
#                             * exp(type_taste[type_c]) * (1 + [node_c in region]) * (0.3 if generic hub)
#   (depth_taste is interpolated between layers, so a movement offset shifts the preferred depth)
#
# Behaviour at each artwork: 5 cards shown; the user clicks 1 card (a 2nd with p = 0.5), chosen with
# p ~ gain. Event for a clicked card (10% random): if the user's depth taste for the card's layer is
# more than DISLIKE below their best layer -> need_basics (card deeper than their best layer) or
# too_basic (shallower); else liked (node in region or type taste > 0.3) -> deep_dive, else just_right. The weakest
# unclicked card gets "pass" with p = 0.3 when its gain < half the best shown gain.
#
# Metric: NDCG@5 of the shown list against the personal gain of all cards of that artwork;
# |u_eff - u*| (depth error); motif recovery (share of the learned top-10 motif nodes in the region).
# Every variant sees the same users, artworks and random seeds. 95% bootstrap CIs over users,
# paired differences vs the final model.
# Outputs: sim_per_step.csv, sim_summary.csv, sim_by_n.csv, sim_by_level.csv, sim_report.md, sim_ndcg_by_n.png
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
for _p in (HERE, os.path.join(HERE, "..", "ablation"), os.path.join(HERE, "..", "feedback"),
           os.path.join(HERE, "..", "clickstream")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import ablation_study as ab  # noqa: E402
import survey_ablation as sa  # noqa: E402
import feedback_motifs as fm  # noqa: E402
import clickstream_ablation as cs  # noqa: E402
from final_model import FINAL, OLD, final_prior, start_level  # noqa: E402

SEED = 2026
N_USERS = 600
N_STEPS = 16
K = 5
N_BOOT = 2000
LAYER_BETA = 2.0
MOVEMENT_SD = 0.3
JITTER = 0.15
DISLIKE = 0.4
NOISE = 0.10
FAV_NODES, REGION = 3, 25
FAV_SHARE = 0.6
NODE_W = 1.0               # node-taste strength: gain x (1 + NODE_W) for cards in the favourite region
CLICK_MODEL = "proportional"   # "proportional" (p ~ gain), "position" (p ~ gain / log2(rank + 1)),
                               # "sharp" (p ~ gain^3), "greedy" (best card first, 2nd best second)

# variant -> (model key, session overrides, start-level cfg)
VARIANTS = {
    "Final model": ("final", {}, FINAL),
    "No feedback (u0 only)": ("final", {"feedback": False}, FINAL),
    "No lambda decay (fixed 0.70)": ("final", {"lam_fixed": FINAL["lam0"]}, FINAL),
    "- Depth learning (eta = 0)": ("final", {"eta_global": 0.0, "eta_local": 0.0}, FINAL),
    "- Per-movement offset": ("final", {"eta_local": 0.0}, FINAL),
    "- Type taste": ("final", {"type_taste": False}, FINAL),
    "- Node motifs": ("final", {"motifs": False}, FINAL),
    "Onboarding: u0 = 1 for all": ("final", {}, dict(FINAL, u0_rule="beginner")),
    "Onboarding: old formula": ("final", {}, dict(FINAL, u0_rule="formula")),
    "Onboarding: u0 = 2 for all": ("final", {}, dict(FINAL, u0_rule="beginner", u_default=2.0)),
    "Prior only (no depth, no feedback)": ("final", {"feedback": False, "lam_fixed": 1.0}, FINAL),
    "Old model (with feedback)": ("old", {}, OLD),
}
SESSION_KEYS = ("lam0", "lam_min", "decay", "lam_fixed", "sigma_l", "gamma_div", "max_per_type",
                "eta_global", "eta_local", "generic_rule")


# ------------------------------------------------------------------ data
def build_model(df, cfg):
    m = fm.MotifModel(df, cfg={k: cfg[k] for k in ("hub_beta", "prior_col", "a_text", "hop_era")})
    m.prior = final_prior(df, cfg)
    m.base_cfg = {k: cfg[k] for k in SESSION_KEYS}
    return m


def respondent_profiles(responses, cards_csv, df):
    cards = pd.read_csv(cards_csv, encoding="utf-8-sig")
    people, R = sa.read_responses(responses, cards)
    cards = cards[cards["card_code"].isin(R.columns)].set_index("card_code")
    layer = cards.loc[R.columns, "layer"].to_numpy()
    rtype = cards.loc[R.columns, "relation_type"].to_numpy()
    types = sorted(set(df["relation_type"]))
    prof = []
    for _, p in people.iterrows():
        r = R.loc[p["rid"]].to_numpy(float)
        lm = {L: np.nanmean(r[layer == L]) for L in (1, 2, 3)}
        c = np.array([lm[L] - np.nanmean(r) for L in (1, 2, 3)])
        u_star = preferred_level(c)
        taste = {t: (np.nanmean(r[rtype == t]) - lm[int(cards.loc[cards["relation_type"] == t, "layer"].iloc[0])])
                 if (rtype == t).any() else 0.0 for t in types}
        ans = (int(p["q1"]) if not np.isnan(p["q1"]) else 2, int(p["q2"]),
               int(p["q3"]) if not np.isnan(p["q3"]) else 2)
        prof.append(dict(rid=p["rid"], u_star=u_star, layer_c=c, taste=taste, answers=ans))
    return prof


def clickstream_appeal(df, d):
    dv = cs.view_frame(d, "COMBINED")
    g = dv["gain"].where(dv["clicks"].notna(), 0.0).fillna(0.0)
    mx = g.groupby(df["artwork_qid"]).transform("max")
    appeal = (g / mx.replace(0, np.nan)).fillna(0.0).to_numpy()
    has = dv["rel"].groupby(df["artwork_qid"]).any()
    labelled = set(has[has].index)
    clicks = d["clicks_ml"].fillna(0.0)
    art_traffic = clicks.groupby(df["artwork_qid"]).sum()
    node_inflow = clicks.groupby(df["context_qid"]).sum()
    return appeal, labelled, art_traffic, node_inflow


def make_users(model, prof, appeal_info, seed=SEED):
    appeal, labelled, art_traffic, node_inflow = appeal_info
    rng = np.random.default_rng(seed)
    arts = np.array(sorted(labelled))
    w_art = art_traffic.reindex(arts).fillna(0).to_numpy() + 1.0
    w_art /= w_art.sum()
    node_arts = model.df.groupby(model.node_id)["artwork_qid"].apply(lambda s: np.unique(s)).to_dict()
    ok = np.flatnonzero(model.M.any(axis=1))
    busy = np.array([j for j in ok if 3 <= len(node_arts.get(j, [])) <= 150])
    w_node = np.array([node_inflow.get(model.nodes[j], 0.0) for j in busy]) + 1.0
    w_node /= w_node.sum()
    movs = sorted(set(model.art_mov.values()))
    users = []
    for i in range(N_USERS):
        p = prof[rng.integers(len(prof))]
        layer_c = p["layer_c"] + rng.normal(0, JITTER, 3)
        u_star = preferred_level(layer_c)
        taste = np.array([p["taste"].get(t, 0.0) + rng.normal(0, JITTER) for t in model.types])
        fav = rng.choice(busy, FAV_NODES, replace=False, p=w_node)
        region = set(np.argsort(-model.M[fav].sum(axis=0))[:REGION]) | set(fav)
        pool = np.intersect1d(np.unique(np.concatenate([node_arts[j] for j in fav])), arts)
        seq = []
        while len(seq) < N_STEPS:
            a = pool[rng.integers(len(pool))] if (len(pool) and rng.random() < FAV_SHARE) else rng.choice(arts, p=w_art)
            if a not in seq:
                seq.append(a)
        users.append(dict(uid=i, rid=p["rid"], u_star=u_star, layer_c=layer_c, taste=taste, answers=p["answers"], region=region,
                          offset=dict(zip(movs, rng.normal(0, MOVEMENT_SD, len(movs)))), seq=seq,
                          rs=int(rng.integers(1 << 31))))
    return users


def preferred_level(c):
    w = np.exp(LAYER_BETA * np.asarray(c, float))
    return float((w * np.array([1, 2, 3])).sum() / w.sum())


def offset_of(u, model, art):
    return u["offset"].get(model.art_mov.get(art, "unknown"), 0.0)


def true_level(u, model, art):
    """Preferred depth for this artwork's movement (used only for the depth-error metric)."""
    return float(np.clip(u["u_star"] + offset_of(u, model, art), 1, 3))


def depth_taste(u, model, rows, art):
    return np.interp(model.layer[rows] - offset_of(u, model, art), [1, 2, 3], u["layer_c"])


def gain(model, rows, u, art, appeal):
    fit = np.exp(LAYER_BETA * depth_taste(u, model, rows, art))
    taste = np.exp(u["taste"][model.type_id[rows]])
    node = 1.0 + NODE_W * np.array([model.node_id[r] in u["region"] for r in rows], float)
    return (0.3 + 0.7 * appeal[rows]) * fit * taste * node * np.where(model.generic[rows], 0.3, 1.0)


def event_for(model, row, u, art, rng):
    if rng.random() < NOISE:
        return fm.EVENTS[rng.integers(len(fm.EVENTS))]
    dt = depth_taste(u, model, [row], art)[0]
    grid = np.linspace(1, 3, 21)
    curve = np.interp(grid - offset_of(u, model, art), [1, 2, 3], u["layer_c"])
    if dt < curve.max() - DISLIKE:
        return "need_basics" if model.layer[row] > grid[np.argmax(curve)] else "too_basic"
    liked = model.node_id[row] in u["region"] or u["taste"][model.type_id[row]] > 0.3
    return "deep_dive" if liked else "just_right"


# ------------------------------------------------------------------ simulation
def pick_clicks(g, n, rng):
    """Indices of the clicked cards among the shown list (in shown order), per CLICK_MODEL."""
    if CLICK_MODEL == "greedy":
        return np.argsort(-g, kind="stable")[:n]
    w = g ** 3 if CLICK_MODEL == "sharp" else g.copy()
    if CLICK_MODEL == "position":
        w = w / np.log2(np.arange(2, len(g) + 2))
    return rng.choice(len(g), n, replace=False, p=w / w.sum())


def simulate(models, users, appeal):
    out, rec = [], []
    disc = 1 / np.log2(np.arange(2, K + 2))
    for name, (mk, over, start_cfg) in VARIANTS.items():
        model = models[mk]
        cfg = dict(model.base_cfg, **over)
        for u in users:
            rng = np.random.default_rng(u["rs"])
            s = model.session(u0=start_level(u["answers"], start_cfg), cfg=cfg)
            for art in u["seq"]:
                shown = s.recommend(art, K)["row"].to_numpy()
                g_all = gain(model, model.rows[art], u, art, appeal)
                g = gain(model, shown, u, art, appeal)
                ideal = (np.sort(g_all)[::-1][:len(shown)] * disc[:len(shown)]).sum()
                out.append(dict(variant=name, uid=u["uid"], n=s.n, ndcg=(g * disc[:len(g)]).sum() / ideal,
                                u_err=abs(s.u_eff(art) - true_level(u, model, art)), u_star=u["u_star"],
                                gain_top1=g[0] / g_all.max()))
                # clicks, chosen with p ~ personal gain (clickstream appeal x taste x depth fit)
                n_click = 1 + int(rng.random() < 0.5)
                clicked = pick_clicks(g, min(n_click, len(shown)), rng)
                for c in clicked:
                    s.feedback(shown[c], event_for(model, shown[c], u, art, rng))
                rest = [c for c in range(len(shown)) if c not in set(clicked)]
                if rest:
                    w = min(rest, key=lambda c: g[c])
                    if g[w] < 0.5 * g.max() and rng.random() < 0.3:
                        s.feedback(shown[w], "pass")
                s.next_artwork()
            if name == "Final model":
                v = s.motif_vector()
                if v is not None:
                    top = np.argsort(-v)[:10]
                    rec.append(dict(uid=u["uid"], motif_recovery=np.mean([j in u["region"] for j in top])))
    return pd.DataFrame(out), pd.DataFrame(rec)


def boot(v, seed=SEED):
    v = np.asarray(v, float)
    v = v[~np.isnan(v)]
    if len(v) < 2:
        return np.nan, np.nan, np.nan
    b = v[np.random.default_rng(seed).integers(0, len(v), (N_BOOT, len(v)))].mean(1)
    return float(v.mean()), float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))


def summarise(per):
    ref = "Final model"
    windows = {"n0": per["n"] == 0, "n1_15": per["n"] >= 1, "n1_5": per["n"].between(1, 5), "n11_15": per["n"] >= 11}
    rows = []
    for v in VARIANTS:
        r = dict(variant=v)
        for w, mask in windows.items():
            pu = per[mask].groupby(["variant", "uid"])["ndcg"].mean().unstack(0)
            r[f"ndcg_{w}"], r[f"ndcg_{w}_lo"], r[f"ndcg_{w}_hi"] = boot(pu[v])
            r[f"d_{w}"], r[f"d_{w}_lo"], r[f"d_{w}_hi"] = boot(pu[v] - pu[ref])
        ue = per[per["n"] >= 1].groupby(["variant", "uid"])["u_err"].mean().unstack(0)
        r["u_err_n1_15"] = ue[v].mean()
        ue15 = per[per["n"] == N_STEPS - 1].groupby(["variant", "uid"])["u_err"].mean().unstack(0)
        r["u_err_n15"] = ue15[v].mean()
        rows.append(r)
    return pd.DataFrame(rows)


def by_n(per):
    out = []
    for (v, n), g in per.groupby(["variant", "n"], sort=False):
        m, lo, hi = boot(g["ndcg"])
        out.append(dict(variant=v, n=n, ndcg=m, lo=lo, hi=hi, u_err=g["u_err"].mean()))
    return pd.DataFrame(out)


def by_level(per):
    lv = pd.cut(per["u_star"], [0.99, 1.67, 2.33, 3.01], labels=["beginner", "intermediate", "advanced"])
    t = per[per["n"] >= 1].assign(level=lv).groupby(["variant", "level", "uid"], observed=True)["ndcg"].mean()
    t = t.groupby(level=[0, 1], observed=True).agg(["mean", "size"]).reset_index()
    return t.rename(columns={"size": "n_users"})


def plot(bn, path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    show = ["Final model", "No feedback (u0 only)", "No lambda decay (fixed 0.70)", "- Depth learning (eta = 0)",
            "- Node motifs", "Old model (with feedback)"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for v in show:
        g = bn[bn["variant"] == v]
        ax.plot(g["n"], g["ndcg"], marker="o", ms=3, label=v, lw=2.2 if v == "Final model" else 1.3)
        if v == "Final model":
            ax.fill_between(g["n"], g["lo"], g["hi"], alpha=0.15)
    ax.set_xlabel("artworks seen (n)")
    ax.set_ylabel("NDCG@5 vs simulated user's taste")
    ax.set_title("Simulated users (built from survey respondents + clickstream)")
    ax.legend(fontsize=8, frameon=False)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=130)


def write_report(path, users, summ, bl, rec, prof):
    def ci(r, w):
        return f"{r[f'ndcg_{w}']:.3f} [{r[f'ndcg_{w}_lo']:.3f}, {r[f'ndcg_{w}_hi']:.3f}]"

    def dl(r, w):
        lo, hi = r[f"d_{w}_lo"], r[f"d_{w}_hi"]
        s = "*" if not (np.isnan(lo) or lo <= 0 <= hi) else ""
        return f"{r[f'd_{w}']:+.3f} [{lo:+.3f}, {hi:+.3f}]{s}"

    us = np.array([p["u_star"] for p in prof])
    L = ["# User simulation with the final model (behaviour check of the adaptive parts)", "",
         f"{len(users)} simulated users, each a noisy copy of one of {len(prof)} real survey respondents "
         "(real onboarding answers, true depth and type taste from their own ratings), clicking cards with "
         f"probabilities built from Wikipedia clickstream appeal. Depth-taste strength LAYER_BETA = {LAYER_BETA}. n = 0..{N_STEPS - 1}. `*` = 95% bootstrap CI "
         "of the paired difference vs the final model excludes 0. This is a behaviour check, not a relevance "
         "result: the relevance results are the clickstream and the survey.", "",
         f"Respondents' preferred depth u* (from their ratings by layer): mean {us.mean():.2f}, "
         f"range {us.min():.2f}-{us.max():.2f}; {np.mean(us < 1.67):.0%} beginner, "
         f"{np.mean((us >= 1.67) & (us < 2.33)):.0%} intermediate, {np.mean(us >= 2.33):.0%} advanced.", "",
         "## NDCG@5 by window", "",
         "| Variant | n = 0 | n = 1-15 [95% CI] | d n = 1-15 | d n = 1-5 | d n = 11-15 |",
         "|---|---|---|---|---|---|"]
    for _, r in summ.iterrows():
        L.append(f"| {r['variant']} | {r['ndcg_n0']:.3f} | {ci(r, 'n1_15')} | {dl(r, 'n1_15')} | {dl(r, 'n1_5')} | "
                 f"{dl(r, 'n11_15')} |")
    L += ["", "## NDCG@5 (n = 1-15) by the simulated user's true level", "",
          "| Variant | " + " | ".join(bl["level"].astype(str).unique()) + " |", "|---|" + "---|" * bl["level"].nunique()]
    for v, g in bl.groupby("variant", sort=False):
        L.append(f"| {v} | " + " | ".join(f"{x:.3f} ({int(nu)})" for x, nu in zip(g["mean"], g["n_users"])) + " |")
    if len(rec):
        L += ["", f"Motif recovery (final model, after 16 artworks): {rec['motif_recovery'].mean():.0%} of the learned "
              f"top-10 motif nodes are in the user's favourite region (chance about {REGION / 1157:.0%}).", ""]
    L += ["## Assumptions to state in the report", "",
          "- Per-movement offsets of the true level (sd 0.3) and node taste (3 favourite nodes + 25 neighbours) are "
          "not measurable in the survey or the clickstream; they are assumptions, kept small.",
          "- Gains combine clickstream appeal, depth fit and type taste multiplicatively; weights were set before "
          "running and not tuned to make any variant win.",
          "- Survey answers are never simulated: the survey file is only read.", ""]
    open(path, "w", encoding="utf-8").write("\n".join(L))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--big", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--responses", default=os.path.join(HERE, "..", "survey", "six", "responses_clean.csv"))
    ap.add_argument("--cards", default=os.path.join(HERE, "..", "survey", "six", "survey_cards_30_tr_v2.csv"))
    ap.add_argument("--prep", default=os.path.join(HERE, "..", "clickstream", "prep"))
    ap.add_argument("--labels-cache", default=None)
    ap.add_argument("--users", type=int, default=N_USERS)
    ap.add_argument("--layer-beta", type=float, default=LAYER_BETA, help="strength of depth taste (sensitivity)")
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    a = ap.parse_args(argv)
    globals()["N_USERS"] = a.users
    globals()["LAYER_BETA"] = a.layer_beta
    os.makedirs(a.out, exist_ok=True)
    df = ab.load_cards(a.big)
    if a.labels_cache and os.path.exists(a.labels_cache):
        d = pd.read_pickle(a.labels_cache)
    else:
        d = cs.build_labels(df, a.prep)
    models = {"final": build_model(df, FINAL), "old": build_model(df, OLD)}
    prof = respondent_profiles(a.responses, a.cards, df)
    info = clickstream_appeal(df, d)
    users = make_users(models["final"], prof, info)
    per, rec = simulate(models, users, info[0])
    per.to_csv(os.path.join(a.out, "sim_per_step.csv"), index=False)
    summ = summarise(per)
    summ.to_csv(os.path.join(a.out, "sim_summary.csv"), index=False)
    bn = by_n(per)
    bn.to_csv(os.path.join(a.out, "sim_by_n.csv"), index=False)
    bl = by_level(per)
    bl.to_csv(os.path.join(a.out, "sim_by_level.csv"), index=False)
    plot(bn, os.path.join(a.out, "sim_ndcg_by_n.png"))
    write_report(os.path.join(a.out, "sim_report.md"), users, summ, bl, rec, prof)
    print(open(os.path.join(a.out, "sim_report.md"), encoding="utf-8").read())


if __name__ == "__main__":
    main(sys.argv[1:] if "ipykernel" not in sys.modules else [])
