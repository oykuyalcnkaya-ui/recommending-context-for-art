# ==============================================================================
# CELL O — FEEDBACK LOOP WITH GRAPH MOTIFS (roadmap step 2, design C, chosen 2026-12-20)
#
# Run from the notebook folder (needs ablation_study.py in the same folder or in ../ablation):
#   %run feedback_motifs.py --cards phase1_phase2_clean_1200artworks.csv \
#        --responses responses.csv --survey-cards survey_cards_30_tr_v2.csv
#
# It does NOT change any earlier cell. It reuses the data loading and prior from ablation_study.py
# (= cells H + J + K) and adds:
#
#   1. Session loop. A Session holds one user's state and does: recommend(artwork) -> user reacts
#      to a card -> feedback(card, event) -> remaining unseen cards are re-ranked -> next_artwork().
#      Cards already shown are never shown again (seen-card filter).
#   2. Five feedback events with separate meanings:
#        need_basics  depth -1                      (card was too deep)
#        too_basic    depth +1                      (card was too shallow)
#        just_right   depth nudged toward card layer, small + for its type and node
#        deep_dive    "more like this": depth nudge like just_right, + type taste, ++ node motif
#        pass         "not for me": no depth change, - type taste, - node motif, card hidden
#   3. Type taste p_type: one number per context type, learned from deep_dive / pass.
#   4. Graph motifs: context nodes the user dives into (or passes on) seed a personalised PageRank
#      over the artwork-context graph (generic hubs such as oil paint / canvas are left out of the
#      walk). Cards whose node is close to the liked nodes get a boost on LATER artworks; the boost
#      weight grows with the amount of evidence. top_motifs() lists what was learned and
#      explain(card) names the liked node behind a boost (for the demo's "why it's here" line).
#
#   Score = lambda(n) * S_prior + (1 - lambda(n)) * S_depth             (as in cell K)
#         + TAU_TYPE * p_type[type]                                    (type taste)
#         + mu(evidence) * motif_norm                                  (graph motif)
#         - REPEAT_PEN * [node already shown on an earlier artwork]
#   then greedy MMR with the type penalty / cap from cell K.
#
# Tests:
#   A. Survey replay (needs --responses). Each respondent starts at their own u0 (S1-S3) and goes
#      through the 6 artworks in form order. Before each artwork, the 5 survey cards are ranked
#      with the current state and compared to that respondent's ratings (NDCG@5). Then the ratings
#      become feedback events:   5 -> deep_dive, 4 -> just_right, 3 -> none,
#      1-2 -> need_basics on L3, too_basic on L1, pass on L2 and on generic hubs (oil paint, canvas).
#      Variants switch parts off; paired bootstrap over respondents (artworks 2-6).
#   B. Simulation check for node motifs (the survey's 6 artworks share few nodes, so the node part
#      is mainly checked here). Simulated users have a hidden level, 2 favourite types and 3
#      favourite nodes; NDCG@5 against their hidden taste for n = 0..15, plus how many of the
#      learned top-10 motif nodes are in the user's favourite region (motif recovery).
#
# Outputs (in --out, default feedback_out/):
#   replay_per_artwork.csv, replay_summary.csv, sim_by_n.csv, sim_summary.csv,
#   feedback_report.md, replay_ndcg_by_position.png, sim_ndcg_by_n.png
# ==============================================================================
import argparse
import os
import re
import sys

import numpy as np
import pandas as pd

_here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
for _p in (_here, os.path.join(_here, "..", "ablation"), os.getcwd()):
    if os.path.exists(os.path.join(_p, "ablation_study.py")) and _p not in sys.path:
        sys.path.insert(0, _p)
try:
    from ablation_study import FULL, load_cards, prior_scores, lam_of, u0_formula
except ImportError:
    sys.exit("feedback_motifs.py needs ablation_study.py (cell N) in the same folder.")

# ------------------------------------------------------------------ settings
K = 5
SEED = 2026
N_BOOT = 1000

