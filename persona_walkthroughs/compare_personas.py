"""Tables for the "Persona walkthroughs" section.

    python compare_personas.py --app /path/to/baglam_app
persona_summary.csv     what each persona rated, ON and OFF (each run follows its own artworks)
persona_same_path.csv   check: the ON run's artworks replayed with feedback OFF and the same rules, so that
                        only the cards differ (not logged as a session)
"""
import argparse
import os
import sys
import tempfile
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--app", required=True)
args = ap.parse_args()
RES = Path(__file__).resolve().parent / "results"
os.environ.pop("DATABASE_URL", None)
os.environ["BAGLAM_DB"] = str(Path(tempfile.mkdtemp()) / "unused.db")
os.environ["BAGLAM_NO_FETCH"] = "1"
sys.path.insert(0, str(Path(args.app) / "demo" / "backend"))
import pandas as pd  # noqa: E402
import app as A      # noqa: E402

E = pd.read_csv(RES / "persona_events.csv")
P = pd.read_csv(RES / "persona_participants.csv").set_index("pid")
F = E[E.kind == "feedback"]


def mix(d):
    n = len(d)
    return dict(cards=n, L1=(d.layer == 1).sum(), L2=(d.layer == 2).sum(), L3=(d.layer == 3).sum(),
                influence=(d.card_type == "CulturalInfluence").sum(), artist=(d.card_type == "Artist").sum(),
                positive=d.event.isin(["just_right", "deep_dive"]).sum(),
                **{k: (d.event == k).sum() for k in ("just_right", "deep_dive", "pass", "too_basic", "need_basics")})


def rule_event(key, row, hist):
    r = A.df.loc[row]
    t, layer, gen = r.relation_type, int(r.layer), bool(A.model.generic[row])
    return {"expert": "pass" if gen else {1: "too_basic", 2: "just_right", 3: "deep_dive"}[layer],
            "beginner": "just_right" if layer == 1 else "need_basics",
            "curious": "just_right" if gen else "deep_dive",
            "artist": {"Artist": "deep_dive", "CulturalInfluence": "just_right"}.get(t, "pass"),
            "bored": "pass" if hist and t in hist[-1] else "just_right"}[key]


def replay(key, arts, answers, on):
    d, out, hist = A.DemoSession(answers, feedback_on=on), [], []
    for art in arts:
        d.enter(art)
        cards, rated, passes = d.ranked(art), [], 0
        while cards:
            row = cards[0]["row"]
            ev = rule_event(key, row, hist)
            A.apply_feedback(d, art, row, ev)
            r = A.df.loc[row]
            rated.append(r.relation_type)
            passes += ev == "pass"
            out.append(dict(row_id=row, layer=int(r.layer), card_type=r.relation_type, event=ev))
            cards = d.ranked(art)
            if key == "bored" and (len(rated) >= 3 or passes >= 2):
                break
        hist.append(set(rated))
    return pd.DataFrame(out)


own, same = [], []
for key in ("expert", "beginner", "curious", "artist", "bored"):
    paths = {}
    for g in ("on", "off"):
        pid = f"persona_{key}_{g}"
        d = F[F.pid == pid]
        paths[g] = E[(E.pid == pid) & (E.kind == "open")].artwork.tolist()
        assert len(paths[g]) == 10
        own.append(dict(persona=key, grp=g, **mix(d), u_last=d.u_eff.iloc[-1]))
    p = P.loc[f"persona_{key}_on"]
    ans = (int(p.q1), int(p.q2), int(p.q3))
    chk = replay(key, paths["on"], ans, True)              # must reproduce the logged ON run exactly
    logged = F[F.pid == f"persona_{key}_on"]
    assert chk.row_id.tolist() == logged.row_id.astype(int).tolist() and chk.event.tolist() == logged.event.tolist()
    off = replay(key, paths["on"], ans, False)
    same += [dict(persona=key, grp="on", **mix(chk)), dict(persona=key, grp="off, same artworks", **mix(off))]
    print(key, "shared artworks ON/OFF:", len(set(paths["on"]) & set(paths["off"])))
pd.DataFrame(own).to_csv(RES / "persona_summary.csv", index=False)
pd.DataFrame(same).to_csv(RES / "persona_same_path.csv", index=False)
print(pd.DataFrame(own).round(2).to_string())
print(pd.DataFrame(same).to_string())
