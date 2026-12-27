# User simulation with the final model (behaviour check of the adaptive parts)

600 simulated users, each a noisy copy of one of 88 real survey respondents (real onboarding answers, true depth and type taste from their own ratings), clicking cards with probabilities built from Wikipedia clickstream appeal. Depth-taste strength LAYER_BETA = 2.0. n = 0..15. `*` = 95% bootstrap CI of the paired difference vs the final model excludes 0. This is a behaviour check, not a relevance result: the relevance results are the clickstream and the survey.

Respondents' preferred depth u* (from their ratings by layer): mean 1.89, range 1.24-2.51; 24% beginner, 69% intermediate, 7% advanced.

## NDCG@5 by window

| Variant | n = 0 | n = 1-15 [95% CI] | d n = 1-15 | d n = 1-5 | d n = 11-15 |
|---|---|---|---|---|---|
| Final model | 0.815 | 0.843 [0.836, 0.851] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| No feedback (u0 only) | 0.815 | 0.813 [0.805, 0.822] | -0.030 [-0.034, -0.026]* | -0.018 [-0.020, -0.015]* | -0.040 [-0.046, -0.034]* |
| No lambda decay (fixed 0.70) | 0.815 | 0.845 [0.838, 0.853] | +0.002 [-0.000, +0.004] | -0.004 [-0.006, -0.002]* | +0.006 [+0.002, +0.010]* |
| - Depth learning (eta = 0) | 0.815 | 0.838 [0.829, 0.846] | -0.006 [-0.008, -0.003]* | -0.004 [-0.006, -0.002]* | -0.007 [-0.011, -0.002]* |
| - Per-movement offset | 0.815 | 0.844 [0.836, 0.852] | +0.000 [-0.002, +0.002] | -0.001 [-0.003, -0.000]* | +0.002 [-0.001, +0.005] |
| - Type taste | 0.815 | 0.832 [0.824, 0.840] | -0.011 [-0.013, -0.010]* | -0.006 [-0.007, -0.005]* | -0.015 [-0.018, -0.013]* |
| - Node motifs | 0.815 | 0.831 [0.824, 0.839] | -0.012 [-0.014, -0.010]* | -0.009 [-0.011, -0.007]* | -0.015 [-0.019, -0.012]* |
| Onboarding: u0 = 1 for all | 0.812 | 0.840 [0.833, 0.848] | -0.003 [-0.005, -0.001]* | -0.007 [-0.009, -0.005]* | +0.000 [-0.003, +0.003] |
| Onboarding: old formula | 0.813 | 0.825 [0.818, 0.832] | -0.018 [-0.022, -0.014]* | -0.006 [-0.009, -0.003]* | -0.021 [-0.026, -0.016]* |
| Onboarding: u0 = 2 for all | 0.810 | 0.821 [0.814, 0.828] | -0.023 [-0.026, -0.019]* | -0.009 [-0.013, -0.005]* | -0.023 [-0.028, -0.019]* |
| Prior only (no depth, no feedback) | 0.798 | 0.800 [0.792, 0.808] | -0.043 [-0.047, -0.039]* | -0.037 [-0.040, -0.033]* | -0.050 [-0.056, -0.045]* |
| Old model (with feedback) | 0.719 | 0.769 [0.761, 0.777] | -0.074 [-0.081, -0.067]* | -0.092 [-0.100, -0.083]* | -0.058 [-0.065, -0.051]* |
| Final v1 (no type prior), with feedback | 0.781 | 0.825 [0.817, 0.832] | -0.019 [-0.022, -0.016]* | -0.029 [-0.033, -0.025]* | -0.012 [-0.016, -0.008]* |

## NDCG@5 (n = 1-15) by the simulated user's true level

| Variant | beginner | intermediate | advanced |
|---|---|---|---|
| - Depth learning (eta = 0) | 0.897 (131) | 0.844 (415) | 0.643 (54) |
| - Node motifs | 0.898 (131) | 0.835 (415) | 0.644 (54) |
| - Per-movement offset | 0.903 (131) | 0.850 (415) | 0.650 (54) |
| - Type taste | 0.891 (131) | 0.836 (415) | 0.658 (54) |
| Final model | 0.902 (131) | 0.847 (415) | 0.670 (54) |
| Final v1 (no type prior), with feedback | 0.891 (131) | 0.827 (415) | 0.643 (54) |
| No feedback (u0 only) | 0.874 (131) | 0.819 (415) | 0.625 (54) |
| No lambda decay (fixed 0.70) | 0.895 (131) | 0.849 (415) | 0.695 (54) |
| Old model (with feedback) | 0.807 (131) | 0.775 (415) | 0.629 (54) |
| Onboarding: old formula | 0.863 (131) | 0.831 (415) | 0.692 (54) |
| Onboarding: u0 = 1 for all | 0.905 (131) | 0.843 (415) | 0.663 (54) |
| Onboarding: u0 = 2 for all | 0.866 (131) | 0.823 (415) | 0.696 (54) |
| Prior only (no depth, no feedback) | 0.843 (131) | 0.806 (415) | 0.658 (54) |

Motif recovery (final model, after 16 artworks): 56% of the learned top-10 motif nodes are in the user's favourite region (chance about 2%).

## Assumptions to state in the report

- Per-movement offsets of the true level (sd 0.3) and node taste (3 favourite nodes + 25 neighbours) are not measurable in the survey or the clickstream; they are assumptions, kept small.
- Gains combine clickstream appeal, depth fit and type taste multiplicatively; weights were set before running and not tuned to make any variant win.
- Survey answers are never simulated: the survey file is only read.
