# Final model and user simulation (2026-12-20)

Code (all new, standalone; no earlier file was changed):
`final_model.py` (final settings + prior), `final_tune_confirm.py` (tuning + clickstream), `final_survey_confirm.py` (survey), `final_simulation.py` (simulated users). Full tables are in `results/`.

## 1. What changed in the model

| Part | Old model | Final model | Why |
|---|---|---|---|
| Prior normalisation | rank percentile | min-max | asked for; after the other changes rank and min-max score the same (difference ±0.003, not significant) |
| ArtEmis type prior | w_ArtEmis(type) | dropped (power 0) | the best tuning setting has it at 0; full prior costs -0.039 NDCG@5 and half costs -0.017 on the held-out half |
| Hub dampening | beta 1 | beta 0.75 | best on the tuning half; removing it hurts clicks (-0.010*) and survey (-0.004*) |
| Start level, no answers | 2 | 1 (beginner) | anonymous readers behave like beginners: u = 2 costs -0.039* |
| Start level, with onboarding | formula (1-3) | formula squeezed into 1-2: 1 + (formula - 1)/2 | it ties for best on half the survey respondents and beats u0 = 1 on the other half (+0.001*). The old formula wins there by +0.001 but loses -0.030 in the simulation |

How it was tuned: 120 settings on a random half of the clickstream artworks (514 artworks; the 6 survey artworks were kept out), then checked on the held-out half (520 artworks).

## 2. Clickstream (main relevance result, held-out half)

| View | Final | Old | Difference |
|---|---|---|---|
| COMBINED (520 artworks) | 0.914 | 0.705 | +0.209* |
| ALL_ML clicks only, 17 languages (351) | 0.913 | 0.677 | +0.236* |
| ALL English clicks (311) | 0.928 | 0.704 | +0.224* |
| LINKED (134) | 0.944 | 0.813 | +0.132* |
| LINKED, position-adjusted (134) | 0.936 | 0.822 | +0.114* |

On all 1,034 artworks the final model scores 0.920 (old 0.708, the same number as the earlier run). On the clicks-only views it now matches or beats the "article link order" reference: 0.913 vs 0.909 on ALL_ML, and 0.936 vs 0.908 on position-adjusted LINKED. Text similarity is still the most important part (-0.115* without it). The depth term now helps (-0.017* when it is removed). Removing MMR raises NDCG@5 by +0.004 but lowers type entropy from 2.20 to 2.00, so MMR stays in as a diversity choice.

## 3. Survey (88 respondents, real ratings, human validation)

The final model scores NDCG@5 0.956, the old model 0.954 (difference -0.002, CI includes 0). Both clearly beat a random order (-0.010*) and most-linked (-0.015*). Removing hub dampening hurts (-0.004*), and so does removing the depth term (-0.002*). Rater agreement is low (alpha 0.03), so the survey cannot separate small changes.

In the feedback replay (artworks 2-6), feedback gives no gain with the final model (0.927 either way). The earlier +0.004 was measured with the old model. One possible reason is that the stronger prior leaves less room to improve.

## 4. Simulation (behaviour check, 600 users, n = 0-15)

The simulated users are built from real data. Each one is a noisy copy of a real survey respondent: their real onboarding answers, plus depth and type taste taken from their own ratings. They click cards with probabilities based on clickstream appeal. Node taste and per-movement offsets are assumptions. No survey answers are simulated.

| Variant | NDCG@5, n = 1-15 | Difference vs final [95% CI] |
|---|---|---|
| Final model | 0.837 | |
| No feedback | 0.795 | -0.042 [-0.046, -0.038]* |
| No lambda decay | 0.825 | -0.011 [-0.014, -0.009]* |
| No depth learning | 0.829 | -0.008 [-0.010, -0.005]* |
| No type taste | 0.821 | -0.016* |
| No node motifs | 0.821 | -0.015* |
| No per-movement offset | 0.837 | -0.000 (no effect) |
| Onboarding: u0 = 1 for all | 0.838 | +0.001 (same) |
| Onboarding: old formula | 0.807 | -0.030* |
| Onboarding: u0 = 2 for all | 0.793 | -0.044* |
| Old model, with feedback | 0.782 | -0.055* |

The gap between full feedback and no feedback grows with n: -0.022 over n = 1-5 and -0.057 over n = 11-15. Motif recovery is 55% (chance is about 2%).

