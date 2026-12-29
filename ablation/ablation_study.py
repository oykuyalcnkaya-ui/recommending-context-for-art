# ==============================================================================
# CELL N — ABLATION STUDY (roadmap step 4, second half)
#
# Run from the notebook folder:   %run ablation_study.py
#   or from a terminal:            python ablation_study.py --cards phase1_phase2_clean_1200artworks.csv
# Optional, once the survey is in: --survey survey_calibration_by_card.csv  (written by cell M)
#
# It does NOT change any earlier cell. It re-implements the final recommender (cells H + J + K:
# rank prior, lambda 0.70 -> 0.35, decay 0.10, GAMMA_DIV 0.30, MAX_PER_TYPE 2, generic-hub rule)
# with switches, so each component can be turned off one at a time.
#
# Three parts:
#   A. User simulation (n = 0..15). Simulated users have a hidden true level u* (global) plus a
#      per-movement offset. They answer the onboarding questions noisily from u*, see one artwork
#      per step, and give feedback on one shown card (with 15% random noise). Relevance of a card
#      = how well its layer fits the user's true level for that artwork's movement:
#          gain = exp(-(L - u*_m)^2 / (2 * 0.5^2)),   relevant (for MAP) if |L - u*_m| <= 0.5
#      Every variant sees the same users, artworks and random numbers (paired comparison).
#      Metrics: NDCG@5, MAP@5, type entropy (bits), plus layer error; 95% bootstrap CIs over users
#      and paired differences vs the full model.
#   B. Prior diagnostics (no labels needed). For text / PPR / hub / ArtEmis / hop-era / rank-vs-min-max,
#      the simulated truth above only looks at depth, so it cannot judge them. Part B reports what
#      each switch does to the lists: entropy, share of generic hubs, top-5 overlap with the full model.
#   C. Survey check (runs only when --survey is given). NDCG@5 of every prior variant's order of the
#      45 survey cards vs the mean human rating, per artwork, with bootstrap CI.
#
# Outputs (in --out, default ablation_out/):
#   ablation_sim_per_user.csv, ablation_sim_summary.csv, ablation_sim_by_n.csv,
#   ablation_prior_diagnostics.csv, ablation_survey.csv (C only), ablation_report.md,
#   ablation_ndcg_by_n.png, ablation_delta_ndcg.png
# ==============================================================================
import argparse
import os
import sys

import numpy as np
import pandas as pd

# ------------------------------------------------------------------ settings
K = 5
N_STEPS = 16                 # n = 0..15
USERS_PER_COHORT = 200
N_BOOT = 1000
SEED = 2026
FEEDBACK_NOISE = 0.15        # share of feedback that is random
TRUE_SIGMA = 0.5             # width of the "fits my level" gain in the simulated truth
MOVEMENT_OFFSET_SD = 0.4     # how much a user's level differs between movements
FAV_MOVEMENT_SHARE = 0.6     # share of artworks drawn from the user's 3 favourite movements
COHORTS = {"beginner": (1.0, 1.6), "intermediate": (1.6, 2.4), "advanced": (2.4, 3.0)}

FULL = dict(
    a_text=0.6,              # R_base = a * S_text_norm + (1 - a) * S_PPR_norm
    hub_beta=1.0,            # S_hub = R_base / (1 + ln(1 + S_deg))^beta
    artemis=True,            # w_ArtEmis(type) (with the CulturalInfluence cap from cell J)
    hop_era=True,            # cell J: 2-hop x0.5, era x0.7
    prior_col="rank",        # "rank" (cell J) or "minmax"
    lam0=0.70, lam_min=0.35, decay=0.10,
    lam_fixed=None,          # a number overrides lambda(n)
    sigma_l=0.65,
    gamma_div=0.30, max_per_type=2,
    eta_global=0.05, eta_local=0.35,
    onboarding=True,         # False: everybody starts at u0 = 2
    generic_rule=True,       # generic materials get S_depth = 0
    order="model",           # "model", "random", "popularity"
)

