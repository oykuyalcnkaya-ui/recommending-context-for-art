# Paste this as ONE new cell after cell I in exam_main_subject_v2.ipynb.
# Run it, then run cell I again. Don't rerun cell H afterwards (it would reset these settings).

# ==============================================================================
# CELL J — FIXES AFTER THE 1200 RUN (paste after cell I; run J, then run cell I again)
# Works only on the saved CSV + historical_context_1200artworks.csv: no fetching, no PageRank.
#  1. CulturalInfluence too strong (2-hop, rare nodes, high w_ArtEmis): cap its weight, halve 2-hop cards
#  2. Era cards: drop eras that repeat the artwork's own movement; a node that is a HistoricalContext
#     card anywhere is typed HistoricalContext everywhere (e.g. Counter-Reformation); eras rank below events
#  3. lambda(n): 0.85 -> 0.70 at the start, floor 0.15 -> 0.35 (prior keeps some say later on),
#     decay rate 0.25 -> 0.10 so it still falls gradually and reaches the floor at n = 7
#  5. Generic materials on most paintings (oil paint, canvas) get no depth bonus at any level
#     (column generic_hub), so neither beginners nor experts are pushed towards them
#  6. Diversity penalty 0.20 -> 0.30, so a top-5 mixes more context types
#  4. n = 0 example users all got the same #1: rank-based prior (percentile within the artwork) instead of
#     min-max, so one dominant card (usually the Artist) no longer beats depth for every user
# ==============================================================================
W_OVERRIDE = {"CulturalInfluence": 0.30}   # replaces w_ArtEmis for these types
HOP2_FACTOR = 0.5                         # S_prior multiplier for 2-hop cards (reached via the artist)
ERA_FACTOR = 0.7                          # S_prior multiplier for era cards (Tier 2), events stay 1.0
LAMBDA_0, LAMBDA_MIN, DECAY_RATE = 0.70, 0.35, 0.10   # used by lambda_n() from cell H
GENERIC_MATERIAL_SHARE = 0.20             # MaterialTechnique on >= 20% of artworks = generic hub
GAMMA_DIV = 0.30
PRIOR_COL = "S_prior_rank"                # "S_prior_rank" (new) or "S_prior_norm" (old min-max)


def _tokens(s):
    return set(re.findall(r"[a-z]+", str(s).lower())) - {"of", "the", "in", "and", "art", "painting", "period", "style"}


def apply_fixes(df, hc_path):
    df = df.copy()
    hc = pd.read_csv(hc_path) if os.path.exists(hc_path) else pd.DataFrame(columns=["artwork_qid", "context_qid", "tier"])
    era_pairs = set(zip(hc.loc[hc["tier"].str.startswith("tier2"), "artwork_qid"],
                        hc.loc[hc["tier"].str.startswith("tier2"), "context_qid"]))

    # 2a) one type per node: anything that is a HistoricalContext card somewhere is HistoricalContext
    hc_nodes = set(hc["context_qid"]) | set(df.loc[df["relation_type"] == "HistoricalContext", "context_qid"])
    df.loc[df["context_qid"].isin(hc_nodes), "relation_type"] = "HistoricalContext"
    df["layer"] = assign_layers(df)
    mat = df[df["relation_type"] == "MaterialTechnique"].groupby("context_qid")["artwork_qid"].nunique()
    generic = set(mat[mat >= GENERIC_MATERIAL_SHARE * df["artwork_qid"].nunique()].index)
    df["generic_hub"] = df["context_qid"].isin(generic)

    # 2b) drop era cards that repeat one of the artwork's movements ("Baroque" next to "Italian Baroque painting")
    movs = df[df["relation_type"] == "ArtMovement"].groupby("artwork_qid")["context_label"].apply(
        lambda s: [_tokens(x) for x in s]).to_dict()
    is_era = [(a, c) in era_pairs for a, c in zip(df["artwork_qid"], df["context_qid"])]
    dup = [
        era and any(_tokens(lab) and _tokens(lab) <= m for m in movs.get(a, []))
        for era, a, lab in zip(is_era, df["artwork_qid"], df["context_label"])
    ]
    n_drop = int(np.sum(dup))
    df = df[~np.array(dup)].copy()
    is_era = np.array([(a, c) in era_pairs for a, c in zip(df["artwork_qid"], df["context_qid"])])

    # 1) + 2c) weights and multipliers, then recompute the prior
    w = dict(load_artemis_prior()); w.update(W_OVERRIDE)
    df["w_artemis"] = df["relation_type"].map(w).fillna(W_ARTEMIS_FLOOR)
    df["S_hub"] = df["R_base"] / (1 + np.log1p(df["S_deg"])) ** HUB_BETA
    factor = np.where(df["hop_distance"] >= 2, HOP2_FACTOR, 1.0) * np.where(is_era, ERA_FACTOR, 1.0)
    df["S_prior"] = df["w_artemis"] * df["S_hub"] * factor
    g = df.groupby("artwork_qid")["S_prior"]
    df["S_prior_norm"] = (df["S_prior"] - g.transform("min")) / (g.transform("max") - g.transform("min") + 1e-9)
    df["S_prior_rank"] = g.rank(pct=True, method="average")   # 4) percentile within the artwork
    print(f"   Generic materials (no depth bonus): {sorted(df.loc[df['context_qid'].isin(generic), 'context_label'].unique())}")
    print(f"   Dropped {n_drop} era cards that repeated the artwork's movement; "
          f"{len(hc_nodes)} nodes typed HistoricalContext.")
    return df


