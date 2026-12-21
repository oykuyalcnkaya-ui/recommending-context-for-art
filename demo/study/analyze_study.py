"""Analyse the real-user study: feedback ON vs OFF.

Input: the two CSV files the backend exports (participants.csv, events.csv). Either give the files:
    python analyze_study.py participants.csv events.csv
or download them straight from the deployed app:
    python analyze_study.py --url https://YOUR-APP.onrender.com --token YOUR_TOKEN

Output (folder study_results/ next to this script, or --out):
    study_report.md      the numbers below in words and tables
    by_artwork.csv       positive-swipe rate per group at artwork 1..10
    per_participant.csv  one row per person
    positive_by_artwork.png  chart (if matplotlib is installed)

What is compared (unit = participant, so heavy swipers do not dominate):
    positive swipe  = "Tam bana göre" (just_right) or "Daha derine" (deep_dive)
    depth mismatch  = "Önce temeller" (need_basics) or "Çok basit" (too_basic)
    pass            = "Geç"
 1. Positive rate, ON minus OFF, with a bootstrap 95% CI over participants and a permutation p-value.
 2. Learning over the task: rate at artworks 6-10 minus 1-5, per group, and ON's change minus OFF's change
    (difference in differences). This is the part that shows personalisation: both groups start the same,
    only ON learns from the swipes.
 3. The same for depth mismatch, the top-ranked card only, the end rating (1-5) and engagement.
Only numpy and pandas are needed.
"""
import argparse
import io
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

POS = {"just_right", "deep_dive"}
MISMATCH = {"need_basics", "too_basic"}
B = 5000
RNG = np.random.default_rng(42)


def load(args):
    if args.url:
        base = args.url.rstrip("/")
        get = lambda t: pd.read_csv(io.StringIO(urllib.request.urlopen(          # noqa: E731
            f"{base}/export/{t}.csv?token={args.token}", timeout=60).read().decode("utf-8")))
        p, e = get("participants"), get("events")
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        p.to_csv(out / "participants_raw.csv", index=False)
        e.to_csv(out / "events_raw.csv", index=False)
        return p, e
    return pd.read_csv(args.participants), pd.read_csv(args.events)


def boot_diff(a, b, stat=np.mean):
    """Bootstrap CI of stat(a) - stat(b), resampling participants within each group."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[~np.isnan(a)], b[~np.isnan(b)]
    if len(a) < 2 or len(b) < 2:
        return np.nan, (np.nan, np.nan)
    d = [stat(RNG.choice(a, len(a))) - stat(RNG.choice(b, len(b))) for _ in range(B)]
    return stat(a) - stat(b), tuple(np.percentile(d, [2.5, 97.5]))


def perm_p(a, b):
    """Two-sided permutation test of the difference in means."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[~np.isnan(a)], b[~np.isnan(b)]
    if len(a) < 2 or len(b) < 2:
        return np.nan
    obs, both = abs(a.mean() - b.mean()), np.concatenate([a, b])
    hits = 0
    for _ in range(B):
        RNG.shuffle(both)
        hits += abs(both[:len(a)].mean() - both[len(a):].mean()) >= obs - 1e-12
    return (hits + 1) / (B + 1)