VARIANTS = {
    # name: (group, overrides)
    "Full model": ("full", {}),
    "- Text similarity": ("prior", {"a_text": 0.0}),
    "- PPR": ("prior", {"a_text": 1.0}),
    "- Hub dampening": ("prior", {"hub_beta": 0.0}),
    "- ArtEmis type prior": ("prior", {"artemis": False}),
    "- 2-hop/era down-weighting": ("prior", {"hop_era": False}),
    "Min-max prior (not rank)": ("prior", {"prior_col": "minmax"}),
    "- Onboarding (u0 = 2)": ("user", {"onboarding": False}),
    "- Feedback updates": ("user", {"eta_global": 0.0, "eta_local": 0.0}),
    "- Per-movement offset": ("user", {"eta_local": 0.0}),
    "- Global update": ("user", {"eta_global": 0.0}),
    "- lambda decay (fixed 0.70)": ("user", {"lam_fixed": 0.70}),
    "- Depth term (prior only)": ("user", {"lam_fixed": 1.0}),
    "- Prior (depth only)": ("user", {"lam_fixed": 0.0}),
    "- Generic-hub rule": ("user", {"generic_rule": False}),
    "- MMR (no penalty, no cap)": ("diversity", {"gamma_div": 0.0, "max_per_type": 99}),
    "- Type cap (penalty only)": ("diversity", {"max_per_type": 99}),
    "- Type penalty (cap only)": ("diversity", {"gamma_div": 0.0}),
    "Baseline: random": ("baseline", {"order": "random"}),
    "Baseline: most-linked (S_deg)": ("baseline", {"order": "popularity"}),
}
PRIOR_VARIANTS = [v for v, (g, _) in VARIANTS.items() if g in ("full", "prior")]


# ------------------------------------------------------------------ data
def load_cards(path):
    df = pd.read_csv(path)
    need = {"artwork_qid", "context_qid", "context_label", "relation_type", "hop_distance", "S_deg",
            "S_text_norm", "S_PPR_norm", "w_artemis", "layer"}
    miss = need - set(df.columns)
    if miss:
        sys.exit(f"{path} is missing columns {sorted(miss)}: run Steps 5b and cell J first.")
    df = df.reset_index(drop=True)
    if "generic_hub" not in df:
        df["generic_hub"] = False
    df["generic_hub"] = df["generic_hub"].astype(str).str.lower().eq("true")
    # cell J multipliers are not stored as a column: recover them (0.5 = 2-hop, 0.7 = era, 1 = none)
    if {"S_prior", "S_hub"} <= set(df.columns):
        f = (df["S_prior"] / (df["w_artemis"] * df["S_hub"])).replace([np.inf, -np.inf], np.nan)
        df["jfactor"] = f.fillna(pd.Series(np.where(df["hop_distance"] >= 2, 0.5, 1.0), index=df.index)).round(2)
    else:
        df["jfactor"] = np.where(df["hop_distance"] >= 2, 0.5, 1.0)
    mov = (df[df["relation_type"] == "ArtMovement"].sort_values("hop_distance")
           .groupby("artwork_qid")["context_label"].first())
    df["movement"] = df["artwork_qid"].map(mov).fillna("unknown")
    return df


def prior_scores(df, cfg):
    """S_prior for one variant, then normalised within each artwork (rank pct or min-max)."""
    a = cfg["a_text"]
    r_base = a * df["S_text_norm"] + (1 - a) * df["S_PPR_norm"]
    s = r_base / (1 + np.log1p(df["S_deg"])) ** cfg["hub_beta"]
    if cfg["artemis"]:
        s = s * df["w_artemis"]
    if cfg["hop_era"]:
        s = s * df["jfactor"]
    g = s.groupby(df["artwork_qid"])
    if cfg["prior_col"] == "rank":
        return g.rank(pct=True, method="average").to_numpy()
    return ((s - g.transform("min")) / (g.transform("max") - g.transform("min") + 1e-9)).to_numpy()