DEPTH_STEP = {"need_basics": -1.0, "too_basic": 1.0, "just_right": "nudge", "deep_dive": "nudge", "pass": 0.0}
TYPE_STEP = {"need_basics": 0.0, "too_basic": 0.0, "just_right": 0.1, "deep_dive": 0.3, "pass": -0.2}
NODE_STEP = {"need_basics": 0.0, "too_basic": 0.0, "just_right": 0.5, "deep_dive": 1.0, "pass": -0.5}
EVENTS = list(DEPTH_STEP)

MODEL = dict(
    FULL,
    type_taste=True, tau_type=0.15, p_clip=1.0,
    motifs=True, mu_max=0.25, mu_scale=3.0,   # mu = mu_max * (1 - exp(-evidence / mu_scale))
    ppr_restart=0.35,                          # chance the walk jumps back to a liked node
    neg_weight=0.5,                            # how strongly passed nodes push neighbours down
    repeat_pen=0.10,
    feedback=True,
)

VARIANTS = {
    "Full (C: depth + type + motifs)": {},
    "- Node motifs (B)": {"motifs": False},
    "- Type taste": {"type_taste": False},
    "- Repeat penalty": {"repeat_pen": 0.0},
    "Depth only (A)": {"motifs": False, "type_taste": False},
    "No feedback (u0 only)": {"feedback": False},
    "Prior only": {"feedback": False, "lam_fixed": 1.0},
}


# ------------------------------------------------------------------ model (graph + prior)
class MotifModel:
    """Everything that is the same for all users: cards, prior, and the motif graph."""

    def __init__(self, df, cfg=None):
        self.cfg = dict(MODEL, **(cfg or {}))
        self.df = df
        self.prior = prior_scores(df, self.cfg)
        self.layer = df["layer"].to_numpy(float)
        self.type_id, self.types = pd.factorize(df["relation_type"])
        self.generic = df["generic_hub"].to_numpy(bool)
        self.rows = {a: idx.to_numpy() for a, idx in df.groupby("artwork_qid").groups.items()}
        self.art_mov = df.groupby("artwork_qid")["movement"].first().to_dict()
        self.node_id, self.nodes = pd.factorize(df["context_qid"])
        self.node_label = df.groupby("context_qid")["context_label"].first().to_dict()
        self.key = {(a, c): i for i, (a, c) in enumerate(zip(df["artwork_qid"], df["context_qid"]))}
        self._build_ppr()

    def _build_ppr(self):
        """M[j, :] = personalised PageRank over context nodes when the walk restarts at node j.
        One step = context -> artwork -> context. Generic hubs are not used as stepping stones,
        and busy nodes are damped like the hub rule of the prior."""
        art_id, _ = pd.factorize(self.df["artwork_qid"])
        keep = ~self.generic
        nA, nC = art_id.max() + 1, len(self.nodes)
        B = np.zeros((nA, nC))
        B[art_id[keep], self.node_id[keep]] = 1.0
        deg = B.sum(axis=0)
        damp = 1.0 / (1 + np.log1p(deg)) ** self.cfg["hub_beta"]
        Bc = B * damp                                     # walking into a busy node is less likely
        P_ca = B.T / np.maximum(B.sum(axis=0)[:, None], 1)
        P_ac = Bc / np.maximum(Bc.sum(axis=1, keepdims=True), 1e-12)
        P = P_ca @ P_ac                                   # context -> context, rows sum to 1 (or 0)
        c = 1 - self.cfg["ppr_restart"]
        self.M = self.cfg["ppr_restart"] * np.linalg.inv(np.eye(nC) - c * P)
        self.M[deg == 0] = 0.0                            # isolated / generic nodes spread nothing

    def session(self, answers=None, u0=None, cfg=None):
        return Session(self, answers=answers, u0=u0, cfg=cfg)


