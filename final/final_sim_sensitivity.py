# ==============================================================================
# CELL Q5 — SENSITIVITY OF THE USER SIMULATION TO ITS ASSUMPTIONS
#
# Run:  python final_sim_sensitivity.py --big phase1_phase2_clean_1200artworks.csv --out results/sensitivity
#       (same inputs as final_simulation.py; --workers runs scenarios in parallel)
#
# Question: do the gains of the adaptive parts (feedback as a whole, lambda decay, depth learning,
# type taste, node motifs) hold when the simulation's assumptions change? Each scenario changes ONE
# assumption of final_simulation.py and reruns the same paired comparison:
#   noise level          NOISE 0.10 -> 0.00 / 0.25 / 0.40 (share of random feedback events)
#   node-taste strength  NODE_W 1.0 -> 0.0 (no node taste) / 0.5 / 2.0
#   click model          proportional -> position-biased / sharp (p ~ gain^3) / greedy (best card)
#   feedback step sizes  TYPE_STEP, NODE_STEP, eta_global, eta_local x 0.5 / x 2
#   depth-taste strength LAYER_BETA 2 -> 1 / 3
#   favourite share      FAV_SHARE 0.6 -> 0.3 (fewer artworks near the user's favourite nodes)
# Metric: mean NDCG@5 over n = 1-15 per user; difference "full final model minus variant without the
# part" with a 95% bootstrap CI over users (positive = the part helps).
# Outputs: sensitivity_long.csv, sensitivity_table.csv, sensitivity_report.md
# ==============================================================================
import argparse
import copy
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.getcwd()
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import final_simulation as sim  # noqa: E402

PARTS = {  # column name -> variant of final_simulation.VARIANTS that removes the part
    "Feedback (all)": "No feedback (u0 only)",
    "Lambda decay": "No lambda decay (fixed 0.70)",
    "Depth learning": "- Depth learning (eta = 0)",
    "Type taste": "- Type taste",
    "Node motifs": "- Node motifs",
}
SCENARIOS = {
    "Baseline (as in final_simulation.py)": {},
    "Noise 0.00": {"NOISE": 0.0},
    "Noise 0.25": {"NOISE": 0.25},
    "Noise 0.40": {"NOISE": 0.40},
    "Node taste off (NODE_W 0)": {"NODE_W": 0.0},
    "Node taste weak (NODE_W 0.5)": {"NODE_W": 0.5},
    "Node taste strong (NODE_W 2)": {"NODE_W": 2.0},
    "Clicks: position-biased": {"CLICK_MODEL": "position"},
    "Clicks: sharp (gain^3)": {"CLICK_MODEL": "sharp"},
    "Clicks: greedy (best card)": {"CLICK_MODEL": "greedy"},
    "Feedback steps x0.5": {"_step_scale": 0.5},
    "Feedback steps x2": {"_step_scale": 2.0},
    "Depth taste weak (LAYER_BETA 1)": {"LAYER_BETA": 1.0},
    "Depth taste strong (LAYER_BETA 3)": {"LAYER_BETA": 3.0},
    "Favourite share 0.3": {"FAV_SHARE": 0.3},
}

_DATA = {}


def _init(big, responses, cards, prep, labels_cache):
    df = sim.ab.load_cards(big)
    d = pd.read_pickle(labels_cache) if labels_cache and os.path.exists(labels_cache) else sim.cs.build_labels(df, prep)
    _DATA.update(df=df, d=d, responses=responses, cards=cards)