class Index:
    """Per-artwork numpy slices so one recommendation costs microseconds."""

    def __init__(self, df):
        self.df = df
        self.arts = df["artwork_qid"].unique()
        self.rows = {a: idx.to_numpy() for a, idx in df.groupby("artwork_qid").groups.items()}
        self.layer = df["layer"].to_numpy(float)
        self.type_id, self.types = pd.factorize(df["relation_type"])
        self.generic = df["generic_hub"].to_numpy(bool)
        self.deg = df["S_deg"].to_numpy(float)
        self.art_mov = df.groupby("artwork_qid")["movement"].first().to_dict()
        movs = sorted(set(self.art_mov.values()))
        self.mov_id = {m: i for i, m in enumerate(movs)}
        self.by_mov = {}
        for a, m in self.art_mov.items():
            self.by_mov.setdefault(m, []).append(a)


def recommend(ix, art, prior, cfg, lam, ue, rng_tie=None, k=K):
    """Indices (into ix.df) of the top-k cards, same logic as cell K."""
    rows = ix.rows[art]
    if cfg["order"] == "random":
        return rows[rng_tie.permutation(len(rows))[:k]]
    if cfg["order"] == "popularity":
        return rows[np.argsort(-ix.deg[rows], kind="stable")[:k]]
    L = ix.layer[rows]
    depth = np.exp(-((L - ue) ** 2) / (2 * cfg["sigma_l"] ** 2))
    if cfg["generic_rule"]:
        depth = np.where(ix.generic[rows], 0.0, depth)
    base = lam * prior[rows] + (1 - lam) * depth
    types = ix.type_id[rows]
    counts = np.zeros(len(ix.types), int)
    alive = np.ones(len(rows), bool)
    chosen = []
    while len(chosen) < k and alive.any():
        n_same = counts[types]
        allowed = alive & (n_same < cfg["max_per_type"])
        if not allowed.any():
            allowed = alive
        adj = np.where(allowed, base - cfg["gamma_div"] * n_same, -np.inf)
        b = int(np.argmax(adj))
        chosen.append(b)
        counts[types[b]] += 1
        alive[b] = False
    return rows[chosen]


def recommend_all(ix, art, prior, cfg, lam, ue):
    """The whole ranked list of an artwork's cards (greedy MMR run to the end)."""
    return recommend(ix, art, prior, cfg, lam, ue, np.random.default_rng(0), k=len(ix.rows[art]))


def lam_of(cfg, n):
    if cfg["lam_fixed"] is not None:
        return cfg["lam_fixed"]
    return max(cfg["lam_min"], cfg["lam0"] * np.exp(-cfg["decay"] * n))


def u0_formula(q1, q2, q3):
    return float(np.clip(0.45 * q1 + 0.25 * (1 + 2 * q2) + 0.30 * q3, 1, 3))


# ------------------------------------------------------------------ metrics
DISC = 1 / np.log2(np.arange(2, K + 2))


def list_metrics(ix, rec, rows_all, u_true):
    gain_all = np.exp(-((ix.layer[rows_all] - u_true) ** 2) / (2 * TRUE_SIGMA**2))
    gain = np.exp(-((ix.layer[rec] - u_true) ** 2) / (2 * TRUE_SIGMA**2))
    ideal = (np.sort(gain_all)[::-1][: len(rec)] * DISC[: len(rec)]).sum()
    ndcg = (gain * DISC[: len(rec)]).sum() / ideal if ideal > 0 else np.nan
    rel = np.abs(ix.layer[rec] - u_true) <= 0.5
    n_rel = int((np.abs(ix.layer[rows_all] - u_true) <= 0.5).sum())
    if n_rel:
        hits = np.flatnonzero(rel) + 1
        ap = (np.arange(1, len(hits) + 1) / hits).sum() / min(K, n_rel)
    else:
        ap = np.nan
    _, c = np.unique(ix.type_id[rec], return_counts=True)
    p = c / c.sum()
    return dict(ndcg=ndcg, map=ap, entropy=float(-(p * np.log2(p)).sum()), n_types=len(c),
                generic_share=float(ix.generic[rec].mean()),
                layer_err=float(abs(ix.layer[rec].mean() - u_true)))


def boot_ci(v, n_boot=N_BOOT, seed=SEED):
    v = np.asarray(v, float)
    v = v[~np.isnan(v)]
    if len(v) < 2:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    m = v[rng.integers(0, len(v), (n_boot, len(v)))].mean(axis=1)
    return float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