# ------------------------------------------------------------------ one user's session
class Session:
    def __init__(self, model, answers=None, u0=None, cfg=None):
        self.m = model
        self.cfg = dict(model.cfg, **(cfg or {}))
        if u0 is None:
            u0 = u0_formula(*answers) if (answers is not None and self.cfg["onboarding"]) else 2.0
        self.u_global = float(u0)
        self.delta = {}                                  # per-movement offset
        self.p_type = np.zeros(len(model.types))
        self.node_w = {}                                 # node index -> weight (+ liked, - passed)
        self.evidence = 0.0
        self.seen = set()                                # card rows already shown
        self.seen_nodes_before = set()                   # nodes shown on EARLIER artworks
        self._nodes_this_art = set()
        self.n = 0
        self.log = []

    # --- state helpers
    def u_eff(self, art):
        return float(np.clip(self.u_global + self.delta.get(self.m.art_mov.get(art, "unknown"), 0.0), 1, 3))

    def motif_vector(self):
        if not self.cfg["motifs"] or not self.node_w:
            return None
        idx = np.fromiter(self.node_w, int)
        w = np.fromiter(self.node_w.values(), float)
        pos, neg = np.clip(w, 0, None), np.clip(-w, 0, None)
        v = np.zeros(self.m.M.shape[1])
        if pos.sum() > 0:
            v += (pos / pos.sum()) @ self.m.M[idx]
        if neg.sum() > 0:
            v -= self.cfg["neg_weight"] * (neg / neg.sum()) @ self.m.M[idx]
        return v

    # --- scoring
    def score_parts(self, art, candidates=None):
        """Score of every candidate card of `art` (default: all unseen cards), with its parts."""
        m, cfg = self.m, self.cfg
        rows = m.rows[art] if candidates is None else np.asarray(candidates)
        if candidates is None:
            rows = np.array([r for r in rows if r not in self.seen], int)
        lam = lam_of(cfg, self.n)
        ue = self.u_eff(art)
        depth = np.exp(-((m.layer[rows] - ue) ** 2) / (2 * cfg["sigma_l"] ** 2))
        if cfg["generic_rule"]:
            depth = np.where(m.generic[rows], 0.0, depth)
        base = lam * m.prior[rows] + (1 - lam) * depth
        taste = cfg["tau_type"] * self.p_type[m.type_id[rows]] if cfg["type_taste"] else np.zeros(len(rows))
        motif = np.zeros(len(rows))
        v = self.motif_vector()
        if v is not None:
            raw = v[m.node_id[rows]]
            raw = np.where(m.generic[rows], 0.0, raw)
            # scale by the strongest NEIGHBOUR anywhere in the graph (not by these candidates), so an
            # artwork far from everything the user liked gets ~0 instead of a full-size boost.
            # The liked nodes themselves are clipped to 1.
            others = np.delete(np.abs(v), list(self.node_w))
            scale = others.max() if others.size else 0.0
            raw = np.clip(raw / scale, -1, 1) if scale > 0 else raw * 0
            if scale > 0:
                mu = cfg["mu_max"] * (1 - np.exp(-self.evidence / cfg["mu_scale"]))
                motif = mu * raw
        repeat = np.array([cfg["repeat_pen"] if m.node_id[r] in self.seen_nodes_before else 0.0 for r in rows])
        return pd.DataFrame(dict(row=rows, prior=m.prior[rows], depth=depth, base=base, taste=taste,
                                 motif=motif, repeat=-repeat, score=base + taste + motif - repeat))

    def rank(self, art, candidates=None, k=None):
        """Greedy MMR (cell K) over the scored candidates. Returns rows in order."""
        parts = self.score_parts(art, candidates)
        if parts.empty:
            return np.array([], int), parts
        rows, s = parts["row"].to_numpy(), parts["score"].to_numpy()
        types = self.m.type_id[rows]
        k = len(rows) if k is None else min(k, len(rows))
        counts = np.zeros(len(self.m.types), int)
        alive = np.ones(len(rows), bool)
        order = []
        while len(order) < k:
            n_same = counts[types]
            allowed = alive & (n_same < self.cfg["max_per_type"])
            if not allowed.any():
                allowed = alive
            b = int(np.argmax(np.where(allowed, s - self.cfg["gamma_div"] * n_same, -np.inf)))
            order.append(b)
            counts[types[b]] += 1
            alive[b] = False
        return rows[order], parts.set_index("row").loc[rows[order]].reset_index()

    def recommend(self, art, k=K, candidates=None, mark_seen=True):
        rows, parts = self.rank(art, candidates, k)
        if mark_seen:
            self.seen.update(int(r) for r in rows)
            self._nodes_this_art.update(int(self.m.node_id[r]) for r in rows)
        df = self.m.df.loc[rows, ["artwork_qid", "context_qid", "context_label", "relation_type", "layer"]]
        return pd.concat([df.reset_index(drop=True), parts.drop(columns="row")], axis=1).assign(row=rows)

    # --- feedback
    def feedback(self, row, event):
        if event is None:
            return
        if event not in DEPTH_STEP:
            raise ValueError(f"unknown event {event!r}; use one of {EVENTS}")
        m, cfg = self.m, self.cfg
        row = int(row)
        art = m.df.at[row, "artwork_qid"]
        self.seen.add(row)
        self.log.append(dict(n=self.n, row=row, event=event))
        if not cfg["feedback"]:
            return
        L, ue = m.layer[row], self.u_eff(art)
        step = 0.5 * (L - ue) if DEPTH_STEP[event] == "nudge" else DEPTH_STEP[event]
        mov = m.art_mov.get(art, "unknown")
        self.delta[mov] = self.delta.get(mov, 0.0) + cfg["eta_local"] * step
        self.u_global = float(np.clip(self.u_global + cfg["eta_global"] * step, 1, 3))
        t = m.type_id[row]
        self.p_type[t] = np.clip(self.p_type[t] + TYPE_STEP[event], -cfg["p_clip"], cfg["p_clip"])
        if NODE_STEP[event] and not m.generic[row]:
            j = int(m.node_id[row])
            self.node_w[j] = self.node_w.get(j, 0.0) + NODE_STEP[event]
            self.evidence += abs(NODE_STEP[event])

    def next_artwork(self):
        self.n += 1
        self.seen_nodes_before |= self._nodes_this_art
        self._nodes_this_art = set()

    # --- reading the learned state
    def top_motifs(self, k=10):
        v = self.motif_vector()
        out = {"u_global": round(self.u_global, 2),
               "type_taste": {self.m.types[i]: round(p, 2) for i, p in enumerate(self.p_type) if p}}
        if v is not None:
            top = np.argsort(-v)[:k]
            out["motif_nodes"] = [(self.m.node_label.get(self.m.nodes[j], self.m.nodes[j]), round(v[j], 4))
                                  for j in top if v[j] > 0]
        return out

    def explain(self, row, min_share=0.2):
        """The liked node that contributes most to this card's motif boost (None if no boost)."""
        liked = {j: w for j, w in self.node_w.items() if w > 0}
        if not liked or not self.cfg["motifs"]:
            return None
        j_card = self.m.node_id[int(row)]
        parts = self.score_parts(self.m.df.at[int(row), "artwork_qid"], candidates=[int(row)])
        mu = self.cfg["mu_max"] * (1 - np.exp(-self.evidence / self.cfg["mu_scale"]))
        if parts["motif"].iloc[0] < min_share * mu:
            return None                                  # boost too small to mention
        contrib = {j: w * self.m.M[j, j_card] for j, w in liked.items()}
        best = max(contrib, key=contrib.get)
        return self.m.node_label.get(self.m.nodes[best], self.m.nodes[best])


