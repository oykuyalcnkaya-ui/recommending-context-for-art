# ==============================================================================
# CELL M — SURVEY ANALYSIS: Krippendorff's alpha (ordinal) + calibration tables
# Input:  responses.csv   (Google Sheet of responses -> File -> Download -> CSV)
#         survey_cards_45_v2.csv  (from cell L)
# Output: survey_calibration_by_card.csv and printed tables.
# pip install krippendorff scipy scikit-learn
# ==============================================================================
import re
import numpy as np
import pandas as pd
import krippendorff
from scipy.stats import spearmanr
from sklearn.metrics import ndcg_score

RESPONSES_CSV = "responses.csv"
CARDS_CSV = "survey_cards_30_tr_v2.csv"   # shortened survey v2: 6 artworks x 5 cards
N_BOOT = 1000
SEED = 0
CORRECT_MOVEMENT = "İzlenimcilik"   # Turkish form; use "Impressionism" for the English one

resp = pd.read_csv(RESPONSES_CSV)
cards = pd.read_csv(CARDS_CSV)
prior_col = next((c for c in ["S_prior_rank", "S_prior_norm"] if c in cards), None)  # None: skip prior checks

# --- map form columns back to cards with the [Cxx] code in each question title ---
code_col = {}
for col in resp.columns:
    m = re.search(r"\[(C\d{2})\]", col)
    if m:
        code_col[m.group(1)] = col
codes = [c for c in cards["card_code"] if c in code_col]
missing = set(cards["card_code"]) - set(codes)
print(f"{len(resp)} respondents, {len(codes)} card columns found" + (f", MISSING: {sorted(missing)}" if missing else ""))

R = resp[[code_col[c] for c in codes]].apply(pd.to_numeric, errors="coerce").to_numpy(float)  # raters x cards


# --- background -> u0 (same formula as the onboarding assessment) ---
def col_like(n):
    """Background question n, titled 'S1.' (Turkish form) or 'Q1.' (English form)."""
    hits = [c for c in resp.columns if re.match(rf"\s*[SQ]{n}[._\s]", c)]  # 'S1. ...' (form) or 'S1_...' (converted)
    return resp[hits[0]] if hits else pd.Series([np.nan] * len(resp))


q1 = col_like(1).astype(str).str.extract(r"^(\d)")[0].astype(float)
q2 = col_like(2).astype(str).str.strip().str.startswith(CORRECT_MOVEMENT).astype(int)
q3 = col_like(3).astype(str).str.extract(r"^(\d)")[0].astype(float)
u0 = np.clip(0.45 * q1 + 0.25 * (1 + 2 * q2) + 0.30 * q3, 1, 3)
level = pd.cut(u0, [0.99, 1.67, 2.33, 3.01], labels=["novice", "intermediate", "advanced"])
print("Respondents by u0 level:", level.value_counts().sort_index().to_dict())
print(f"Movement quiz correct: {q2.mean():.0%}")


def alpha(M):
    M = M[~np.all(np.isnan(M), axis=1)]
    if M.shape[0] < 2:
        return np.nan
    return krippendorff.alpha(reliability_data=M, level_of_measurement="ordinal")


def boot_ci(M, n=N_BOOT, seed=SEED):
    """95% CI by resampling cards (units) with replacement."""
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        idx = rng.integers(0, M.shape[1], M.shape[1])
        try:
            vals.append(alpha(M[:, idx]))
        except ValueError:  # resample with no variation
            continue
    return np.nanpercentile(vals, [2.5, 97.5])


a = alpha(R)
lo, hi = boot_ci(R)
print(f"\nKrippendorff's alpha (ordinal), all raters: {a:.3f}  95% CI [{lo:.3f}, {hi:.3f}]")
print("  Reading: >= 0.80 reliable, 0.667-0.80 tentative, < 0.667 low agreement")
for lv in ["novice", "intermediate", "advanced"]:
    mask = (level == lv).to_numpy()
    if mask.sum() >= 2:
        print(f"  {lv:<12} n={mask.sum():>2}  alpha = {alpha(R[mask]):.3f}")
    else:
        print(f"  {lv:<12} n={mask.sum():>2}  (need >= 2 raters)")

# --- per-card calibration table ---
ratings = pd.DataFrame(R, columns=codes)
by_card = pd.DataFrame({
    "card_code": codes,
    "n_raters": ratings.notna().sum().values,
    "mean_fit_score": ratings.mean().values,
    "sd": ratings.std().values,
    "pct_useful_4_5": (ratings >= 4).sum().values / ratings.notna().sum().values,
})
for lv in ["novice", "intermediate", "advanced"]:
    by_card[f"mean_{lv}"] = ratings[(level == lv).to_numpy()].mean().values
by_card = cards.drop(columns=[c for c in by_card.columns if c in cards and c != "card_code"]).merge(by_card, on="card_code")  # replace the empty result columns
by_card.to_csv("survey_calibration_by_card.csv", index=False)
print("\nSaved survey_calibration_by_card.csv")

# --- does the prior agree with people? ---
if prior_col is None or by_card[prior_col].isna().any():
    print("\nNo prior score for every card: skipping Spearman / NDCG vs the prior.")
else:
  rho, p = spearmanr(by_card[prior_col], by_card["mean_fit_score"])
  print(f"\nSpearman(mean rating, {prior_col}) over {len(by_card)} cards: rho = {rho:.3f} (p = {p:.3f})")
  ndcg = []
  for q, g in by_card.groupby("artwork_qid"):
      if g["mean_fit_score"].nunique() > 1:
          ndcg.append(ndcg_score([g["mean_fit_score"].to_numpy()], [g[prior_col].to_numpy()]))
  print(f"Mean NDCG@5 of the prior's order vs human ratings, per artwork: {np.mean(ndcg):.3f}")

print("\nMean rating by card type:")
print(by_card.groupby("relation_type")["mean_fit_score"].agg(["mean", "count"]).round(2).sort_values("mean", ascending=False).to_string())
print("\nMean rating by selection slot (top_L1/L2/L3 should beat 'low'):")
if "selection" in by_card:
    print(by_card.groupby("selection")["mean_fit_score"].mean().round(2).to_string())
print("\nMean rating by layer x user level (depth hypothesis: advanced users rate L3 higher):")
print(by_card.groupby("layer")[[f"mean_{lv}" for lv in ["novice", "intermediate", "advanced"]]].mean().round(2).to_string())