# ------------------------------------------------------------------ part A: simulation
def make_users(ix, seed=SEED):
    """Everything random about a user is drawn once, so all variants see the same thing."""
    rng = np.random.default_rng(seed)
    movs = [m for m in ix.by_mov if m != "unknown" and len(ix.by_mov[m]) >= 3] or list(ix.by_mov)
    users = []
    for cohort, (lo, hi) in COHORTS.items():
        for i in range(USERS_PER_COHORT):
            ug = rng.uniform(lo, hi)
            q1 = int(np.clip(np.rint(ug + rng.normal(0, 0.5)), 1, 3))
            q2 = int(rng.random() < 0.25 + 0.30 * (ug - 1))     # guessing at 1, 85% at 3
            q3 = int(np.clip(np.rint(ug + rng.normal(0, 0.6)), 1, 3))
            fav = rng.choice(movs, size=min(3, len(movs)), replace=False)
            seq = []
            while len(seq) < N_STEPS:
                pool = ix.by_mov[rng.choice(fav)] if rng.random() < FAV_MOVEMENT_SHARE else ix.arts
                a = pool[rng.integers(len(pool))]
                if a not in seq:
                    seq.append(a)
            users.append(dict(
                uid=f"{cohort[:3]}{i:03d}", cohort=cohort, u_true_g=ug, answers=(q1, q2, q3),
                offset=rng.normal(0, MOVEMENT_OFFSET_SD, len(ix.mov_id)),
                seq=seq, pick=rng.random(N_STEPS), noise=rng.random(N_STEPS),
                noise_fb=rng.integers(0, 4, N_STEPS), tie_seed=int(rng.integers(1 << 31)),
            ))
    return users


def true_feedback(L, u_true, noise, noise_fb):
    if noise < FEEDBACK_NOISE:
        return ["need_basics", "too_basic", "just_right", "pass"][noise_fb]
    d = L - u_true
    return "need_basics" if d > 0.6 else ("too_basic" if d < -0.6 else "just_right")


def simulate(ix, users, cfg, prior):
    rows_out = []
    for u in users:
        rng_tie = np.random.default_rng(u["tie_seed"])
        u_global = u0_formula(*u["answers"]) if cfg["onboarding"] else 2.0
        delta = {}
        for n, art in enumerate(u["seq"]):
            m = ix.art_mov[art]
            u_true = float(np.clip(u["u_true_g"] + u["offset"][ix.mov_id[m]], 1, 3))
            ue = float(np.clip(u_global + delta.get(m, 0.0), 1, 3))
            rec = recommend(ix, art, prior, cfg, lam_of(cfg, n), ue, rng_tie)
            met = list_metrics(ix, rec, ix.rows[art], u_true)
            met.update(uid=u["uid"], cohort=u["cohort"], n=n, u_err=abs(ue - u_true))
            rows_out.append(met)
            # feedback on one shown card -> cell H update_user
            card = rec[min(int(u["pick"][n] * len(rec)), len(rec) - 1)]
            L = ix.layer[card]
            fb = true_feedback(L, u_true, u["noise"][n], u["noise_fb"][n])
            step = {"need_basics": -1.0, "too_basic": 1.0, "just_right": 0.5 * (L - ue),
                    "pass": -0.5 if L == 3 else (0.5 if L == 1 else 0.0)}[fb]
            delta[m] = delta.get(m, 0.0) + cfg["eta_local"] * step
            u_global = float(np.clip(u_global + cfg["eta_global"] * step, 1, 3))
    return pd.DataFrame(rows_out)