def run_session(model, artworks, react, answers=None, k=K, cfg=None):
    """Generic loop: for each artwork show k cards, ask react(card_row_series) -> event or None."""
    s = model.session(answers=answers, cfg=cfg)
    shown = []
    for art in artworks:
        rec = s.recommend(art, k)
        for _, card in rec.iterrows():
            s.feedback(card["row"], react(card))
        shown.append(rec.assign(n=s.n))
        s.next_artwork()
    return s, pd.concat(shown, ignore_index=True)


# ------------------------------------------------------------------ helpers
def ndcg(gains_in_model_order):
    g = np.asarray(gains_in_model_order, float)
    if len(g) < 2 or np.all(g == g[0]):
        return np.nan                          # all cards rated the same: order carries no information
    disc = 1 / np.log2(np.arange(2, len(g) + 2))
    ideal = (np.sort(g)[::-1] * disc).sum()
    return (g * disc).sum() / ideal if ideal > 0 else np.nan


def boot_ci(v, seed=SEED):
    v = np.asarray(v, float)
    v = v[~np.isnan(v)]
    if len(v) < 2:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    mm = v[rng.integers(0, len(v), (N_BOOT, len(v)))].mean(axis=1)
    return float(np.quantile(mm, 0.025)), float(np.quantile(mm, 0.975))


