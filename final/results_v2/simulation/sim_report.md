# User simulation with the final model (behaviour check of the adaptive parts)

600 simulated users, each a noisy copy of one of 88 real survey respondents (real onboarding answers, true depth and type taste from their own ratings), clicking cards with probabilities built from Wikipedia clickstream appeal. Depth-taste strength LAYER_BETA = 2.0. n = 0..15. `*` = 95% bootstrap CI of the paired difference vs the final model excludes 0. This is a behaviour check, not a relevance result: the relevance results are the clickstream and the survey.

Respondents' preferred depth u* (from their ratings by layer): mean 1.89, range 1.24-2.51; 24% beginner, 69% intermediate, 7% advanced.

## NDCG@5 by window

| Variant | n = 0 | n = 1-15 [95% CI] | d n = 1-15 | d n = 1-5 | d n = 11-15 |
|---|---|---|---|---|---|
| Final model | 0.811 | 0.847 [0.840, 0.855] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| No feedback (u0 only) | 0.811 | 0.821 [0.812, 0.830] | -0.026 [-0.030, -0.023]* | -0.013 [-0.015, -0.011]* | -0.037 [-0.043, -0.032]* |
| No lambda decay (fixed 0.70) | 0.811 | 0.846 [0.839, 0.854] | -0.001 [-0.003, +0.001] | -0.005 [-0.006, -0.003]* | +0.003 [-0.001, +0.007] |
| - Depth learning (eta = 0) | 0.811 | 0.839 [0.831, 0.848] | -0.008 [-0.010, -0.005]* | -0.004 [-0.005, -0.002]* | -0.011 [-0.016, -0.006]* |
| - Per-movement offset | 0.811 | 0.847 [0.839, 0.855] | -0.000 [-0.002, +0.001] | -0.001 [-0.002, -0.000]* | +0.000 [-0.002, +0.003] |
| - Type taste | 0.811 | 0.838 [0.830, 0.846] | -0.009 [-0.011, -0.008]* | -0.004 [-0.005, -0.003]* | -0.013 [-0.016, -0.010]* |
| - Node motifs | 0.811 | 0.836 [0.828, 0.844] | -0.011 [-0.013, -0.010]* | -0.006 [-0.008, -0.004]* | -0.015 [-0.018, -0.012]* |
| Onboarding: u0 = 1 for all | 0.810 | 0.845 [0.837, 0.853] | -0.002 [-0.004, -0.000]* | -0.004 [-0.007, -0.002]* | -0.001 [-0.004, +0.002] |
| Onboarding: old formula | 0.805 | 0.831 [0.824, 0.838] | -0.017 [-0.020, -0.013]* | -0.005 [-0.008, -0.002]* | -0.019 [-0.023, -0.014]* |
| Onboarding: u0 = 2 for all | 0.809 | 0.826 [0.820, 0.833] | -0.021 [-0.024, -0.018]* | -0.007 [-0.011, -0.003]* | -0.021 [-0.026, -0.016]* |
| Prior only (no depth, no feedback) | 0.799 | 0.799 [0.791, 0.808] | -0.048 [-0.052, -0.044]* | -0.037 [-0.040, -0.033]* | -0.058 [-0.064, -0.052]* |
| Old model (with feedback) | 0.720 | 0.782 [0.774, 0.789] | -0.065 [-0.072, -0.058]* | -0.080 [-0.088, -0.071]* | -0.048 [-0.055, -0.041]* |
| Final v1 (no type prior), with feedback | 0.786 | 0.837 [0.829, 0.844] | -0.010 [-0.013, -0.008]* | -0.018 [-0.021, -0.015]* | -0.005 [-0.009, -0.001]* |

## NDCG@5 (n = 1-15) by the simulated user's true level

| Variant | beginner | intermediate | advanced |
|---|---|---|---|
| - Depth learning (eta = 0) | 0.890 (140) | 0.850 (398) | 0.655 (62) |
| - Node motifs | 0.893 (140) | 0.843 (398) | 0.661 (62) |
| - Per-movement offset | 0.897 (140) | 0.856 (398) | 0.677 (62) |
| - Type taste | 0.889 (140) | 0.845 (398) | 0.680 (62) |
| Final model | 0.897 (140) | 0.854 (398) | 0.692 (62) |
| Final v1 (no type prior), with feedback | 0.893 (140) | 0.844 (398) | 0.663 (62) |
| No feedback (u0 only) | 0.874 (140) | 0.832 (398) | 0.629 (62) |
| No lambda decay (fixed 0.70) | 0.890 (140) | 0.852 (398) | 0.710 (62) |
| Old model (with feedback) | 0.815 (140) | 0.790 (398) | 0.655 (62) |
| Onboarding: old formula | 0.861 (140) | 0.839 (398) | 0.706 (62) |
| Onboarding: u0 = 1 for all | 0.902 (140) | 0.851 (398) | 0.679 (62) |
| Onboarding: u0 = 2 for all | 0.858 (140) | 0.833 (398) | 0.713 (62) |
| Prior only (no depth, no feedback) | 0.834 (140) | 0.810 (398) | 0.652 (62) |

Motif recovery (final model, after 16 artworks): 56% of the learned top-10 motif nodes are in the user's favourite region (chance about 2%).

## Assumptions to state in the report

- Per-movement offsets of the true level (sd 0.3) and node taste (3 favourite nodes + 25 neighbours) are not measurable in the survey or the clickstream; they are assumptions, kept small.
- Gains combine clickstream appeal, depth fit and type taste multiplicatively; weights were set before running and not tuned to make any variant win.
- Survey answers are never simulated: the survey file is only read.