# ------------------------------------------------------------------ part B: prior diagnostics
def prior_diagnostics(ix, priors, cfgs):
    levels = {"beginner": (1, 0, 1), "intermediate": (2, 1, 2), "advanced": (3, 1, 3)}
    full_lists = {}
    out = []
    for name in PRIOR_VARIANTS:
        cfg, prior = cfgs[name], priors[name]
        for pname, ans in levels.items():
            for n in (0, 10):
                ue, lam = u0_formula(*ans), lam_of(cfg, n)
                lists = {a: recommend(ix, a, prior, cfg, lam, ue) for a in ix.arts}
                if name == "Full model":
                    full_lists[(pname, n)] = lists
                ref = full_lists[(pname, n)]
                ent, gen, ovl, top1 = [], [], [], []
                for a, rec in lists.items():
                    _, c = np.unique(ix.type_id[rec], return_counts=True)
                    p = c / c.sum()
                    ent.append(-(p * np.log2(p)).sum())
                    gen.append(ix.generic[rec].mean())
                    ovl.append(len(set(rec) & set(ref[a])) / len(rec))
                    top1.append(ix.types[ix.type_id[rec[0]]])
                top1 = pd.Series(top1).value_counts(normalize=True)
                out.append(dict(variant=name, user_level=pname, n=n, entropy=np.mean(ent),
                                generic_share=np.mean(gen), overlap_with_full=np.mean(ovl),
                                top1_type=top1.index[0], top1_share=top1.iloc[0]))
    return pd.DataFrame(out)


# ------------------------------------------------------------------ part C: survey
def survey_check(df, priors, survey_path):
    s = pd.read_csv(survey_path)
    if "mean_fit_score" not in s or s["mean_fit_score"].isna().all():
        print(f"   {survey_path} has no ratings yet: skipping part C.")
        return None
    key = df[["artwork_qid", "context_qid"]].reset_index().rename(columns={"index": "row"})
    s = s.merge(key, on=["artwork_qid", "context_qid"], how="left")
    print(f"   Survey cards matched to the CSV: {s['row'].notna().sum()} of {len(s)}")
    s = s[s["row"].notna()]
    out = []
    for name in PRIOR_VARIANTS:
        sc = priors[name][s["row"].astype(int)]
        per_art = []
        for _, g in s.assign(score=sc).groupby("artwork_qid"):
            y = g["mean_fit_score"].to_numpy(float)
            if np.unique(y).size < 2:
                continue
            order = np.argsort(-g["score"].to_numpy(), kind="stable")
            disc = 1 / np.log2(np.arange(2, len(y) + 2))
            per_art.append((y[order] * disc).sum() / (np.sort(y)[::-1] * disc).sum())
        lo, hi = boot_ci(per_art)
        out.append(dict(variant=name, ndcg_survey=np.mean(per_art), ci_low=lo, ci_high=hi,
                        n_artworks=len(per_art)))
    return pd.DataFrame(out)


# ------------------------------------------------------------------ plots
def plots(by_n, summ, out):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    ink, ink2, grid = "#191919", "#666666", "#e5e5e5"
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": ink2, "axes.labelcolor": ink,
                         "xtick.color": ink2, "ytick.color": ink2})
    # 1) NDCG@5 over n for the full model and the user-model switches
    show = {"Full model": "#257de0", "- Feedback updates": "#f47230",
            "- Onboarding (u0 = 2)": "#00b894", "- Per-movement offset": "#f2a600"}
    fig, ax = plt.subplots(figsize=(7.5, 4))
    for name, col in show.items():
        d = by_n[by_n["variant"] == name]
        ax.plot(d["n"], d["ndcg"], color=col, lw=2, marker="o", ms=4, label=name.replace("- ", "no "))
    ax.legend(frameon=False, loc="lower right", fontsize=9)
    ax.set_xlabel("interactions n"); ax.set_ylabel("NDCG@5 (simulated users)")
    ax.grid(axis="y", color=grid); ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(-0.3, N_STEPS - 0.7); ax.set_xticks(range(0, N_STEPS, 3))
    ax.set_title("Simulated users: how fast each variant finds the right depth", loc="left", color=ink)
    fig.tight_layout(); fig.savefig(os.path.join(out, "ablation_ndcg_by_n.png"), dpi=150); plt.close(fig)
    # 2) paired difference vs full, with 95% CI
    d = summ[summ["variant"] != "Full model"].sort_values("d_ndcg")
    fig, ax = plt.subplots(figsize=(7.5, 0.32 * len(d) + 1.2))
    y = np.arange(len(d))
    ax.hlines(y, d["d_ndcg_lo"], d["d_ndcg_hi"], color="#84b9f3", lw=3)
    ax.plot(d["d_ndcg"], y, "o", color="#257de0", ms=7, mec="white", mew=1.5)
    ax.axvline(0, color=ink2, lw=1)
    ax.set_yticks(y); ax.set_yticklabels(d["variant"], color=ink)
    ax.set_xlabel("change in NDCG@5 vs full model (mean over n = 0..15, 95% bootstrap CI)")
    ax.grid(axis="x", color=grid); ax.spines[["top", "right", "left"]].set_visible(False)
    fig.tight_layout(); fig.savefig(os.path.join(out, "ablation_delta_ndcg.png"), dpi=150); plt.close(fig)