def run_scenario(args):
    name, over, n_users = args
    df, d = _DATA["df"], _DATA["d"]
    scale = over.get("_step_scale", 1.0)
    for k, v in over.items():
        if not k.startswith("_"):
            setattr(sim, k, v)
    sim.N_USERS = n_users
    type_step0, node_step0 = copy.deepcopy(sim.fm.TYPE_STEP), copy.deepcopy(sim.fm.NODE_STEP)
    for e in type_step0:
        sim.fm.TYPE_STEP[e] = type_step0[e] * scale
        sim.fm.NODE_STEP[e] = node_step0[e] * scale
    models = {"final": sim.build_model(df, sim.FINAL)}
    for k in ("eta_global", "eta_local"):
        models["final"].base_cfg[k] *= scale
    keep = ["Final model"] + list(PARTS.values())
    sim.VARIANTS = {k: v for k, v in sim.VARIANTS.items() if k in keep}
    prof = sim.respondent_profiles(_DATA["responses"], _DATA["cards"], df)
    info = sim.clickstream_appeal(df, d)
    users = sim.make_users(models["final"], prof, info)
    per, rec = sim.simulate(models, users, info[0])
    pu = per[per["n"] >= 1].groupby(["variant", "uid"])["ndcg"].mean().unstack(0)
    rows = [dict(scenario=name, part="(final model NDCG@5)", value=pu["Final model"].mean(), lo=np.nan, hi=np.nan)]
    for part, v in PARTS.items():
        m, lo, hi = sim.boot(pu["Final model"] - pu[v])
        rows.append(dict(scenario=name, part=part, value=m, lo=lo, hi=hi))
    rows.append(dict(scenario=name, part="Motif recovery", value=rec["motif_recovery"].mean() if len(rec) else np.nan,
                     lo=np.nan, hi=np.nan))
    return rows


def write_report(path, long, n_users):
    tab = long.pivot(index="scenario", columns="part", values="value").reindex(SCENARIOS)
    L = ["# Sensitivity of the user simulation", "",
         f"{n_users} simulated users per scenario (same construction as final_simulation.py), n = 0-15. Each row "
         "changes one assumption. Cells: NDCG@5 gain of the part over n = 1-15 (full final model minus the variant "
         "without that part); `*` = 95% bootstrap CI over users excludes 0. Positive = the part helps.", "",
         "| Scenario | Final NDCG@5 | " + " | ".join(PARTS) + " | Motif recovery |",
         "|---|---|" + "---|" * len(PARTS) + "---|"]
    for sc in SCENARIOS:
        cells = []
        for part in PARTS:
            r = long[(long["scenario"] == sc) & (long["part"] == part)].iloc[0]
            star = "*" if not (r["lo"] <= 0 <= r["hi"]) else ""
            cells.append(f"{r['value']:+.3f}{star}")
        L.append(f"| {sc} | {tab.loc[sc, '(final model NDCG@5)']:.3f} | " + " | ".join(cells)
                 + f" | {tab.loc[sc, 'Motif recovery']:.0%} |")
    L.append("")
    open(path, "w", encoding="utf-8").write("\n".join(L))
    return tab


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--big", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--responses", default=os.path.join(HERE, "..", "survey", "six", "responses_clean.csv"))
    ap.add_argument("--cards", default=os.path.join(HERE, "..", "survey", "six", "survey_cards_30_tr_v2.csv"))
    ap.add_argument("--prep", default=os.path.join(HERE, "..", "clickstream", "prep"))
    ap.add_argument("--labels-cache", default=None)
    ap.add_argument("--users", type=int, default=300)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--out", default=os.path.join(HERE, "results", "sensitivity"))
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    init = (a.big, a.responses, a.cards, a.prep, a.labels_cache)
    jobs = [(n, o, a.users) for n, o in SCENARIOS.items()]
    # one fresh process per scenario (max_tasks_per_child=1, Python >= 3.11), so the module settings
    # changed by one scenario never leak into the next
    with ProcessPoolExecutor(a.workers, initializer=_init, initargs=init, max_tasks_per_child=1) as ex:
        res = list(ex.map(run_scenario, jobs))
    long = pd.DataFrame([r for rows in res for r in rows])
    long.to_csv(os.path.join(a.out, "sensitivity_long.csv"), index=False)
    tab = write_report(os.path.join(a.out, "sensitivity_report.md"), long, a.users)
    tab.to_csv(os.path.join(a.out, "sensitivity_table.csv"))
    print(open(os.path.join(a.out, "sensitivity_report.md"), encoding="utf-8").read())


if __name__ == "__main__":
    main(sys.argv[1:] if "ipykernel" not in sys.modules else [])