def recommend(cards, artwork_qid, user, k=5):
    """Same as cell H, but the prior column is PRIOR_COL."""
    c = cards[cards["artwork_qid"] == artwork_qid].copy()
    m = artwork_movement(cards, artwork_qid)
    lam, ue = lambda_n(user["n"]), u_eff(user, m)
    c["S_depth"] = np.exp(-((c["layer"] - ue) ** 2) / (2 * SIGMA_L**2))
    if "generic_hub" in c:
        c.loc[c["generic_hub"], "S_depth"] = 0.0
    c["score_base"] = lam * c[PRIOR_COL] + (1 - lam) * c["S_depth"]
    chosen, used_types, pool = [], set(), c.copy()
    while len(chosen) < k and len(pool):
        adj = pool["score_base"] - GAMMA_DIV * pool["relation_type"].isin(used_types)
        best = adj.idxmax()
        row = pool.loc[best].copy(); row["score"] = adj[best]
        chosen.append(row); used_types.add(row["relation_type"]); pool = pool.drop(index=best)
    out = pd.DataFrame(chosen)
    out.attrs.update({"lambda": lam, "u_eff": ue, "movement": m, "n": user["n"]})
    return out


OUT_CSV = f"phase1_phase2_clean_{N_ARTWORKS}artworks.csv"
cards = apply_fixes(pd.read_csv(OUT_CSV), f"historical_context_{N_ARTWORKS}artworks.csv")
cards.to_csv(OUT_CSV, index=False)
df_clean = cards
print(f"   Saved {OUT_CSV} with the fixes ({len(cards)} cards).")

# Quick checks
share = pd.DataFrame({
    "top3 % (S_prior)": top_k_type_share(cards, "S_prior"),
}).fillna(0.0)
print("\nTop-3 share by relation type after the fixes:\n", share.to_string())
print("\nHistoricalContext cards per artwork:",
      round(cards[cards["relation_type"] == "HistoricalContext"].groupby("artwork_qid").size().mean(), 2))
tops = {}
for name, ans in {"Beginner": (1, 0, 1), "Intermediate": (2, 1, 2), "Advanced": (3, 1, 3)}.items():
    user = new_user(initial_assessment(*ans))
    tops[name] = [recommend(cards, a, user, k=1)["relation_type"].iloc[0] for a in cards["artwork_qid"].unique()]
print("\n#1 card type at n = 0 per example user (share of artworks, %):")
print(pd.DataFrame({k: pd.Series(v).value_counts(normalize=True).mul(100).round(1) for k, v in tops.items()}).fillna(0).to_string())
same = np.mean([len({tops[p][i] for p in tops}) == 1 for i in range(len(tops["Beginner"]))])
print(f"Artworks where all 3 example users get the same #1 type: {same*100:.0f}%")