# ------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--survey", default=None, help="survey_calibration_by_card.csv from cell M")
    ap.add_argument("--out", default="ablation_out")
    ap.add_argument("--users-per-cohort", type=int, default=USERS_PER_COHORT)
    args, _ = ap.parse_known_args(argv)
    globals()["USERS_PER_COHORT"] = args.users_per_cohort
    os.makedirs(args.out, exist_ok=True)

    df = load_cards(args.cards)
    ix = Index(df)
    print(f"Cards: {len(df)} on {len(ix.arts)} artworks, {len(ix.mov_id)} movements.")
    cfgs = {v: {**FULL, **o} for v, (_, o) in VARIANTS.items()}
    priors = {v: prior_scores(df, c) for v, c in cfgs.items()}

    # ---- A
    users = make_users(ix)
    print(f"A. Simulating {len(users)} users x {N_STEPS} steps x {len(VARIANTS)} variants ...")
    per_step = []
    for v, c in cfgs.items():
        r = simulate(ix, users, c, priors[v])
        r["variant"] = v
        per_step.append(r)
    per_step = pd.concat(per_step, ignore_index=True)
    mets = ["ndcg", "map", "entropy", "layer_err", "u_err", "generic_share"]
    per_user = per_step.groupby(["variant", "uid", "cohort"], sort=False)[mets].mean().reset_index()
    per_user.to_csv(os.path.join(args.out, "ablation_sim_per_user.csv"), index=False)
    by_n = per_step.groupby(["variant", "n"], sort=False)[mets].mean().reset_index()
    by_n.to_csv(os.path.join(args.out, "ablation_sim_by_n.csv"), index=False)

    full_u = per_user[per_user["variant"] == "Full model"].set_index("uid")
    rows = []
    for v in VARIANTS:
        pu = per_user[per_user["variant"] == v].set_index("uid")
        row = {"variant": v, "group": VARIANTS[v][0]}
        for m in ("ndcg", "map", "entropy", "layer_err"):
            row[m] = pu[m].mean()
            row[f"{m}_lo"], row[f"{m}_hi"] = boot_ci(pu[m])
        for m in ("ndcg", "map", "entropy"):
            d = (pu[m] - full_u.loc[pu.index, m]).to_numpy()
            row[f"d_{m}"] = np.nanmean(d)
            row[f"d_{m}_lo"], row[f"d_{m}_hi"] = boot_ci(d)
        n_end = per_step[(per_step["variant"] == v)]
        row["ndcg_n0"] = n_end.loc[n_end["n"] == 0, "ndcg"].mean()
        row["ndcg_n15"] = n_end.loc[n_end["n"] == N_STEPS - 1, "ndcg"].mean()
        for c in COHORTS:
            row[f"ndcg_{c}"] = pu.loc[pu["cohort"] == c, "ndcg"].mean()
        rows.append(row)
    summ = pd.DataFrame(rows)
    summ.to_csv(os.path.join(args.out, "ablation_sim_summary.csv"), index=False)

    # ---- B
    print("B. Prior diagnostics over all artworks ...")
    diag = prior_diagnostics(ix, priors, cfgs)
    diag.to_csv(os.path.join(args.out, "ablation_prior_diagnostics.csv"), index=False)

    # ---- C
    surv = None
    if args.survey:
        print("C. Survey check ...")
        surv = survey_check(df, priors, args.survey)
        if surv is not None:
            surv.to_csv(os.path.join(args.out, "ablation_survey.csv"), index=False)

    plots(by_n, summ, args.out)
    report = write_report(summ, diag, surv, df, ix, len(users))
    with open(os.path.join(args.out, "ablation_report.md"), "w") as f:
        f.write(report)
    print(report)
    return summ, diag, surv


