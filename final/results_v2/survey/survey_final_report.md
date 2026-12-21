# Final model on the survey (real ratings, 88 clean respondents)

The 6 survey artworks were not used for tuning. `*` = 95% bootstrap CI of the paired difference excludes 0. With 5 cards per list even a random order scores high NDCG@5, so read the differences.

## a) Personalised, n = 0 (each respondent's list vs their own ratings)

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | dNDCG@3 | MAP@3 | dMAP@3 | Spearman |
|---|---|---|---|---|---|---|---|
| Final model | 0.953 [0.944, 0.960] | +0.000 [+0.000, +0.000] | 0.893 | +0.000 [+0.000, +0.000] | 0.717 | +0.000 [+0.000, +0.000] | 0.092 |
| Final, u0 = 1 for everyone | 0.952 [0.943, 0.959] | -0.001 [-0.002, -0.000]* | 0.892 | -0.002 [-0.003, -0.000]* | 0.712 | -0.005 [-0.010, -0.000]* | 0.079 |
| Old model | 0.954 [0.948, 0.961] | +0.002 [-0.003, +0.007] | 0.894 | +0.001 [-0.006, +0.008] | 0.725 | +0.008 [-0.013, +0.031] | 0.059 |
| Final, old onboarding formula | 0.953 [0.945, 0.961] | +0.000 [-0.000, +0.001] | 0.896 | +0.003 [-0.001, +0.007] | 0.722 | +0.005 [-0.004, +0.014] | 0.101 |
| Final, u0 = 2 for everyone | 0.954 [0.946, 0.961] | +0.001 [+0.000, +0.002]* | 0.897 | +0.004 [+0.000, +0.008]* | 0.728 | +0.012 [+0.000, +0.023]* | 0.106 |
| Final, rank prior | 0.951 [0.943, 0.959] | -0.001 [-0.003, +0.000] | 0.891 | -0.002 [-0.006, +0.002] | 0.718 | +0.002 [-0.008, +0.011] | 0.073 |
| Final, full ArtEmis prior (pow 1) | 0.954 [0.947, 0.961] | +0.002 [-0.000, +0.004] | 0.895 | +0.002 [-0.000, +0.004] | 0.724 | +0.007 [-0.003, +0.017] | 0.098 |
| Final, old hub dampening (beta 1) | 0.952 [0.944, 0.960] | -0.000 [-0.000, +0.000] | 0.893 | -0.000 [-0.000, +0.000] | 0.716 | -0.001 [-0.003, +0.000] | 0.091 |
| Final, no hub dampening (beta 0) | 0.954 [0.946, 0.961] | +0.001 [+0.001, +0.002]* | 0.899 | +0.006 [+0.004, +0.009]* | 0.732 | +0.016 [+0.009, +0.022]* | 0.143 |
| Final - depth term (prior only) | 0.952 [0.944, 0.960] | -0.000 [-0.001, +0.001] | 0.892 | -0.001 [-0.004, +0.003] | 0.719 | +0.002 [-0.007, +0.011] | 0.076 |
| Baseline: most-linked (S_deg) | 0.942 [0.930, 0.953] | -0.011 [-0.019, -0.003]* | 0.873 | -0.020 [-0.036, -0.004]* | 0.677 | -0.040 [-0.081, +0.003] | 0.065 |
| Baseline: random order | 0.946 [0.939, 0.953] | -0.006 [-0.011, -0.002]* | 0.876 | -0.017 [-0.026, -0.009]* | 0.678 | -0.038 [-0.060, -0.016]* | 0.002 |
| Final v1 (no type prior) | 0.956 [0.950, 0.963] | +0.004 [+0.001, +0.007]* | 0.896 | +0.003 [-0.000, +0.007] | 0.733 | +0.016 [+0.001, +0.032]* | 0.095 |

## b) Start-level rule: chosen on half of the respondents, checked on the other half

| Rule | NDCG@5 tune half | NDCG@5 test half | dNDCG@5 test vs final (shifted) | MAP@3 test half |
|---|---|---|---|---|
| Final model | 0.9538 | 0.9513 | +0.000 [+0.000, +0.000] | 0.723 |
| Final, u0 = 1 for everyone | 0.9534 | 0.9499 | -0.001 [-0.002, -0.000]* | 0.717 |
| Final, old onboarding formula | 0.9534 | 0.9526 | +0.001 [+0.000, +0.003]* | 0.738 |
| Final, u0 = 2 for everyone | 0.9545 | 0.9530 | +0.002 [+0.000, +0.003]* | 0.738 |

Best rule on the tuning half: **Final, u0 = 2 for everyone**.

## c) Group view (one order per artwork vs the mean rating, 6 artworks, no CI)

| Variant | NDCG@5 | NDCG@3 | MAP@3 | Spearman |
|---|---|---|---|---|
| Final model | 0.987 | 0.971 | 0.944 | 0.367 |
| Final, u0 = 1 for everyone | 0.987 | 0.971 | 0.944 | 0.367 |
| Old model | 0.989 | 0.974 | 0.898 | 0.567 |
| Final, old onboarding formula | 0.987 | 0.971 | 0.944 | 0.367 |
| Final, u0 = 2 for everyone | 0.989 | 0.977 | 0.944 | 0.567 |
| Final, rank prior | 0.988 | 0.970 | 0.889 | 0.367 |
| Final, full ArtEmis prior (pow 1) | 0.989 | 0.973 | 0.944 | 0.400 |
| Final, old hub dampening (beta 1) | 0.987 | 0.971 | 0.944 | 0.367 |
| Final, no hub dampening (beta 0) | 0.988 | 0.977 | 0.944 | 0.433 |
| Final - depth term (prior only) | 0.988 | 0.972 | 0.889 | 0.433 |
| Baseline: most-linked (S_deg) | 0.979 | 0.955 | 0.898 | -0.183 |
| Final v1 (no type prior) | 0.991 | 0.975 | 0.889 | 0.400 |

## d) Feedback replay with the final model (artworks 2-6, NDCG@5 on gains rating - 1)

| Variant | NDCG@5 [95% CI] | d vs no feedback [95% CI] |
|---|---|---|
| Final + feedback (depth + type + motifs) | 0.924 [0.910, 0.937] | +0.0023 [-0.0004, +0.0052] |
| Final, no feedback | 0.921 [0.907, 0.935] | +0.0000 [+0.0000, +0.0000] |
| Final + feedback, no lambda decay | 0.922 [0.908, 0.935] | +0.0007 [-0.0019, +0.0036] |
| Final + feedback, - node motifs | 0.923 [0.909, 0.937] | +0.0018 [+0.0007, +0.0030]* |
| Final + feedback, - type taste | 0.921 [0.907, 0.934] | -0.0003 [-0.0024, +0.0019] |
