# Final model on the survey (real ratings, 88 clean respondents)

The 6 survey artworks were not used for tuning. `*` = 95% bootstrap CI of the paired difference excludes 0. With 5 cards per list even a random order scores high NDCG@5, so read the differences.

## a) Personalised, n = 0 (each respondent's list vs their own ratings)

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | dNDCG@3 | MAP@3 | dMAP@3 | Spearman |
|---|---|---|---|---|---|---|---|
| Final model | 0.955 [0.948, 0.962] | +0.000 [+0.000, +0.000] | 0.902 | +0.000 [+0.000, +0.000] | 0.738 | +0.000 [+0.000, +0.000] | 0.132 |
| Final, u0 = 1 for everyone | 0.954 [0.946, 0.961] | -0.001 [-0.002, -0.000]* | 0.900 | -0.002 [-0.003, -0.000]* | 0.733 | -0.004 [-0.009, +0.000] | 0.120 |
| Old model | 0.957 [0.951, 0.963] | +0.002 [-0.002, +0.006] | 0.897 | -0.004 [-0.010, +0.001] | 0.731 | -0.007 [-0.023, +0.010] | 0.091 |
| Final, old onboarding formula | 0.955 [0.948, 0.962] | +0.000 [-0.000, +0.001] | 0.904 | +0.002 [-0.001, +0.006] | 0.740 | +0.002 [-0.007, +0.012] | 0.136 |
| Final, u0 = 2 for everyone | 0.956 [0.949, 0.963] | +0.001 [+0.000, +0.002]* | 0.906 | +0.004 [+0.000, +0.008]* | 0.750 | +0.012 [+0.001, +0.024]* | 0.147 |
| Final, rank prior | 0.954 [0.946, 0.961] | -0.001 [-0.003, -0.000]* | 0.894 | -0.008 [-0.011, -0.004]* | 0.727 | -0.010 [-0.019, -0.001]* | 0.094 |
| Final, full ArtEmis prior (pow 1) | 0.955 [0.948, 0.962] | -0.000 [-0.000, +0.000] | 0.902 | -0.000 [-0.000, +0.000] | 0.738 | +0.000 [-0.001, +0.001] | 0.132 |
| Final, old hub dampening (beta 1) | 0.954 [0.947, 0.961] | -0.001 [-0.001, -0.000]* | 0.895 | -0.006 [-0.009, -0.004]* | 0.723 | -0.014 [-0.021, -0.008]* | 0.098 |
| Final, no hub dampening (beta 0) | 0.954 [0.946, 0.961] | -0.001 [-0.003, +0.001] | 0.899 | -0.003 [-0.005, +0.000] | 0.732 | -0.006 [-0.017, +0.004] | 0.141 |
| Final - depth term (prior only) | 0.955 [0.948, 0.962] | +0.000 [-0.001, +0.001] | 0.901 | -0.001 [-0.004, +0.003] | 0.740 | +0.003 [-0.006, +0.011] | 0.124 |
| Baseline: most-linked (S_deg) | 0.942 [0.930, 0.953] | -0.013 [-0.021, -0.005]* | 0.873 | -0.028 [-0.044, -0.012]* | 0.676 | -0.061 [-0.106, -0.017]* | 0.069 |
| Baseline: random order | 0.946 [0.939, 0.953] | -0.009 [-0.013, -0.005]* | 0.876 | -0.025 [-0.034, -0.017]* | 0.678 | -0.059 [-0.084, -0.035]* | 0.002 |
| Final v1 (no type prior) | 0.958 [0.951, 0.964] | +0.003 [+0.001, +0.004]* | 0.903 | +0.001 [-0.001, +0.004] | 0.748 | +0.010 [+0.001, +0.019]* | 0.132 |

## b) Start-level rule: chosen on half of the respondents, checked on the other half

| Rule | NDCG@5 tune half | NDCG@5 test half | dNDCG@5 test vs final (shifted) | MAP@3 test half |
|---|---|---|---|---|
| Final model | 0.9567 | 0.9533 | +0.000 [+0.000, +0.000] | 0.746 |
| Final, u0 = 1 for everyone | 0.9563 | 0.9519 | -0.001 [-0.002, -0.000]* | 0.740 |
| Final, old onboarding formula | 0.9563 | 0.9546 | +0.001 [+0.000, +0.002]* | 0.759 |
| Final, u0 = 2 for everyone | 0.9574 | 0.9550 | +0.002 [+0.000, +0.003]* | 0.761 |

Best rule on the tuning half: **Final, u0 = 2 for everyone**.

## c) Group view (one order per artwork vs the mean rating, 6 artworks, no CI)

| Variant | NDCG@5 | NDCG@3 | MAP@3 | Spearman |
|---|---|---|---|---|
| Final model | 0.990 | 0.980 | 1.000 | 0.450 |
| Final, u0 = 1 for everyone | 0.990 | 0.980 | 1.000 | 0.450 |
| Old model | 0.994 | 0.979 | 0.926 | 0.617 |
| Final, old onboarding formula | 0.990 | 0.980 | 1.000 | 0.450 |
| Final, u0 = 2 for everyone | 0.992 | 0.986 | 1.000 | 0.650 |
| Final, rank prior | 0.990 | 0.979 | 0.944 | 0.433 |
| Final, full ArtEmis prior (pow 1) | 0.990 | 0.980 | 1.000 | 0.450 |
| Final, old hub dampening (beta 1) | 0.989 | 0.973 | 0.944 | 0.400 |
| Final, no hub dampening (beta 0) | 0.988 | 0.977 | 0.944 | 0.433 |
| Final - depth term (prior only) | 0.990 | 0.981 | 0.944 | 0.550 |
| Baseline: most-linked (S_deg) | 0.979 | 0.955 | 0.898 | -0.183 |
| Final v1 (no type prior) | 0.992 | 0.982 | 0.944 | 0.533 |

## d) Feedback replay with the final model (artworks 2-6, NDCG@5 on gains rating - 1)

| Variant | NDCG@5 [95% CI] | d vs no feedback [95% CI] |
|---|---|---|
| Final + feedback (depth + type + motifs) | 0.928 [0.916, 0.939] | +0.0028 [+0.0003, +0.0055]* |
| Final, no feedback | 0.925 [0.913, 0.937] | +0.0000 [+0.0000, +0.0000] |
| Final + feedback, no lambda decay | 0.926 [0.913, 0.938] | +0.0008 [-0.0016, +0.0034] |
| Final + feedback, - node motifs | 0.927 [0.915, 0.939] | +0.0018 [+0.0007, +0.0029]* |
| Final + feedback, - type taste | 0.926 [0.914, 0.937] | +0.0003 [-0.0015, +0.0024] |