def fmt_ci(r, m, d=3):
    return f"{r[m]:.{d}f} [{r[m + '_lo']:.{d}f}, {r[m + '_hi']:.{d}f}]"


def fmt_delta(r, m):
    lo, hi = r[f"d_{m}_lo"], r[f"d_{m}_hi"]
    sig = "" if (lo <= 0 <= hi) else " *"
    return f"{r[f'd_{m}']:+.3f} [{lo:+.3f}, {hi:+.3f}]{sig}"


def write_report(summ, diag, surv, df, ix, n_users):
    L = ["# Ablation study", "",
         f"Data: {len(df)} cards on {len(ix.arts)} artworks. Simulation: {n_users} users "
         f"({USERS_PER_COHORT} per cohort), n = 0..{N_STEPS - 1}, K = {K}, {N_BOOT} bootstrap resamples over users. "
         "`*` = 95% CI of the paired difference excludes 0.", "",
         "## A. Simulated users (truth = fit of the card's layer to the user's hidden level)", "",
         "| Variant | NDCG@5 [95% CI] | ΔNDCG vs full | MAP@5 [95% CI] | ΔMAP vs full | Type entropy (bits) | Δentropy | NDCG n=0 | NDCG n=15 |",
         "|---|---|---|---|---|---|---|---|---|"]
    for _, r in summ.iterrows():
        L.append(f"| {r['variant']} | {fmt_ci(r, 'ndcg')} | {fmt_delta(r, 'ndcg')} | {fmt_ci(r, 'map')} | "
                 f"{fmt_delta(r, 'map')} | {r['entropy']:.2f} | {fmt_delta(r, 'entropy')} | "
                 f"{r['ndcg_n0']:.3f} | {r['ndcg_n15']:.3f} |")
    L += ["", "NDCG@5 by cohort:", "", "| Variant | beginner | intermediate | advanced |", "|---|---|---|---|"]
    for _, r in summ.iterrows():
        L.append(f"| {r['variant']} | {r['ndcg_beginner']:.3f} | {r['ndcg_intermediate']:.3f} | {r['ndcg_advanced']:.3f} |")
    L += ["", "## B. Prior switches: what changes in the lists (no labels needed)", "",
          "Mean over all artworks; three user levels at n = 0 and n = 10 without feedback.", "",
          "| Variant | User level | n | Type entropy | Generic-hub share | Top-5 overlap with full | Most common #1 type |",
          "|---|---|---|---|---|---|---|"]
    for _, r in diag.iterrows():
        L.append(f"| {r['variant']} | {r['user_level']} | {r['n']} | {r['entropy']:.2f} | {r['generic_share']:.3f} | "
                 f"{r['overlap_with_full']:.2f} | {r['top1_type']} ({r['top1_share']:.0%}) |")
    L += ["", "## C. Survey check", ""]
    if surv is None:
        L.append("Not run yet: needs `survey_calibration_by_card.csv` from cell M (run with `--survey`).")
    else:
        L += ["| Variant | NDCG@5 vs mean rating [95% CI] | artworks |", "|---|---|---|"]
        for _, r in surv.iterrows():
            L.append(f"| {r['variant']} | {r['ndcg_survey']:.3f} [{r['ci_low']:.3f}, {r['ci_high']:.3f}] | {r['n_artworks']} |")
    L += ["", "## Limits", "",
          "- Part A's truth only measures depth fit, so it judges the user model, lambda schedule and MMR. "
          "It cannot say whether text, PPR, hub dampening or the ArtEmis prior pick *better* cards; "
          "part B shows what they change and part C (survey) is the accuracy test for them.",
          "- The simulated users follow the same feedback rule the model assumes (with 15% noise), "
          "so absolute numbers are optimistic; compare variants, not raw values.",
          ""]
    return "\n".join(L)


if __name__ == "__main__":
    main()
