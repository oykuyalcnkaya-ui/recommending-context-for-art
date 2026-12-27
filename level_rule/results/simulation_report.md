# User simulation with the final model (behaviour check of the adaptive parts)

600 simulated users, each a noisy copy of one of 88 real survey respondents (real onboarding answers, true depth and type taste from their own ratings), clicking cards with probabilities built from Wikipedia clickstream appeal. Depth-taste strength LAYER_BETA = 2.0. n = 0..15. `*` = 95% bootstrap CI of the paired difference vs the final model excludes 0. This is a behaviour check, not a relevance result: the relevance results are the clickstream and the survey.

Respondents' preferred depth u* (from their ratings by layer): mean 1.89, range 1.24-2.51; 24% beginner, 69% intermediate, 7% advanced.

## NDCG@5 by window

| Variant | n = 0 | n = 1-15 [95% CI] | d n = 1-15 | d n = 1-5 | d n = 11-15 |
|---|---|---|---|---|---|
| Final model | 0.828 | 0.856 [0.849, 0.863] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| No feedback (u0 only) | 0.828 | 0.829 [0.821, 0.837] | -0.027 [-0.030, -0.023]* | -0.014 [-0.017, -0.012]* | -0.037 [-0.043, -0.031]* |
| Proposed level rule | 0.828 | 0.849 [0.843, 0.856] | -0.006 [-0.008, -0.005]* | -0.001 [-0.001, -0.000]* | -0.011 [-0.015, -0.008]* |

## NDCG@5 (n = 1-15) by the simulated user's true level

| Variant | beginner | intermediate | advanced |
|---|---|---|---|
| Final model | 0.910 (144) | 0.853 (416) | 0.691 (40) |
| No feedback (u0 only) | 0.879 (144) | 0.829 (416) | 0.647 (40) |
| Proposed level rule | 0.902 (144) | 0.847 (416) | 0.687 (40) |

Motif recovery (final model, after 16 artworks): 57% of the learned top-10 motif nodes are in the user's favourite region (chance about 2%).

## Assumptions to state in the report

- Per-movement offsets of the true level (sd 0.3) and node taste (3 favourite nodes + 25 neighbours) are not measurable in the survey or the clickstream; they are assumptions, kept small.
- Gains combine clickstream appeal, depth fit and type taste multiplicatively; weights were set before running and not tuned to make any variant win.
- Survey answers are never simulated: the survey file is only read.
