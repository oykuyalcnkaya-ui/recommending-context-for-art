# Survey ablation (ground truth = survey ratings)

107 respondents, 30 cards on 6 artworks. Relevant for MAP = rating >= 4. 2000 bootstrap resamples over respondents. `*` = 95% CI of the paired difference excludes 0.
Feedback replay: OFF (every artwork ranked at n = 0, so the feedback / lambda-decay switches are left out).

## 1. Respondents

By u0 level: {'novice': 43, 'intermediate': 52, 'advanced': 12}. Mean u0 = 1.82.

## 2. Agreement (Krippendorff's alpha, ordinal)

| Group | Raters | alpha | 95% CI |
|---|---|---|---|
| all | 107 | 0.019 | [0.004, 0.037] |
| novice | 43 | 0.020 |  |
| intermediate | 52 | 0.013 |  |
| advanced | 12 | -0.023 |  |

## 3a. Personalised ablation (each respondent's own u0 vs their own ratings)

| Variant | NDCG@5 [95% CI] | ΔNDCG@5 vs full | NDCG@3 | ΔNDCG@3 | MAP@3 | ΔMAP@3 | Spearman | Type entropy top-3 |
|---|---|---|---|---|---|---|---|---|
| Full model | 0.963 [0.956, 0.968] | +0.000 [+0.000, +0.000] | 0.913 | +0.000 [+0.000, +0.000] | 0.770 | +0.000 [+0.000, +0.000] | 0.059 | 1.58 |
| - Text similarity | 0.964 [0.958, 0.970] | +0.001 [-0.001, +0.004] | 0.918 | +0.005 [+0.001, +0.009] * | 0.783 | +0.013 [-0.001, +0.027] | 0.095 | 1.47 |
| - PPR | 0.962 [0.956, 0.968] | -0.001 [-0.001, +0.000] | 0.912 | -0.000 [-0.003, +0.002] | 0.767 | -0.002 [-0.010, +0.005] | 0.043 | 1.58 |
| - Hub dampening | 0.965 [0.959, 0.971] | +0.003 [+0.001, +0.004] * | 0.917 | +0.005 [+0.002, +0.008] * | 0.782 | +0.013 [+0.003, +0.023] * | 0.124 | 1.58 |
| - ArtEmis type prior | 0.963 [0.956, 0.969] | +0.000 [-0.001, +0.001] | 0.914 | +0.001 [-0.002, +0.004] | 0.768 | -0.001 [-0.010, +0.007] | 0.066 | 1.58 |
| - 2-hop/era down-weighting | 0.962 [0.956, 0.968] | -0.000 [-0.001, +0.000] | 0.913 | +0.000 [-0.002, +0.002] | 0.767 | -0.003 [-0.007, +0.001] | 0.052 | 1.58 |
| Min-max prior (not rank) | 0.964 [0.958, 0.970] | +0.001 [-0.001, +0.004] | 0.916 | +0.003 [-0.001, +0.006] | 0.775 | +0.005 [-0.003, +0.014] | 0.092 | 1.58 |
| - Onboarding (u0 = 2) | 0.962 [0.956, 0.968] | -0.000 [-0.003, +0.002] | 0.914 | +0.001 [-0.003, +0.004] | 0.763 | -0.006 [-0.022, +0.007] | 0.055 | 1.58 |
| - Depth term (prior only) | 0.964 [0.957, 0.969] | +0.001 [-0.001, +0.004] | 0.914 | +0.001 [-0.003, +0.005] | 0.773 | +0.004 [-0.007, +0.015] | 0.086 | 1.58 |
| - Prior (depth only) | 0.961 [0.953, 0.968] | -0.002 [-0.005, +0.001] | 0.912 | -0.001 [-0.009, +0.006] | 0.762 | -0.007 [-0.032, +0.016] | 0.089 | 1.40 |
| - Generic-hub rule | 0.962 [0.955, 0.968] | -0.001 [-0.002, -0.000] * | 0.910 | -0.003 [-0.005, -0.001] * | 0.766 | -0.003 [-0.009, +0.001] | 0.042 | 1.58 |
| - MMR (no penalty, no cap) | 0.962 [0.955, 0.968] | -0.001 [-0.001, -0.000] * | 0.912 | -0.001 [-0.003, +0.001] | 0.765 | -0.004 [-0.010, +0.001] | 0.048 | 1.52 |
| - Type cap (penalty only) | 0.963 [0.956, 0.968] | +0.000 [+0.000, +0.000] | 0.913 | +0.000 [+0.000, +0.000] | 0.770 | +0.000 [+0.000, +0.000] | 0.059 | 1.58 |
| - Type penalty (cap only) | 0.962 [0.955, 0.968] | -0.001 [-0.001, -0.000] * | 0.912 | -0.001 [-0.003, +0.001] | 0.765 | -0.004 [-0.010, +0.001] | 0.048 | 1.52 |
| Baseline: most-linked (S_deg) | 0.952 [0.941, 0.962] | -0.011 [-0.018, -0.003] * | 0.896 | -0.017 [-0.032, -0.003] * | 0.729 | -0.040 [-0.084, +0.004] | 0.065 | 1.58 |

