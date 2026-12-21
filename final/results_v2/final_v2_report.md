# Final model v2: click-learned type prior (2026-12-21)

The user chose this change after the baselines check (`results/baselines/baselines_summary.md`). Ranking cards by how often readers click their context type beat the v1 model at n = 0. v1 and all its results stay unchanged in `final_model.py` and `results/`.

Code (all new): `final_model_v2.py` (model), `final_v2_build.py` (learns the type weights and runs the held-out clickstream check), `final_v2_rerun.py` (reruns the unchanged survey, simulation and sensitivity scripts with v2, with v1 added as a paired row). Weights: `final/type_prior_clicks.csv`. Tables are in the subfolders of `results_v2/`.

## 1. What changed

v1 dropped the ArtEmis type prior (power 0) because it did not match what readers do. v2 puts a type prior back, this time learned from readers:

w_click(type) = the mean of gain / (max gain in that artwork) over the tuning-half candidate cards of that type, divided by the largest type mean. Then S_prior_v2 = S_prior_v1 × w_click(type)^1 before the min-max normalisation. Depth term, MMR, λ(n), onboarding and feedback are all unchanged.

The weights come from the tuning half only (514 artworks, seed 2026, the same split as before; the survey artworks are never in it). The power was tuned on that same half: 0 → 0.926, 0.5 → 0.944, **1 → 0.950**, 2 → 0.949, 4 → 0.946.

| Type | Artist | MainSubject | ArtMovement | HistoricalContext | Genre | MaterialTechnique | CulturalInfluence |
|---|---|---|---|---|---|---|---|
| w_click | 1.000 | 0.328 | 0.077 | 0.039 | 0.030 | 0.013 | 0.008 |

## 2. Results, v2 vs v1

| Check | v1 | v2 | Δ v2 − v1 [95% CI] | Wilcoxon p (raw / Holm) |
|---|---|---|---|---|
| Clickstream COMBINED, held-out (520) | 0.914 | **0.938** | +0.024 [+0.014, +0.034] | <0.001 / 0.001 |
| Clickstream ALL_ML, real clicks only (351) | 0.913 | **0.932** | +0.019 [+0.007, +0.032] | 0.024 / 0.20 |
| Clickstream ALL, English (311) | 0.928 | 0.942 | +0.014 [+0.002, +0.027] | 0.16 / 0.96 |
| Clickstream LINKED (134) | 0.944 | 0.951 | +0.006 [−0.013, +0.026] | 0.54 / 1.0 |
| Clickstream LINKED, position-adjusted (134) | 0.936 | 0.932 | −0.004 [−0.024, +0.016] | 0.08 / 0.66 |
| Survey, personalised n = 0 (88 respondents) | 0.956 | 0.953 | −0.004 [−0.007, −0.001]* | |
| Survey feedback replay: gain from feedback | +0.000 | +0.002 (n.s.) | | |
| Simulation n = 1-15 (600 users, both with feedback) | 0.837 | **0.847** | +0.010 [+0.008, +0.013]* | |

Holm = corrected over all 14 rows of that view in `clickstream_v2_report.md`. The bootstrap CI is the paired difference over artworks (or respondents, or users).

## 3. What else moved

- **Clickstream, parts of v2 (COMBINED, held-out):** removing text similarity costs −0.018*. Removing PPR, hub dampening or the depth term now changes almost nothing (within ±0.003). Removing MMR gains +0.008* NDCG, but type entropy drops from 2.19 to 1.96, so MMR stays as a diversity choice.
- **Baselines:** v2 (0.938) now ties the type-popularity baseline (0.942) and the article link order reference (0.939) while keeping its diversity (2.19 vs 1.88). LambdaMART (0.959) is still higher.
- **Survey onboarding:** on the tuning half of respondents the best start rule is now "u0 = 2 for everyone" (+0.002 on the test half). In v1 the shifted formula won. Both differences are tiny.
- **Simulation:** with a better prior there is less left to adapt. The gain from feedback is +0.026* (v1: +0.042), depth learning +0.008*, type taste +0.009*, node motifs +0.011*. λ decay helps only early on (n = 1-5: +0.005*). Over n = 1-15 it is +0.001 (n.s.).
- **Sensitivity (15 scenarios, `results_v2/sensitivity/`):** feedback and type taste help in all 15. Depth learning helps in 14; the exception is weak depth taste (LAYER_BETA 1), where it gives −0.001. Node motifs help in 14 and hurt (−0.005*) when users have no node taste. λ decay is significant in only 7 of 15 scenarios: it helps in 6 and hurts in 1 (LAYER_BETA 1).

## 4. Paragraph for the report

The baseline comparison showed that readers mostly want the artist card first. A type prior learned from reader clicks therefore replaces the ArtEmis type prior that we had dropped. The weights and their single power are learned on the tuning half only. On the held-out half, NDCG@5 rises from 0.914 to 0.938 on the combined label (+0.024, Wilcoxon p < 0.001, Holm-corrected p = 0.001) and from 0.913 to 0.932 on real clicks only (+0.019, 95% CI [+0.007, +0.032], raw p = 0.024, not significant after Holm correction over 14 comparisons). The model now matches the type-popularity baseline and the article's own link order, and it keeps a more varied list (type entropy 2.19 vs 1.88). The gain disappears on the position-adjusted LINKED view (−0.004, n.s.). Part of the type effect is therefore position bias: the artist is usually the first link in the article. On the survey, v2 is slightly worse than v1 (0.953 vs 0.956, −0.004*). Respondents rated "fit" rather than what they would click, and they did not prefer the artist card as strongly. In the simulation, v2 beats v1 (+0.010*), but this is partly circular because the simulated users click in proportion to clickstream appeal. With the stronger prior, the adaptive parts matter less but still help: feedback +0.026*, type taste and node motifs about +0.01* each. λ decay no longer has a clear effect.

## 5. Limits

- The type weights come from Wikipedia readers. That matches the population behaviour, but it may not match the survey's notion of "fit", where v2 is slightly worse.
- The simulation gain over v1 is partly circular: the simulated clicks use clickstream appeal.
- The demo backend (`demo/backend/app.py`) still imports v1. To switch it, import `FINAL_V2, final_prior_v2` from `final_model_v2` instead of `FINAL, final_prior` from `final_model`. This hasn't been done yet.
