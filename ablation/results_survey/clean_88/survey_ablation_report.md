# Survey ablation (ground truth = survey ratings)

88 respondents, 30 cards on 6 artworks. Relevant for MAP = rating >= 4. 2000 bootstrap resamples over respondents. `*` = 95% CI of the paired difference excludes 0.
Feedback replay: OFF (every artwork ranked at n = 0, so the feedback / lambda-decay switches are left out).

## 1. Respondents

By u0 level: {'novice': 38, 'intermediate': 41, 'advanced': 9}. Mean u0 = 1.78.

## 2. Agreement (Krippendorff's alpha, ordinal)

| Group | Raters | alpha | 95% CI |
|---|---|---|---|
| all | 88 | 0.034 | [0.010, 0.061] |
| novice | 38 | 0.031 |  |
| intermediate | 41 | 0.030 |  |
| advanced | 9 | 0.009 |  |

## 3a. Personalised ablation (each respondent's own u0 vs their own ratings)

| Variant | NDCG@5 [95% CI] | ΔNDCG@5 vs full | NDCG@3 | ΔNDCG@3 | MAP@3 | ΔMAP@3 | Spearman | Type entropy top-3 |
|---|---|---|---|---|---|---|---|---|
| Full model | 0.954 [0.948, 0.961] | +0.000 [+0.000, +0.000] | 0.894 | +0.000 [+0.000, +0.000] | 0.725 | +0.000 [+0.000, +0.000] | 0.059 | 1.58 |
| - Text similarity | 0.956 [0.949, 0.962] | +0.002 [-0.001, +0.005] | 0.900 | +0.006 [+0.001, +0.011] * | 0.741 | +0.016 [-0.001, +0.031] | 0.095 | 1.47 |
| - PPR | 0.954 [0.947, 0.960] | -0.001 [-0.002, +0.000] | 0.894 | -0.000 [-0.004, +0.003] | 0.722 | -0.003 [-0.012, +0.006] | 0.043 | 1.58 |
| - Hub dampening | 0.958 [0.951, 0.964] | +0.003 [+0.001, +0.005] * | 0.900 | +0.006 [+0.002, +0.010] * | 0.740 | +0.015 [+0.003, +0.027] * | 0.124 | 1.58 |
| - ArtEmis type prior | 0.955 [0.948, 0.961] | +0.000 [-0.001, +0.002] | 0.895 | +0.001 [-0.002, +0.005] | 0.724 | -0.001 [-0.012, +0.009] | 0.066 | 1.58 |
| - 2-hop/era down-weighting | 0.954 [0.948, 0.960] | -0.000 [-0.001, +0.000] | 0.894 | +0.000 [-0.002, +0.002] | 0.722 | -0.003 [-0.009, +0.002] | 0.052 | 1.58 |
| Min-max prior (not rank) | 0.956 [0.950, 0.962] | +0.002 [-0.001, +0.005] | 0.897 | +0.003 [-0.001, +0.008] | 0.731 | +0.006 [-0.004, +0.017] | 0.092 | 1.58 |
| - Onboarding (u0 = 2) | 0.954 [0.948, 0.960] | -0.000 [-0.003, +0.002] | 0.895 | +0.001 [-0.003, +0.005] | 0.718 | -0.007 [-0.025, +0.008] | 0.055 | 1.58 |
| - Depth term (prior only) | 0.956 [0.949, 0.962] | +0.001 [-0.002, +0.005] | 0.895 | +0.001 [-0.004, +0.006] | 0.730 | +0.005 [-0.008, +0.017] | 0.086 | 1.58 |
| - Prior (depth only) | 0.952 [0.944, 0.959] | -0.002 [-0.006, +0.002] | 0.893 | -0.001 [-0.010, +0.008] | 0.716 | -0.009 [-0.037, +0.018] | 0.089 | 1.40 |
| - Generic-hub rule | 0.954 [0.947, 0.960] | -0.001 [-0.002, -0.000] * | 0.891 | -0.003 [-0.006, -0.001] * | 0.721 | -0.004 [-0.011, +0.002] | 0.042 | 1.58 |
| - MMR (no penalty, no cap) | 0.954 [0.947, 0.960] | -0.001 [-0.001, -0.000] * | 0.893 | -0.001 [-0.003, +0.001] | 0.720 | -0.005 [-0.011, +0.001] | 0.048 | 1.53 |
| - Type cap (penalty only) | 0.954 [0.948, 0.961] | +0.000 [+0.000, +0.000] | 0.894 | +0.000 [+0.000, +0.000] | 0.725 | +0.000 [+0.000, +0.000] | 0.059 | 1.58 |
| - Type penalty (cap only) | 0.954 [0.947, 0.960] | -0.001 [-0.001, -0.000] * | 0.893 | -0.001 [-0.003, +0.001] | 0.720 | -0.005 [-0.011, +0.001] | 0.048 | 1.53 |
| Baseline: most-linked (S_deg) | 0.942 [0.930, 0.953] | -0.013 [-0.022, -0.004] * | 0.873 | -0.021 [-0.039, -0.004] * | 0.677 | -0.048 [-0.099, +0.003] | 0.065 | 1.58 |

