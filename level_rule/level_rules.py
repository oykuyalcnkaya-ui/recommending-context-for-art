"""PROPOSAL (2026-12-25), not used by the app yet: how one answer moves the user's level.

Current rule: every answer is compared with the card's depth layer. "Good fit" and "More detail" pull the level
halfway towards the card's layer (artist 1, movement/history 2, technique/influence 3).
Proposed rule ("type"): how much an answer says about the level depends on the type of card.

    from level_rules import install
    install(fm)                      # adds cfg["level_rule"]; the default "layer" is exactly today's behaviour
    model.session(u0=..., cfg=dict(level_rule="type"))

Only the level changes. Type taste, graph motifs, the prior and the ranking formula are untouched.
"""
FREE = {"Artist", "HistoricalContext"}     # not knowing one says nothing about the level, even for an expert


def level_step(rule, event, layer, u, ctype, generic):
    """Signed step for the level, before eta_global / eta_local."""
    if event == "pass":
        return 0.0
    if rule == "layer":                                      # today
        return {"need_basics": -1.0, "too_basic": 1.0}.get(event, 0.5 * (layer - u))
    if event == "too_basic":                                 # already knows it: evidence of a higher level
        return 1.0
    if ctype in FREE:                                        # artist, history: everything else is neutral
        return 0.0
    if event == "need_basics":
        return -1.0
    if generic:                                              # oil paint, canvas: basic knowledge, not layer 3
        return 0.5 * (1.0 - u) if event == "just_right" else 0.0
    if ctype == "ArtMovement":                               # the card type that separates levels
        return 0.5 * (layer - u) if event == "just_right" else max(0.0, 0.5 * (layer - u))
    if ctype == "CulturalInfluence" and event == "just_right":
        return 0.0                                           # another artist's name: same logic as Artist
    return max(0.0, 0.5 * (layer - u))                       # other types: liking a card never lowers the level


def install(fm):
    import numpy as np

    old = fm.Session.feedback

    def feedback(self, row, event):
        rule = self.cfg.get("level_rule", "layer")
        if event is None or rule == "layer" or not self.cfg["feedback"]:
            return old(self, row, event)
        m, row = self.m, int(row)
        art = m.df.at[row, "artwork_qid"]
        mov = m.art_mov.get(art, "unknown")
        step = level_step(rule, event, m.layer[row], self.u_eff(art), m.types[m.type_id[row]], m.generic[row])
        u, delta = self.u_global, dict(self.delta)
        old(self, row, event)                                # taste, motifs, seen, log as before
        delta[mov] = delta.get(mov, 0.0) + self.cfg["eta_local"] * step
        self.delta = delta
        self.u_global = float(np.clip(u + self.cfg["eta_global"] * step, 1, 3))

    fm.Session.feedback = feedback