def rating_to_event(rating, layer, generic):
    if np.isnan(rating):
        return None
    if rating >= 5:
        return "deep_dive"
    if rating >= 4:
        return "just_right"
    if rating >= 3:
        return None
    if generic or layer == 2:
        return "pass"
    return "need_basics" if layer == 3 else "too_basic"


# ------------------------------------------------------------------ test A: survey replay
def load_survey(responses_csv, cards_csv, model, correct_movement="İzlenimcilik"):
    resp = pd.read_csv(responses_csv)
    cards = pd.read_csv(cards_csv)
    code_col = {}
    for col in resp.columns:
        mm = re.search(r"\[(C\d{2})\]", col)
        if mm:
            code_col[mm.group(1)] = col
    cards = cards[cards["card_code"].isin(code_col)].copy()
    cards["row"] = [model.key.get((a, c)) for a, c in zip(cards["artwork_qid"], cards["context_qid"])]
    miss = cards["row"].isna().sum()
    if miss:
        print(f"   {miss} survey cards are not in the cards CSV and are skipped.")
    cards = cards[cards["row"].notna()].astype({"row": int})
    if "artwork_order" not in cards:
        cards["artwork_order"] = pd.factorize(cards["artwork_qid"])[0] + 1
    R = resp[[code_col[c] for c in cards["card_code"]]].apply(pd.to_numeric, errors="coerce")
    R.columns = cards["card_code"].tolist()

    def col_like(n):
        hits = [c for c in resp.columns if re.match(rf"\s*[SQ]{n}[._\s]", c)]
        return resp[hits[0]] if hits else pd.Series([np.nan] * len(resp))

    q1 = col_like(1).astype(str).str.extract(r"^(\d)")[0].astype(float)
    q2 = col_like(2).astype(str).str.strip().str.startswith(correct_movement).astype(int)
    q3 = col_like(3).astype(str).str.extract(r"^(\d)")[0].astype(float)
    u0 = np.clip(0.45 * q1 + 0.25 * (1 + 2 * q2) + 0.30 * q3, 1, 3).fillna(2.0)
    return cards, R, u0.to_numpy()


def survey_replay(model, cards, R, u0):
    arts = cards.sort_values("artwork_order").drop_duplicates("artwork_qid")["artwork_qid"].tolist()
    by_art = {a: g for a, g in cards.groupby("artwork_qid")}
    out = []
    learned = []
    for name, over in VARIANTS.items():
        for i in range(len(R)):
            s = model.session(u0=u0[i], cfg=over)
            for pos, art in enumerate(arts, 1):
                g = by_art[art]
                ratings = dict(zip(g["row"], R.iloc[i][g["card_code"]].to_numpy(float)))
                order, _ = s.rank(art, candidates=g["row"].to_numpy())
                y = np.array([ratings[r] for r in order]) - 1.0       # 1..5 -> gain 0..4
                ok = ~np.isnan(y)
                out.append(dict(variant=name, respondent=i, position=pos, artwork_qid=art,
                                ndcg=ndcg(y[ok]) if ok.sum() >= 2 else np.nan, u_eff=s.u_eff(art)))
                s.seen.update(int(r) for r in g["row"])
                s._nodes_this_art.update(int(model.node_id[r]) for r in g["row"])
                for r in g["row"]:
                    s.feedback(r, rating_to_event(ratings[r], model.layer[r], model.generic[r]))
                s.next_artwork()
                if name == "Full (C: depth + type + motifs)" and pos == len(arts) // 2:
                    # out-of-sample check: type taste learned on the first half of the artworks vs
                    # the type this respondent rated highest (above their own mean) on the second half
                    late = cards["artwork_order"].rank(method="dense") > len(arts) // 2
                    rr = R.iloc[i].to_numpy(float)[late.to_numpy()]
                    t_mean = pd.Series(rr - np.nanmean(rr)).groupby(
                        model.type_id[cards["row"].to_numpy()[late.to_numpy()]]).mean()
                    learned.append(dict(respondent=i, best_rated_type=model.types[t_mean.idxmax()]
                                        if t_mean.notna().any() and np.nanstd(rr) > 0 else None,
                                        learned_top_type=model.types[int(np.argmax(s.p_type))]
                                        if s.p_type.max() > 0 else None,
                                        n_types_late=int(t_mean.notna().sum())))
    # reference point: a random order of the same 5 cards (mean over 200 shuffles)
    rng = np.random.default_rng(SEED)
    for i in range(len(R)):
        for pos, art in enumerate(arts, 1):
            y = R.iloc[i][by_art[art]["card_code"]].to_numpy(float) - 1.0
            y = y[~np.isnan(y)]
            vals = [ndcg(rng.permutation(y)) for _ in range(200)] if len(y) >= 2 else [np.nan]
            out.append(dict(variant="Random order", respondent=i, position=pos, artwork_qid=art,
                            ndcg=np.nanmean(vals) if not np.all(np.isnan(vals)) else np.nan, u_eff=np.nan))
    per = pd.DataFrame(out)
    return per, pd.DataFrame(learned)


