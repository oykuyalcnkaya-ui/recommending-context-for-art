# Paste this as ONE new cell after cell J in exam_main_subject_v2.ipynb.
# Run K, then run cell I again.

# ==============================================================================
# CELL K — DIVERSITY FIX (paste after J; run K, then run cell I again)
# Problem: at n = 10 the advanced user got 5 CulturalInfluence cards. The MMR penalty was
# applied, but a flat 0.30 is smaller than the depth bonus a Layer-3 card gets (up to ~0.45),
# so the same type kept winning. Now:
#   - penalty grows with each repeat:  score - GAMMA_DIV * (cards of that type already in the list)
#   - hard cap: at most MAX_PER_TYPE cards of one type in a list (relaxed only if nothing else is left)
# ==============================================================================
MAX_PER_TYPE = 2


def recommend(cards, artwork_qid, user, k=5):
    c = cards[cards["artwork_qid"] == artwork_qid].copy()
    m = artwork_movement(cards, artwork_qid)
    lam, ue = lambda_n(user["n"]), u_eff(user, m)
    c["S_depth"] = np.exp(-((c["layer"] - ue) ** 2) / (2 * SIGMA_L**2))
    if "generic_hub" in c:
        c.loc[c["generic_hub"], "S_depth"] = 0.0
    c["score_base"] = lam * c[PRIOR_COL] + (1 - lam) * c["S_depth"]

    chosen, counts, pool = [], {}, c.copy()
    while len(chosen) < k and len(pool):
        n_same = pool["relation_type"].map(lambda t: counts.get(t, 0))
        allowed = pool[n_same < MAX_PER_TYPE]
        if allowed.empty:            # every remaining card is of a capped type
            allowed = pool
        adj = allowed["score_base"] - GAMMA_DIV * n_same[allowed.index]
        best = adj.idxmax()
        row = pool.loc[best].copy(); row["score"] = adj[best]
        chosen.append(row)
        counts[row["relation_type"]] = counts.get(row["relation_type"], 0) + 1
        pool = pool.drop(index=best)
    out = pd.DataFrame(chosen)
    out.attrs.update({"lambda": lam, "u_eff": ue, "movement": m, "n": user["n"]})
    return out


# Check: largest number of same-type cards in any top-5, per example user and n
for name, ans in {"Beginner": (1, 0, 1), "Intermediate": (2, 1, 2), "Advanced": (3, 1, 3)}.items():
    for n in (0, 10):
        user = new_user(initial_assessment(*ans)); user["n"] = n
        lists = [recommend(cards, a, user, k=5) for a in cards["artwork_qid"].unique()]
        worst = max(r["relation_type"].value_counts().max() for r in lists)
        n_types = np.mean([r["relation_type"].nunique() for r in lists])
        print(f"{name:12s} n={n:2d}: max same-type in a top-5 = {worst} | mean types per top-5 = {n_types:.2f}")