Sensitivity to how strongly users care about depth (LAYER_BETA 1 / 2 / 3, in `results/simulation_sensitivity/`): the feedback, lambda decay, type taste and motif results hold at every setting. Depth learning helps only when depth taste is moderate or strong (2 or 3). At 1 it slightly hurts (+0.004 without it).

## 5. Limits to state

- Onboarding answers do not predict the respondents' own depth preference (shown earlier: rho -0.06). The onboarding result in the simulation therefore mostly reflects that starting low is safer.
- The per-movement offset shows no benefit in the simulation.
- The feedback step sizes were not tuned.
- The simulation is a behaviour check. The relevance claims rest on the clickstream (main result) and the survey (human validation).

## 6. Sensitivity of the simulation (added 2026-12-21)

Code: `final_sim_sensitivity.py`. Tables: `results/sensitivity/`. Each scenario changes one assumption of the simulation and reruns the same paired comparison with 300 users. The other settings stay at their baseline values (noise 0.10, node-taste weight 1, proportional clicks, feedback steps x1, LAYER_BETA 2, favourite share 0.6).

**Paragraph for the report.** The adaptive gains do not depend on one particular simulation setup. We tested 15 scenarios. They vary the share of random feedback (0 to 40%), how strongly users prefer their favourite graph region (none to strong), the click model (proportional, position-biased, sharp or greedy), the feedback step sizes (halved or doubled), how strongly users care about depth, and how often users visit artworks near their favourite nodes. In every scenario the full feedback loop beat the no-feedback version (+0.027 to +0.055 NDCG@5 over n = 1-15). Type taste (+0.010 to +0.017) and node motifs (+0.004 to +0.024) helped in every scenario as well. All of these gains have 95% CIs that exclude 0. The motif gain shrinks to +0.004 when users have no node taste, and it grows with stronger node taste. This is the expected pattern, so the motif gain is not an artefact. λ decay helped in 14 of 15 scenarios. The exception is when users care little about depth (LAYER_BETA 1): there λ decay gives +0.003 (not significant) and depth learning slightly hurts (-0.004). Depth adaptation therefore pays off only for users with a clear depth preference.

| Scenario | Final NDCG@5 | Feedback (all) | λ decay | Depth learning | Type taste | Node motifs | Motif recovery |
|---|---|---|---|---|---|---|---|
| Baseline | 0.836 | +0.043* | +0.013* | +0.010* | +0.014* | +0.015* | 56% |
| Noise 0.00 | 0.840 | +0.047* | +0.013* | +0.012* | +0.014* | +0.016* | 57% |
| Noise 0.25 | 0.831 | +0.038* | +0.010* | +0.008* | +0.012* | +0.013* | 52% |
| Noise 0.40 | 0.828 | +0.035* | +0.009* | +0.008* | +0.013* | +0.013* | 49% |
| Node taste off | 0.858 | +0.032* | +0.009* | +0.011* | +0.015* | +0.004* | 48% |
| Node taste weak (0.5) | 0.849 | +0.039* | +0.011* | +0.011* | +0.014* | +0.011* | 53% |
| Node taste strong (2) | 0.815 | +0.052* | +0.016* | +0.011* | +0.015* | +0.024* | 59% |
| Clicks: position-biased | 0.838 | +0.045* | +0.013* | +0.012* | +0.014* | +0.015* | 56% |
| Clicks: sharp (gain^3) | 0.844 | +0.051* | +0.015* | +0.013* | +0.017* | +0.018* | 60% |
| Clicks: greedy | 0.846 | +0.053* | +0.016* | +0.014* | +0.017* | +0.019* | 59% |
| Feedback steps x0.5 | 0.827 | +0.034* | +0.011* | +0.008* | +0.010* | +0.013* | 55% |
| Feedback steps x2 | 0.838 | +0.045* | +0.006* | +0.008* | +0.016* | +0.017* | 56% |
| Depth taste weak (LAYER_BETA 1) | 0.843 | +0.027* | +0.003 | -0.004* | +0.012* | +0.015* | 55% |
| Depth taste strong (LAYER_BETA 3) | 0.816 | +0.055* | +0.017* | +0.019* | +0.016* | +0.017* | 56% |
| Favourite share 0.3 | 0.836 | +0.038* | +0.013* | +0.013* | +0.016* | +0.008* | 44% |

Cells give the NDCG@5 gain of each part (full model minus the version without that part). `*` means the 95% bootstrap CI over users excludes 0. Chance-level motif recovery is about 2%.
