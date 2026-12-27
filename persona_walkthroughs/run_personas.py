"""Scripted persona walkthroughs of the 10-artwork study flow, feedback ON and OFF.

Runs the unchanged study backend in this process (no network) on a fresh SQLite file.
    python run_personas.py --app /path/to/baglam_app --out results
Rules: persona_rules.md. These rows are personas, NOT participants: never merge them into the study export.
"""
import argparse
import io
import os
import random
import sys
import tempfile
import types
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--app", required=True)
ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "results"))
args = ap.parse_args()
OUT = Path(args.out)
OUT.mkdir(parents=True, exist_ok=True)
os.environ.pop("DATABASE_URL", None)                    # never a hosted database
os.environ.pop("BAGLAM_EXPORT_TOKEN", None)
os.environ["BAGLAM_DB"] = str(Path(tempfile.mkdtemp()) / "personas.db")
os.environ["BAGLAM_NO_FETCH"] = "1"
sys.path.insert(0, str(Path(args.app) / "demo" / "backend"))
import pandas as pd                                     # noqa: E402
from fastapi.testclient import TestClient               # noqa: E402
import app as A                                         # noqa: E402

START = random.Random(2026).choice([q for q in A.CURATED if q in A.ART_INDEX])


def expert(c, h):
    if c["generic"]:
        return "pass"
    return {1: "too_basic", 2: "just_right", 3: "deep_dive"}[c["layer"]]


def beginner(c, h):
    return "just_right" if c["layer"] == 1 else "need_basics"


def curious(c, h):
    return "just_right" if c["generic"] else "deep_dive"


def artist_stories(c, h):
    return {"Artist": "deep_dive", "CulturalInfluence": "just_right"}.get(c["type"], "pass")


def bored(c, h):
    return "pass" if h and c["type"] in h[-1] else "just_right"


PERSONAS = {   # key: (name, q1, q2, q3, rule, leaves early)
    "expert": ("Art expert", 3, 1, 3, expert, False),
    "beginner": ("Complete beginner", 1, 0, 1, beginner, False),
    "curious": ("Curious beginner", 1, 0, 1, curious, False),
    "artist": ("Artist stories only", 2, 0, 1, artist_stories, False),
    "bored": ("Easily bored", 2, 0, 2, bored, True),
}


def ok(r):
    r.raise_for_status()
    return r.json()


class WholeId(str):
    """The app keeps the first 10 characters of an id; keep the whole persona id instead."""
    def __getitem__(self, _):
        return str(self)


def play(cl, key, grp):
    name, q1, q2, q3, rule, leaves = PERSONAS[key]
    # fixed first artwork and a readable id; the app's own draws are otherwise random
    A.random = types.SimpleNamespace(choice=lambda _: START)
    A.uuid = types.SimpleNamespace(uuid4=lambda: types.SimpleNamespace(hex=WholeId(f"persona_{key}_{grp}")))
    st = ok(cl.post("/study/start", json=dict(nickname=f"PERSONA {name}", q1=q1, q2=q2, q3=q3, force_group=grp)))
    pid, art, hist = st["pid"], st["start"], []
    while True:
        r = ok(cl.get("/study/recommend", params=dict(pid=pid, artwork=art)))
        rated, passes = [], 0
        while r["cards"]:
            c = dict(r["cards"][0])
            c["generic"] = bool(A.model.generic[c["row"]])
            ev = rule(c, hist)
            rated.append(c["type"])
            passes += ev == "pass"
            r = ok(cl.post("/study/feedback", json=dict(pid=pid, artwork=art, row=c["row"], event=ev)))
            if leaves and r["cards"] and (len(rated) >= 3 or passes >= 2):
                ok(cl.post("/study/skip", json=dict(pid=pid, artwork=art)))
                break
        hist.append(set(rated))
        if r["state"]["study"]["done"]:
            break
        art = r["state"]["next"]["qid"]
    ok(cl.post("/study/finish", json=dict(pid=pid, comment="Scripted persona, not a participant")))


with TestClient(A.app, headers={"user-agent": "scripted-persona"}) as cl:
    for key in PERSONAS:
        for grp in ("on", "off"):
            play(cl, key, grp)
    for t in ("participants", "events"):
        d = pd.read_csv(io.StringIO(cl.get(f"/export/{t}.csv").text))
        d.insert(1, "is_persona", 1)
        d.to_csv(OUT / f"persona_{t}.csv", index=False)
print("start", START, A.CSV_TITLE.get(START))
