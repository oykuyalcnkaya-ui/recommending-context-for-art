# ==============================================================================
# CELL T - INFLUENCE FIX (paste as one new cell after cells J and K, before cell I)
#
# Rebuilds every 2-hop card from a DIRECTED graph, so a card is an influence only when Wikidata says so
# (Step 5 used an undirected graph and called every painter two steps away an influence). Also brings back
# painters whose names Wikidata stores under "mul" (Durer, Sargent, O'Keeffe).
# Put the folder influence_cards/ (influence_graph.py, rebuild_cards.py, data/) next to the notebook.
# No internet, about 15 seconds. Safe to run twice.
# ==============================================================================
import sys
sys.path.insert(0, "influence_cards")
import rebuild_cards

OUT_CSV = f"phase1_phase2_clean_{N_ARTWORKS}artworks.csv"
cards = rebuild_cards.main(["--old", OUT_CSV, "--out", OUT_CSV, "--extra", "influence_cards/results"])
df_clean = cards
print(cards[cards["relation_type"] == "CulturalInfluence"]["relation_code"].value_counts().to_string())