NDCG@5 by respondent level (does u0 help each group?):

| Variant | novice | intermediate | advanced |
|---|---|---|---|
| Full model | 0.957 | 0.967 | 0.961 |
| - Text similarity | 0.960 | 0.968 | 0.961 |
| - PPR | 0.957 | 0.967 | 0.958 |
| - Hub dampening | 0.956 | 0.973 | 0.966 |
| - ArtEmis type prior | 0.957 | 0.968 | 0.964 |
| - 2-hop/era down-weighting | 0.957 | 0.968 | 0.960 |
| Min-max prior (not rank) | 0.957 | 0.970 | 0.963 |
| - Onboarding (u0 = 2) | 0.955 | 0.968 | 0.962 |
| - Depth term (prior only) | 0.956 | 0.970 | 0.963 |
| - Prior (depth only) | 0.954 | 0.966 | 0.963 |
| - Generic-hub rule | 0.957 | 0.967 | 0.956 |
| - MMR (no penalty, no cap) | 0.957 | 0.967 | 0.960 |
| - Type cap (penalty only) | 0.957 | 0.967 | 0.961 |
| - Type penalty (cap only) | 0.957 | 0.967 | 0.960 |
| Baseline: most-linked (S_deg) | 0.943 | 0.961 | 0.945 |

## 3b. Group ablation (one order per artwork vs the mean rating)

Relevant for MAP here = mean rating >= 3.5.

| Variant | NDCG@5 | NDCG@3 | MAP@3 | Spearman |
|---|---|---|---|---|
| Full model | 0.991 | 0.979 | 0.898 | 0.567 |
| - Text similarity | 0.992 | 0.983 | 0.898 | 0.600 |
| - PPR | 0.991 | 0.979 | 0.898 | 0.500 |
| - Hub dampening | 0.997 | 0.987 | 0.944 | 0.700 |
| - ArtEmis type prior | 0.991 | 0.980 | 0.898 | 0.600 |
| - 2-hop/era down-weighting | 0.992 | 0.980 | 0.898 | 0.567 |
| Min-max prior (not rank) | 0.993 | 0.981 | 0.926 | 0.550 |
| - Depth term (prior only) | 0.993 | 0.980 | 0.944 | 0.450 |

Only 6 artworks, so 3b has no CI; read it next to 3a.

## Limits

- Each variant can only re-order the 5 surveyed cards per artwork. It cannot judge cards outside the survey.
- With 5 cards per list even a random order scores high NDCG@5; compare variants with the paired differences, not raw values.
- With few respondents per level, the per-level columns are indicative only.