def replay_summary(per):
    ref = "No feedback (u0 only)"
    later = per[per["position"] >= 2]
    piv = later.groupby(["variant", "respondent"])["ndcg"].mean().unstack(0)
    rows = []
    for name in list(VARIANTS) + ["Random order"]:
        v = piv[name]
        d = (piv[name] - piv[ref]).to_numpy()
        lo, hi = boot_ci(v)
        dlo, dhi = boot_ci(d)
        rows.append(dict(variant=name, ndcg_art2_6=v.mean(), ci_low=lo, ci_high=hi,
                         delta_vs_no_feedback=np.nanmean(d), d_ci_low=dlo, d_ci_high=dhi,
                         ndcg_art1=per[(per.variant == name) & (per.position == 1)]["ndcg"].mean()))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ test B: simulation
SIM = dict(users=300, steps=16, noise=0.15, fav_types=2, fav_nodes=3, region_size=25,
           fav_share=0.6, sigma_true=0.5)
SIM_VARIANTS = ["Full (C: depth + type + motifs)", "- Node motifs (B)", "- Type taste",
                "Depth only (A)", "No feedback (u0 only)"]


def make_sim_users(model, seed=SEED):
    rng = np.random.default_rng(seed)
    nodes_ok = np.flatnonzero(model.M.any(axis=1))
    # artworks reachable from each node, to send users to artworks where their motifs show up
    node_arts = model.df.groupby(model.node_id)["artwork_qid"].apply(lambda s: s.unique()).to_dict()
    busy = [j for j in nodes_ok if 3 <= len(node_arts.get(j, [])) <= 150]
    arts = np.array(list(model.rows))
    users = []
    for i in range(SIM["users"]):
        ug = rng.uniform(1, 3)
        answers = (int(np.clip(np.rint(ug + rng.normal(0, .5)), 1, 3)), int(rng.random() < .25 + .3 * (ug - 1)),
                   int(np.clip(np.rint(ug + rng.normal(0, .6)), 1, 3)))
        fav_nodes = rng.choice(busy, SIM["fav_nodes"], replace=False)
        # hidden "region": the user's favourite nodes plus their closest neighbours in the graph
        affinity = model.M[fav_nodes].sum(axis=0)
        region = set(np.argsort(-affinity)[:SIM["region_size"]]) | set(fav_nodes)
        fav_types = rng.choice(len(model.types), SIM["fav_types"], replace=False)
        pool = np.unique(np.concatenate([node_arts[j] for j in fav_nodes]))
        seq = []
        while len(seq) < SIM["steps"]:
            src = pool if rng.random() < SIM["fav_share"] else arts
            a = src[rng.integers(len(src))]
            if a not in seq:
                seq.append(a)
        users.append(dict(uid=i, ug=ug, answers=answers, region=region, fav_types=set(fav_types),
                          seq=seq, rs=int(rng.integers(1 << 31))))
    return users


