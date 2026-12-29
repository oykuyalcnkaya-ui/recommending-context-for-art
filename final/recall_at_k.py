"""Recall@5 and @10 on the held-out artworks, next to NDCG and MAP. Same models, split and labels as
final_v2_build.py and baselines_eval.py; only the extra metric is added.

    python final/recall_at_k.py --big demo/backend/data/phase1_phase2_clean_1200artworks.csv --out out/recall

Recall@K = share of an artwork's relevant cards that are among the first K.
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.join(HERE, "..", "ablation"), os.path.join(HERE, "..", "clickstream")):
    sys.path.insert(0, p)
import clickstream_ablation as cs  # noqa: E402

_metrics = cs.metrics


def metrics_with_recall(order, d):
    r = _metrics(order, d)
    rel = d["rel"].to_numpy()[order]
    n = rel.sum()
    for k in (5, 10):
        r[f"recall{k}"] = rel[:k].sum() / n if n else np.nan
    return r


cs.metrics = metrics_with_recall          # before the two scripts below read it
import baselines_eval as be  # noqa: E402
import final_v2_build as build  # noqa: E402

COLS = ["ndcg5", "ndcg10", "recall5", "recall10", "map5"]


def summary(out):
    """mean per method over the test half of the COMBINED labels -> recall_at_k.csv"""
    split = pd.read_csv(os.path.join(HERE, "split_fixed.csv"))
    tune = set(split.loc[split["split"] == "tune", "artwork_qid"])
    parts = []
    for source, file, name in (("final_v2_build", "v2/clickstream_v2_per_artwork.csv", "variant"),
                               ("baselines_eval", "baselines/baselines_per_artwork.csv", "method")):
        d = pd.read_csv(os.path.join(out, file))
        g = d[(d["view"] == "COMBINED") & ~d["artwork_qid"].isin(tune)].groupby(name)
        t = g[COLS].mean().round(4)
        t["n"] = g.size()
        parts.append(t.rename_axis("method").reset_index().assign(source=source))
    t = pd.concat(parts)[["source", "method"] + COLS + ["n"]]
    t.to_csv(os.path.join(out, "recall_at_k.csv"), index=False)
    print(t.to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--big", required=True)
    ap.add_argument("--out", default="out/recall")
    a = ap.parse_args()
    build.main(["--big", a.big, "--out", os.path.join(a.out, "v2")])
    be.main(["--big", a.big, "--out", os.path.join(a.out, "baselines"), "--seeds", "1"])
    summary(a.out)