def fmt(x, d=3):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("participants", nargs="?")
    ap.add_argument("events", nargs="?")
    ap.add_argument("--url")
    ap.add_argument("--token", default="")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "study_results"))
    ap.add_argument("--min-swipes", type=int, default=5, help="leave out people with fewer swipes (default 5)")
    ap.add_argument("--exclude", default="", help="comma-separated nicknames/pids to leave out (e.g. your own tests)")
    args = ap.parse_args()
    if not args.url and not (args.participants and args.events):
        ap.error("give participants.csv and events.csv, or --url and --token")
    P, E = load(args)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    drop = {s.strip() for s in args.exclude.split(",") if s.strip()}
    P = P[~P["pid"].isin(drop) & ~P["nickname"].fillna("").isin(drop)]
    F = E[(E["kind"] == "feedback") & E["pid"].isin(P["pid"])].copy()
    F["pos"] = F["event"].isin(POS).astype(float)
    F["mis"] = F["event"].isin(MISMATCH).astype(float)
    F["pas"] = (F["event"] == "pass").astype(float)
    F["late"] = F["art_index"] >= 6

    # ---- per participant
    g = F.groupby("pid")
    pp = pd.DataFrame(dict(
        swipes=g.size(), pos=g["pos"].mean(), mis=g["mis"].mean(), pas=g["pas"].mean(),
        pos_top=F[F["rank"] == 1].groupby("pid")["pos"].mean(),
        pos_early=F[~F["late"]].groupby("pid")["pos"].mean(), pos_late=F[F["late"]].groupby("pid")["pos"].mean(),
        mis_early=F[~F["late"]].groupby("pid")["mis"].mean(), mis_late=F[F["late"]].groupby("pid")["mis"].mean(),
        n_events=g["event"].nunique(), artworks=g["art_index"].max(),
        ms_median=g["extra"].apply(lambda s: pd.to_numeric(s.astype(str).str.extract(r'"ms":\s*(\d+)')[0],
                                                           errors="coerce").median()),
    ))
    skips = E[E["kind"] == "skip"].groupby("pid").size()
    pp = P.set_index("pid")[["nickname", "grp", "u0", "usefulness", "finished_at"]].join(pp, how="left")
    pp["skips"] = skips.reindex(pp.index).fillna(0).astype(int)
    pp["change_pos"] = pp["pos_late"] - pp["pos_early"]
    pp["change_mis"] = pp["mis_late"] - pp["mis_early"]
    pp["straightline"] = pp["n_events"] == 1
    pp["included"] = (pp["swipes"].fillna(0) >= args.min_swipes)
    pp.to_csv(out / "per_participant.csv")
    I = pp[pp["included"]]
    on, off = I[I["grp"] == "on"], I[I["grp"] == "off"]

    # ---- by artwork position
    Fi = F[F["pid"].isin(I.index)]
    per = Fi.groupby(["grp", "art_index", "pid"])["pos"].mean().reset_index()
    rows = []
    for (grp, k), s in per.groupby(["grp", "art_index"]):
        v = s["pos"].to_numpy()
        bs = [RNG.choice(v, len(v)).mean() for _ in range(1000)] if len(v) > 1 else [np.nan]
        rows.append(dict(grp=grp, art_index=int(k), people=len(v), pos_rate=v.mean(),
                         ci_low=np.nanpercentile(bs, 2.5), ci_high=np.nanpercentile(bs, 97.5),
                         swipes=int((Fi["grp"] == grp).mul(Fi["art_index"] == k).sum())))
    by = pd.DataFrame(rows)
    by.to_csv(out / "by_artwork.csv", index=False)

    # ---- tests
    def line(name, col, better="higher"):
        d, ci = boot_diff(on[col], off[col])
        return (f"| {name} | {fmt(on[col].mean())} | {fmt(off[col].mean())} | {fmt(d, 3)} "
                f"[{fmt(ci[0])}, {fmt(ci[1])}] | {fmt(perm_p(on[col], off[col]))} | {better} |")

    rep = ["# Real-user study: feedback ON vs OFF", "",
           f"Participants: {len(P)} started, {int(P['finished_at'].notna().sum())} finished. "
           f"Included (at least {args.min_swipes} swipes): **{len(on)} ON, {len(off)} OFF**. "
           f"Swipes analysed: {len(Fi)}. Straight-liners (one answer for every card) included: "
           f"{int(I['straightline'].sum())}.", "",
           "Unit = participant (each person's rate counts once). CI = bootstrap 95% over participants, "
           "p = two-sided permutation test.", "",
           "## 1. Overall", "",
           "| Measure | ON | OFF | ON − OFF [95% CI] | p | Better if |", "|---|---|---|---|---|---|",
           line("Positive swipe rate", "pos"),
           line("Positive rate, top-ranked card", "pos_top"),
           line("Depth mismatch rate", "mis", "lower"),
           line("Pass rate", "pas", "lower"),
           line("End rating 1–5 (optional)", "usefulness"),
           line("Artworks left early (skips)", "skips", "lower"), "",
           "## 2. Learning over the task (artworks 6–10 minus 1–5)", "",
           "Both groups start with the same model; only ON learns from the swipes. If personalisation works, "
           "ON's positive rate should rise more (or fall less) than OFF's, and its depth mismatch should drop more.",
           "", "| Measure | ON change | OFF change | Difference in differences [95% CI] | p |", "|---|---|---|---|---|"]
    for name, col in (("Positive swipe rate", "change_pos"), ("Depth mismatch rate", "change_mis")):
        d, ci = boot_diff(on[col], off[col])
        rep.append(f"| {name} | {fmt(on[col].mean())} | {fmt(off[col].mean())} | {fmt(d)} [{fmt(ci[0])}, "
                   f"{fmt(ci[1])}] | {fmt(perm_p(on[col], off[col]))} |")
    rep += ["", "## 3. Positive swipe rate by artwork", "", "| Artwork | ON | OFF | people ON / OFF |",
            "|---|---|---|---|"]
    for k in sorted(by["art_index"].unique()):
        a = by[(by.grp == "on") & (by.art_index == k)]
        b = by[(by.grp == "off") & (by.art_index == k)]
        get = lambda x, c: fmt(x[c].iloc[0]) if len(x) else "n/a"  # noqa: E731
        rep.append(f"| {k} | {get(a, 'pos_rate')} | {get(b, 'pos_rate')} | "
                   f"{int(a['people'].iloc[0]) if len(a) else 0} / {int(b['people'].iloc[0]) if len(b) else 0} |")
    rep += ["", "## 4. Engagement", "",
            f"- Swipes per person: ON {fmt(on['swipes'].mean(), 1)}, OFF {fmt(off['swipes'].mean(), 1)}",
            f"- Median time a card was on top (ms): ON {fmt(on['ms_median'].median(), 0)}, "
            f"OFF {fmt(off['ms_median'].median(), 0)}",
            f"- Event mix: " + ", ".join(f"{k} {v}" for k, v in Fi['event'].value_counts().items()), "",
            "## How to read this", "",
            "- With 10–20 people the CIs will be wide; report the direction and the CI, not just p.",
            "- Section 2 is the main personalisation test. Section 1 is diluted by the first cards, where both "
            "groups still use the same untrained model.",
            "- Comments people left are in participants_raw.csv / the participants export (column comment)."]
    (out / "study_report.md").write_text("\n".join(rep), encoding="utf-8")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7, 4))
        for grp, col, lab in (("on", "#d9822b", "Geri bildirim AÇIK (ON)"), ("off", "#5b7fa6", "KAPALI (OFF)")):
            s = by[by.grp == grp].sort_values("art_index")
            ax.plot(s.art_index, s.pos_rate, "o-", color=col, label=lab)
            ax.fill_between(s.art_index, s.ci_low, s.ci_high, color=col, alpha=0.15)
        ax.set_xlabel("Artwork in the task (1 = first)")
        ax.set_ylabel("Positive swipe rate")
        ax.set_ylim(0, 1)
        ax.set_xticks(range(1, int(by.art_index.max()) + 1) if len(by) else [])
        ax.legend(frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout()
        fig.savefig(out / "positive_by_artwork.png", dpi=150)
    except ImportError:
        print("matplotlib not installed: skipped the chart")
    print((out / "study_report.md").read_text(encoding="utf-8"))
    print(f"\nFiles in {out}")


if __name__ == "__main__":
    sys.exit(main())