def sim_gain(model, rows, u):
    L = model.layer[rows]
    fit = np.exp(-((L - u["ug"]) ** 2) / (2 * SIM["sigma_true"] ** 2))
    like = np.array([1.0 * (model.node_id[r] in u["region"]) + 0.5 * (model.type_id[r] in u["fav_types"])
                     for r in rows])
    return fit * (1 + like) / 2.5 * np.where(model.generic[rows], 0.3, 1.0)


def sim_event(model, row, u, rng):
    if rng.random() < SIM["noise"]:
        return EVENTS[rng.integers(len(EVENTS))]
    d = model.layer[row] - u["ug"]
    if d > 0.6:
        return "need_basics"
    if d < -0.6:
        return "too_basic"
    liked = model.node_id[row] in u["region"] or model.type_id[row] in u["fav_types"]
    if liked:
        return "deep_dive"
    return "pass" if rng.random() < 0.5 else "just_right"


def simulate(model, users):
    out, rec_rows = [], []
    for name in SIM_VARIANTS:
        over = VARIANTS[name]
        for u in users:
            rng = np.random.default_rng(u["rs"])
            s = model.session(answers=u["answers"], cfg=over)
            for art in u["seq"]:
                rows_all = model.rows[art]
                rec = s.recommend(art, K)
                rows = rec["row"].to_numpy()
                g = sim_gain(model, rows, u)
                ideal = np.sort(sim_gain(model, rows_all, u))[::-1][:len(rows)]
                disc = 1 / np.log2(np.arange(2, len(rows) + 2))
                out.append(dict(variant=name, uid=u["uid"], n=s.n,
                                ndcg=(g * disc).sum() / (ideal * disc).sum() if ideal.sum() > 0 else np.nan))
                # the user reacts to two of the shown cards
                for r in rng.choice(rows, min(2, len(rows)), replace=False):
                    s.feedback(r, sim_event(model, r, u, rng))
                s.next_artwork()
            if name == SIM_VARIANTS[0]:
                v = s.motif_vector()
                if v is not None:
                    top = np.argsort(-v)[:10]
                    rec_rows.append(dict(uid=u["uid"], motif_recovery=np.mean([j in u["region"] for j in top])))
    sim = pd.DataFrame(out)
    base_rate = np.mean([len(u["region"]) for u in users]) / model.M.shape[0]
    return sim, pd.DataFrame(rec_rows), base_rate


# ------------------------------------------------------------------ plots + report
def plots(per, sim, out):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    cols = {"Full (C: depth + type + motifs)": "#257de0", "- Node motifs (B)": "#f2a600",
            "Depth only (A)": "#00b894", "No feedback (u0 only)": "#f47230", "Prior only": "#999999"}
    for data, x, fname, title, xl in [
            (per, "position", "replay_ndcg_by_position.png", "Survey replay: NDCG@5 by artwork position",
             "artwork position in the survey (feedback from earlier artworks)"),
            (sim, "n", "sim_ndcg_by_n.png", "Simulation: NDCG@5 against hidden taste", "n (artworks seen)")]:
        if data is None or data.empty:
            continue
        fig, ax = plt.subplots(figsize=(7.5, 4))
        for name, c in cols.items():
            d = data[data.variant == name].groupby(x)["ndcg"].mean()
            if len(d):
                ax.plot(d.index, d.values, marker="o", ms=3, lw=1.8, color=c, label=name)
        ax.set_xlabel(xl)
        ax.set_ylabel("NDCG@5")
        ax.set_title(title, loc="left")
        ax.grid(axis="y", color="#e5e5e5")
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, fontsize=8)
        fig.tight_layout()
        fig.savefig(os.path.join(out, fname), dpi=150)
        plt.close(fig)


