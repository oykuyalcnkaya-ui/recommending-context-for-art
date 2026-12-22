"""Storage for the real-user study (A/B test: feedback ON vs OFF).

Two tables:
    participants  one row per person: anonymous id, nickname, group, onboarding answers, end rating
    events        one row per thing that happened: artwork opened, card shown, swipe, artwork skipped, finish

Where the data goes:
    DATABASE_URL set (postgres://... or postgresql://...)  -> Postgres (needs `pip install psycopg[binary]`)
    otherwise                                             -> SQLite file BAGLAM_DB (default data/study.db)

Nothing here knows about the model; app.py calls log_event() / add_participant() and reads events back
with participant_events() to rebuild a session after the server restarted.
"""
import csv
import io
import json
import os
import sqlite3
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
SQLITE_PATH = Path(os.environ.get("BAGLAM_DB", HERE / "data" / "study.db"))

PARTICIPANT_COLS = ["pid", "nickname", "grp", "created_at", "q1", "q2", "q3", "u0", "start_artwork",
                    "finished_at", "usefulness", "comment", "n_artworks", "user_agent"]
EVENT_COLS = ["id", "pid", "grp", "ts", "kind", "art_index", "artwork", "artwork_title", "row_id", "context_qid",
              "context_label", "card_type", "layer", "hop", "rank", "score", "prior", "depth", "taste", "motif",
              "repeat_pen", "lam", "u_eff", "n", "event", "extra"]

_INT = {"q1", "q2", "q3", "usefulness", "n_artworks", "art_index", "row_id", "layer", "hop", "rank", "n"}
_REAL = {"created_at", "finished_at", "u0", "ts", "score", "prior", "depth", "taste", "motif", "repeat_pen",
         "lam", "u_eff"}


def _ddl(pg):
    def coltype(c):
        if c == "id":
            return "SERIAL PRIMARY KEY" if pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
        if c == "pid" :
            return "TEXT"
        return "INTEGER" if c in _INT else ("DOUBLE PRECISION" if pg else "REAL") if c in _REAL else "TEXT"
    p = ", ".join(f"{c} {'TEXT PRIMARY KEY' if c == 'pid' else coltype(c)}" for c in PARTICIPANT_COLS)
    e = ", ".join(f"{c} {coltype(c)}" for c in EVENT_COLS)
    return [f"CREATE TABLE IF NOT EXISTS participants ({p})",
            f"CREATE TABLE IF NOT EXISTS events ({e})",
            "CREATE INDEX IF NOT EXISTS events_pid ON events (pid)"]


class Store:
    def __init__(self):
        self.pg = DATABASE_URL.startswith(("postgres://", "postgresql://"))
        self.lock = threading.Lock()
        if self.pg:
            import psycopg                                   # noqa: WPS433  only needed for Postgres
            self.conn = psycopg.connect(DATABASE_URL, autocommit=True)
            self.where = "Postgres (DATABASE_URL)"
        else:
            SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
            self.conn = sqlite3.connect(SQLITE_PATH, check_same_thread=False, isolation_level=None)
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.where = f"SQLite file {SQLITE_PATH}"
        for sql in _ddl(self.pg):
            self._exec(sql)

    # --- low level
    def _sql(self, sql):
        return sql.replace("?", "%s") if self.pg else sql

    def _exec(self, sql, args=()):
        with self.lock:
            try:
                cur = self.conn.cursor()
                cur.execute(self._sql(sql), args)
                return cur
            except Exception:
                if self.pg and self.conn.closed:             # reconnect after the database dropped us
                    import psycopg
                    self.conn = psycopg.connect(DATABASE_URL, autocommit=True)
                    cur = self.conn.cursor()
                    cur.execute(self._sql(sql), args)
                    return cur
                raise

    def _rows(self, sql, args=()):
        cur = self._exec(sql, args)
        names = [d[0] for d in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]

    # --- participants
    def add_participant(self, **p):
        p.setdefault("created_at", time.time())
        cols = [c for c in PARTICIPANT_COLS if c in p]
        self._exec(f"INSERT INTO participants ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                   [p[c] for c in cols])

    def participant(self, pid):
        rows = self._rows("SELECT * FROM participants WHERE pid = ?", (pid,))
        return rows[0] if rows else None

    def finish(self, pid, usefulness, comment, n_artworks):
        self._exec("UPDATE participants SET finished_at = ?, usefulness = ?, comment = ?, n_artworks = ? "
                   "WHERE pid = ?", (time.time(), usefulness, comment, n_artworks, pid))

    def group_counts(self):
        rows = self._rows("SELECT grp, COUNT(*) AS n FROM participants GROUP BY grp")
        return {r["grp"]: int(r["n"]) for r in rows}

    # --- events
    def log_many(self, events):
        if not events:
            return
        cols = [c for c in EVENT_COLS if c != "id"]
        sql = f"INSERT INTO events ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
        now = time.time()
        rows = []
        for e in events:
            e = dict(e)
            e.setdefault("ts", now)
            if isinstance(e.get("extra"), (dict, list)):
                e["extra"] = json.dumps(e["extra"], ensure_ascii=False)
            rows.append([e.get(c) for c in cols])
        with self.lock:
            cur = self.conn.cursor()
            cur.executemany(self._sql(sql), rows)

    def participant_events(self, pid, kinds=("open", "feedback")):
        marks = ", ".join("?" * len(kinds))
        return self._rows(f"SELECT * FROM events WHERE pid = ? AND kind IN ({marks}) ORDER BY id",
                          (pid, *kinds))

    # --- export
    def csv_text(self, table):
        cols = PARTICIPANT_COLS if table == "participants" else EVENT_COLS
        order = "created_at" if table == "participants" else "id"
        rows = self._rows(f"SELECT {', '.join(cols)} FROM {table} ORDER BY {order}")
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
        return buf.getvalue()

    def summary(self):
        p = self._rows("SELECT grp, COUNT(*) AS n, COUNT(finished_at) AS finished FROM participants GROUP BY grp")
        e = self._rows("SELECT COUNT(*) AS n FROM events")
        return dict(storage=self.where, groups={r["grp"]: dict(n=int(r["n"]), finished=int(r["finished"])) for r in p},
                    events=int(e[0]["n"]))


def _delete(self, pids):
    """Remove participants and all their events (used by the /admin/reset page)."""
    pids = list(pids)
    if not pids:
        return 0
    marks = ", ".join("?" * len(pids))
    self._exec(f"DELETE FROM events WHERE pid IN ({marks})", pids)
    self._exec(f"DELETE FROM participants WHERE pid IN ({marks})", pids)
    return len(pids)


def _participants(self):
    return self._rows("SELECT pid, nickname, grp, created_at, finished_at, n_artworks FROM participants "
                      "ORDER BY created_at")


Store.delete = _delete
Store.participants = _participants
