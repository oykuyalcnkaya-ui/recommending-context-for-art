# ==============================================================================
# CELL Q-v2 RERUN — SURVEY CHECK, SIMULATION AND SIMULATION SENSITIVITY WITH FINAL MODEL v2
#
# Run:  python final_v2_rerun.py --big phase1_phase2_clean_1200artworks.csv [--labels-cache labels.pkl]
#                                [--only survey|sim|sens]
# Standalone. It runs the UNCHANGED final_survey_confirm.py, final_simulation.py and
# final_sim_sensitivity.py, but first points final_model.FINAL / final_model.final_prior at v2
# (final_model_v2.py, click-learned type prior). It also adds v1 as an extra paired row
# ("Final v1 (no type prior)") to the survey and the simulation. Outputs go to results_v2/ so the v1
# results in results/ stay as they are. Run final_v2_build.py first (it writes type_prior_clicks.csv).
# ==============================================================================
import argparse
import os
import sys

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.getcwd()
for _p in (HERE, os.path.join(HERE, "..", "ablation"), os.path.join(HERE, "..", "clickstream")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import final_model as fm1  # noqa: E402
import final_model_v2 as v2  # noqa: E402

V1 = dict(fm1.FINAL)
fm1.FINAL = v2.FINAL_V2            # patch BEFORE the runners import it
fm1.final_prior = v2.final_prior_v2  # v2 falls back to the v1 formula when cfg has no type_pow
V1_NAME = "Final v1 (no type prior)"


def run_survey(a):
    import final_survey_confirm as sfc
    orig = sfc.variants
    # final_survey_confirm caches priors by (a_text, hub_beta, artemis_pow, hop_era, prior_col), which does
    # not see type_pow; a 1e-12 ArtEmis power gives v1 its own cache key and changes nothing else.
    sfc.variants = lambda: {**orig(), V1_NAME: dict(V1, artemis_pow=1e-12)}
    sfc.main(["--big", a.big, "--out", os.path.join(a.out, "survey")])


def run_sim(a):
    import final_simulation as sim
    sim.VARIANTS[V1_NAME + ", with feedback"] = ("v1", {}, V1)
    orig_build, orig_sim, cache = sim.build_model, sim.simulate, {}

    def build(df, cfg):
        cache["df"] = df
        return orig_build(df, cfg)

    def simulate(models, users, *x, **k):
        models = dict(models, v1=orig_build(cache["df"], V1))
        return orig_sim(models, users, *x, **k)

    sim.build_model, sim.simulate = build, simulate
    args = ["--big", a.big, "--out", os.path.join(a.out, "simulation")]
    if a.labels_cache:
        args += ["--labels-cache", a.labels_cache]
    sim.main(args)


def _sens_paths(a):
    return (a.big, os.path.join(HERE, "..", "survey", "six", "responses_clean.csv"),
            os.path.join(HERE, "..", "survey", "six", "survey_cards_30_tr_v2.csv"),
            os.path.join(HERE, "..", "clickstream", "prep"), a.labels_cache)


def run_sens_one(a):
    """One scenario in this (fresh) process; rows pickled to --sens-dump."""
    import pickle
    import final_sim_sensitivity as sens
    sens._init(*_sens_paths(a))
    name, over = list(sens.SCENARIOS.items())[a.sens_one]
    pickle.dump(sens.run_scenario((name, over, 300)), open(a.sens_dump, "wb"))


def run_sens(a):
    """final_sim_sensitivity.main uses a spawn process pool that fails in some sandboxes; this runs the
    same scenarios, one fresh subprocess each (same isolation), 3 at a time."""
    import pickle
    import subprocess
    import tempfile

    import pandas as pd
    import final_sim_sensitivity as sens
    out = os.path.join(a.out, "sensitivity")
    os.makedirs(out, exist_ok=True)
    tmp = tempfile.mkdtemp()
    procs, res = [], {}
    for i in range(len(sens.SCENARIOS)):
        dump = os.path.join(tmp, f"{i}.pkl")
        cmd = [sys.executable, os.path.abspath(__file__), "--big", a.big, "--out", a.out, "--sens-one", str(i),
               "--sens-dump", dump] + (["--labels-cache", a.labels_cache] if a.labels_cache else [])
        procs.append((i, dump, subprocess.Popen(cmd, stdout=subprocess.DEVNULL)))
        while sum(p.poll() is None for _, _, p in procs) >= 3:
            procs[[p.poll() is None for _, _, p in procs].index(True)][2].wait()
    for i, dump, p in procs:
        p.wait()
        res[i] = pickle.load(open(dump, "rb"))
        print(f"scenario {i} done", flush=True)
    long = pd.DataFrame([r for i in sorted(res) for r in res[i]])
    long.to_csv(os.path.join(out, "sensitivity_long.csv"), index=False)
    tab = sens.write_report(os.path.join(out, "sensitivity_report.md"), long, 300)
    tab.to_csv(os.path.join(out, "sensitivity_table.csv"))
    print(open(os.path.join(out, "sensitivity_report.md"), encoding="utf-8").read())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--big", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--out", default=os.path.join(HERE, "results_v2"))
    ap.add_argument("--labels-cache", default=None)
    ap.add_argument("--only", choices=["survey", "sim", "sens"], default=None)
    ap.add_argument("--sens-one", type=int, default=None, help=argparse.SUPPRESS)
    ap.add_argument("--sens-dump", default=None, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.sens_one is not None:
        return run_sens_one(a)
    if not v2.TYPE_W:
        sys.exit("type_prior_clicks.csv is missing: run final_v2_build.py first.")
    for name, f in [("survey", run_survey), ("sim", run_sim), ("sens", run_sens)]:
        if a.only in (None, name):
            print(f"=== {name} (v2) ===", flush=True)
            f(a)


if __name__ == "__main__":
    main(sys.argv[1:] if "ipykernel" not in sys.modules else [])