def fmt(df):
    try:
        return df.to_markdown(index=False, floatfmt=".3f")
    except ImportError:                       # tabulate not installed
        return "```\n" + df.round(3).to_string(index=False) + "\n```"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", default="phase1_phase2_clean_1200artworks.csv")
    ap.add_argument("--responses", default=None, help="Google Form responses CSV")
    ap.add_argument("--survey-cards", default="survey_cards_30_tr_v2.csv")
    ap.add_argument("--out", default="feedback_out")
    ap.add_argument("--sim-users", type=int, default=SIM["users"])
    ap.add_argument("--no-sim", action="store_true")
    args = ap.parse_args(argv)
    SIM["users"] = args.sim_users
    os.makedirs(args.out, exist_ok=True)

    print("1/4 Loading cards and building the motif graph ...")
    model = MotifModel(load_cards(args.cards))
    print(f"   {len(model.df)} cards, {len(model.rows)} artworks, {len(model.nodes)} context nodes")

    report = ["# Feedback loop with graph motifs: test results", ""]
    per = sim = None
    if args.responses:
        print("2/4 Survey replay ...")
        cards, R, u0 = load_survey(args.responses, args.survey_cards, model)
        print(f"   {len(R)} respondents, {len(cards)} cards, {cards['artwork_qid'].nunique()} artworks")
        per, learned = survey_replay(model, cards, R, u0)
        summ = replay_summary(per)
        per.to_csv(os.path.join(args.out, "replay_per_artwork.csv"), index=False)
        summ.to_csv(os.path.join(args.out, "replay_summary.csv"), index=False)
        hit = learned.dropna()
        hit_rate = (hit.best_rated_type == hit.learned_top_type).mean() if len(hit) else np.nan
        chance = (1 / hit["n_types_late"]).mean() if len(hit) else np.nan
        print(summ.round(3).to_string(index=False))
        report += ["## A. Survey replay", "",
                   f"{len(R)} respondents, {cards['artwork_qid'].nunique()} artworks in form order. NDCG@5 of the "
                   "5 survey cards against each respondent's own ratings; artworks 2-6 use feedback from the "
                   "earlier artworks. Delta = paired difference to 'No feedback', 95% bootstrap CI over respondents.",
                   "", fmt(summ), "",
                   f"Type taste learned on the first half of the artworks names the type the respondent "
                   f"rated highest on the second half for {hit_rate:.0%} of {len(hit)} respondents "
                   f"(chance {chance:.0%}).", ""]
    else:
        print("2/4 No --responses given: skipping the survey replay.")

    if not args.no_sim:
        print(f"3/4 Simulation ({SIM['users']} users x {SIM['steps']} artworks) ...")
        users = make_sim_users(model)
        sim, rec, base = simulate(model, users)
        sim.to_csv(os.path.join(args.out, "sim_by_n.csv"), index=False)
        piv = sim[sim.n >= 3].groupby(["variant", "uid"])["ndcg"].mean().unstack(0)
        ref = "No feedback (u0 only)"
        rows = []
        for name in SIM_VARIANTS:
            lo, hi = boot_ci(piv[name])
            dlo, dhi = boot_ci(piv[name] - piv[ref])
            rows.append(dict(variant=name, ndcg_n3_15=piv[name].mean(), ci_low=lo, ci_high=hi,
                             delta_vs_no_feedback=(piv[name] - piv[ref]).mean(), d_ci_low=dlo, d_ci_high=dhi))
        ss = pd.DataFrame(rows)
        ss.to_csv(os.path.join(args.out, "sim_summary.csv"), index=False)
        print(ss.round(3).to_string(index=False))
        mr = rec["motif_recovery"].mean() if len(rec) else np.nan
        print(f"   Motif recovery (top-10 learned nodes in the user's hidden region): {mr:.0%} (chance {base:.1%})")
        report += ["## B. Simulation check (node motifs)", "",
                   f"{SIM['users']} simulated users, {SIM['steps']} artworks each, reacting to 2 cards per artwork "
                   f"with {SIM['noise']:.0%} noise. Mean NDCG@5 for n = 3..15.", "", fmt(ss), "",
                   f"Motif recovery: {mr:.0%} of the learned top-10 motif nodes are in the user's hidden "
                   f"favourite region (chance {base:.1%}).", "",
                   "Caveat: the hidden region is built from the same graph walk the model uses, so this checks "
                   "that the loop recovers graph-shaped taste, not that real people have it. The survey replay "
                   "is the real-data test.", ""]
    print("4/4 Writing report and plots ...")
    plots(per, sim, args.out)
    with open(os.path.join(args.out, "feedback_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(report))
    print(f"Done: {args.out}/feedback_report.md")
    return model


if __name__ == "__main__":
    main()