NDCG@5 by respondent level (does u0 help each group?):

| Variant | novice | intermediate | advanced |
|---|---|---|---|
| Full model | 0.951 | 0.959 | 0.948 |
| - Text similarity | 0.954 | 0.959 | 0.948 |
| - PPR | 0.951 | 0.958 | 0.944 |
| - Hub dampening | 0.950 | 0.965 | 0.955 |
| - ArtEmis type prior | 0.951 | 0.959 | 0.952 |
| - 2-hop/era down-weighting | 0.951 | 0.959 | 0.947 |
| Min-max prior (not rank) | 0.951 | 0.962 | 0.951 |
| - Onboarding (u0 = 2) | 0.950 | 0.959 | 0.950 |
| - Depth term (prior only) | 0.951 | 0.962 | 0.951 |
| - Prior (depth only) | 0.948 | 0.957 | 0.950 |
| - Generic-hub rule | 0.951 | 0.958 | 0.942 |
| - MMR (no penalty, no cap) | 0.951 | 0.958 | 0.947 |
| - Type cap (penalty only) | 0.951 | 0.959 | 0.948 |
| - Type penalty (cap only) | 0.951 | 0.958 | 0.947 |
| Baseline: most-linked (S_deg) | 0.935 | 0.951 | 0.926 |

## 3b. Group ablation (one order per artwork vs the mean rating)

Relevant for MAP here = mean rating >= 3.5.

| Variant | NDCG@5 | NDCG@3 | MAP@3 | Spearman |
|---|---|---|---|---|
| Full model | 0.989 | 0.974 | 0.898 | 0.567 |
| - Text similarity | 0.990 | 0.979 | 0.898 | 0.600 |
| - PPR | 0.988 | 0.974 | 0.898 | 0.500 |
| - Hub dampening | 0.996 | 0.984 | 0.944 | 0.700 |
| - ArtEmis type prior | 0.989 | 0.975 | 0.898 | 0.600 |
| - 2-hop/era down-weighting | 0.989 | 0.975 | 0.898 | 0.567 |
| Min-max prior (not rank) | 0.991 | 0.976 | 0.926 | 0.550 |
| - Depth term (prior only) | 0.991 | 0.974 | 0.889 | 0.450 |

Only 6 artworks, so 3b has no CI; read it next to 3a.

## Limits

- Each variant can only re-order the 5 surveyed cards per artwork. It cannot judge cards outside the survey.
- With 5 cards per list even a random order scores high NDCG@5; compare variants with the paired differences, not raw values.
- With few respondents per level, the per-level columns are indicative only.
