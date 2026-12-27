# ArtEmis viewer mentions as an evaluation label

ArtEmis (Contrastive release) holds short sentences in which viewers explain the emotion a painting gives them. For each artwork of our pool that ArtEmis covers, every candidate card is labelled by how many of those sentences mention it (label or alias as a whole word, or MiniLM cosine >= 0.55 to the label/alias). The model is run at n = 0. `*` = 95% bootstrap CI of the paired difference (over artworks) excludes 0.

**Caveat.** The old model's ArtEmis type prior (w_artemis) was estimated from ArtEmis utterances, so the old model and every variant that keeps that prior are partly fitted to this label. Their advantage here is expected, not independent evidence. The final model does not use ArtEmis for scoring.

- Artworks matched to an ArtEmis painting: 355 of 1112 (313 strict title matches); utterances: 1858 (median 3 per artwork).
- Cards of matched artworks: 4734; mentioned at least once: 2.9%; artworks with at least one mentioned card: 89.

## A. Final model vs old model and one-change variants

### MENTION (mention counts, main ArtEmis view): 89 artworks

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | MAP@5 [95% CI] | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|
| Final model | 0.373 [0.305, 0.437] | +0.000 | 0.297 [0.238, 0.358] | +0.000 | 0.434 | 2.16 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.358 [0.286, 0.428] | -0.015 | 0.306 [0.237, 0.372] | +0.009 | 0.464 | 2.26 |
| Final, rank prior | 0.383 [0.318, 0.445] | +0.010 | 0.305 [0.246, 0.364] | +0.007 | 0.440 | 2.14 |
| Final, full ArtEmis prior (pow 1) | 0.495 [0.430, 0.560] | +0.122* | 0.405 [0.339, 0.473] | +0.108* | 0.508 | 2.04 |
| Final, half ArtEmis prior (pow 0.5) | 0.425 [0.359, 0.489] | +0.052* | 0.342 [0.281, 0.405] | +0.045* | 0.463 | 2.10 |
| Final, old hub dampening (beta 1) | 0.372 [0.302, 0.438] | -0.001 | 0.301 [0.239, 0.364] | +0.004 | 0.447 | 2.15 |
| Final, no hub dampening (beta 0) | 0.346 [0.279, 0.411] | -0.027 | 0.278 [0.217, 0.339] | -0.019 | 0.415 | 2.18 |
| Final, start level u=2 | 0.280 [0.216, 0.345] | -0.093* | 0.228 [0.172, 0.287] | -0.069* | 0.405 | 2.25 |
| Final - text similarity | 0.414 [0.351, 0.477] | +0.041 | 0.324 [0.261, 0.388] | +0.026 | 0.449 | 2.18 |
| Final - PPR | 0.343 [0.278, 0.405] | -0.030 | 0.270 [0.213, 0.327] | -0.027* | 0.417 | 2.17 |
| Final - 2-hop/era down-weighting | 0.341 [0.275, 0.403] | -0.032* | 0.269 [0.213, 0.326] | -0.028* | 0.418 | 2.19 |
| Final - MMR (no penalty, no cap) | 0.516 [0.461, 0.569] | +0.143* | 0.401 [0.345, 0.460] | +0.104* | 0.475 | 1.81 |
| Final - depth term (prior only) | 0.295 [0.232, 0.357] | -0.078* | 0.232 [0.178, 0.288] | -0.065* | 0.404 | 2.23 |
| Baseline: random | 0.240 [0.219, 0.262] | -0.133* | 0.181 [0.164, 0.199] | -0.116* | 0.298 | 1.71 |
| Baseline: most-linked (S_deg) | 0.280 [0.236, 0.326] | -0.093* | 0.178 [0.144, 0.215] | -0.119* | 0.248 | 1.85 |
| Reference: article link order | 0.228 [0.179, 0.282] | -0.145* | 0.161 [0.119, 0.205] | -0.137* | 0.282 | 1.90 |

### MENTION, strict artwork matches only: 77 artworks

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | MAP@5 [95% CI] | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|
| Final model | 0.375 [0.306, 0.443] | +0.000 | 0.302 [0.241, 0.367] | +0.000 | 0.440 | 2.15 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.369 [0.291, 0.447] | -0.006 | 0.316 [0.240, 0.393] | +0.014 | 0.473 | 2.25 |
| Final, rank prior | 0.386 [0.319, 0.455] | +0.011 | 0.311 [0.249, 0.374] | +0.009 | 0.447 | 2.13 |
| Final, full ArtEmis prior (pow 1) | 0.493 [0.426, 0.559] | +0.118* | 0.401 [0.335, 0.470] | +0.098* | 0.503 | 2.04 |
| Final, half ArtEmis prior (pow 0.5) | 0.422 [0.353, 0.491] | +0.047* | 0.342 [0.279, 0.408] | +0.040* | 0.465 | 2.10 |
| Final, old hub dampening (beta 1) | 0.373 [0.302, 0.443] | -0.002 | 0.306 [0.242, 0.373] | +0.003 | 0.454 | 2.14 |
| Final, no hub dampening (beta 0) | 0.334 [0.266, 0.403] | -0.041* | 0.272 [0.210, 0.337] | -0.031* | 0.413 | 2.18 |
| Final, start level u=2 | 0.288 [0.219, 0.358] | -0.087* | 0.239 [0.176, 0.304] | -0.064* | 0.415 | 2.24 |
| Final - text similarity | 0.418 [0.348, 0.486] | +0.043 | 0.331 [0.262, 0.402] | +0.028 | 0.461 | 2.17 |
| Final - PPR | 0.340 [0.276, 0.404] | -0.035* | 0.271 [0.211, 0.332] | -0.031* | 0.421 | 2.17 |
| Final - 2-hop/era down-weighting | 0.343 [0.276, 0.408] | -0.032* | 0.272 [0.214, 0.333] | -0.030* | 0.423 | 2.18 |
| Final - MMR (no penalty, no cap) | 0.514 [0.453, 0.570] | +0.139* | 0.403 [0.340, 0.465] | +0.100* | 0.477 | 1.79 |
| Final - depth term (prior only) | 0.301 [0.236, 0.366] | -0.074* | 0.238 [0.180, 0.299] | -0.064* | 0.412 | 2.21 |
| Baseline: random | 0.234 [0.211, 0.257] | -0.141* | 0.176 [0.157, 0.196] | -0.126* | 0.295 | 1.68 |
| Baseline: most-linked (S_deg) | 0.274 [0.226, 0.322] | -0.101* | 0.176 [0.140, 0.217] | -0.127* | 0.247 | 1.83 |
| Reference: article link order | 0.240 [0.185, 0.298] | -0.135* | 0.168 [0.122, 0.216] | -0.134* | 0.280 | 1.89 |

### SEMANTIC (graded MiniLM lift, relevant if lift >= 0.05): 325 artworks

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | MAP@5 [95% CI] | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|
| Final model | 0.525 [0.502, 0.546] | +0.000 | 0.379 [0.348, 0.408] | +0.000 | 0.601 | 2.20 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.526 [0.502, 0.550] | +0.002 | 0.373 [0.344, 0.402] | -0.005 | 0.616 | 2.27 |
| Final, rank prior | 0.525 [0.502, 0.547] | +0.000 | 0.378 [0.349, 0.407] | -0.001 | 0.596 | 2.19 |
| Final, full ArtEmis prior (pow 1) | 0.553 [0.530, 0.575] | +0.028* | 0.402 [0.372, 0.432] | +0.024* | 0.631 | 2.14 |
| Final, half ArtEmis prior (pow 0.5) | 0.540 [0.517, 0.562] | +0.015* | 0.392 [0.362, 0.420] | +0.013* | 0.615 | 2.17 |
| Final, old hub dampening (beta 1) | 0.526 [0.503, 0.548] | +0.001 | 0.381 [0.350, 0.410] | +0.002 | 0.605 | 2.19 |
| Final, no hub dampening (beta 0) | 0.521 [0.498, 0.543] | -0.004 | 0.382 [0.351, 0.412] | +0.003 | 0.588 | 2.20 |
| Final, start level u=2 | 0.478 [0.453, 0.501] | -0.047* | 0.330 [0.301, 0.359] | -0.049* | 0.579 | 2.26 |
| Final - text similarity | 0.546 [0.522, 0.569] | +0.022* | 0.408 [0.377, 0.438] | +0.029* | 0.620 | 2.11 |
| Final - PPR | 0.514 [0.490, 0.535] | -0.011* | 0.368 [0.337, 0.399] | -0.010 | 0.597 | 2.21 |
| Final - 2-hop/era down-weighting | 0.515 [0.491, 0.537] | -0.010* | 0.367 [0.337, 0.397] | -0.011* | 0.591 | 2.21 |
| Final - MMR (no penalty, no cap) | 0.555 [0.531, 0.577] | +0.030* | 0.404 [0.374, 0.435] | +0.026* | 0.600 | 1.90 |
| Final - depth term (prior only) | 0.489 [0.464, 0.512] | -0.036* | 0.341 [0.311, 0.370] | -0.038* | 0.587 | 2.22 |
| Baseline: random | 0.421 [0.407, 0.434] | -0.104* | 0.284 [0.268, 0.300] | -0.095* | 0.521 | 1.66 |
| Baseline: most-linked (S_deg) | 0.477 [0.449, 0.504] | -0.047* | 0.339 [0.308, 0.371] | -0.039 | 0.567 | 1.81 |
| Reference: article link order | 0.420 [0.396, 0.443] | -0.105* | 0.287 [0.260, 0.316] | -0.091* | 0.489 | 1.87 |

## B. Ablation around the old model (cell P variants, u = 2)

### MENTION (mention counts, main ArtEmis view): 89 artworks

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs full | MAP@5 [95% CI] | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|
| Full model | 0.358 [0.286, 0.428] | +0.000 | 0.306 [0.237, 0.372] | +0.000 | 0.464 | 2.26 |
| - Text similarity | 0.416 [0.348, 0.487] | +0.058* | 0.340 [0.273, 0.415] | +0.034 | 0.462 | 2.25 |
| - PPR | 0.302 [0.235, 0.370] | -0.056* | 0.255 [0.192, 0.321] | -0.051* | 0.401 | 2.25 |
| - Hub dampening | 0.374 [0.305, 0.445] | +0.016 | 0.318 [0.252, 0.387] | +0.012 | 0.478 | 2.28 |
| - ArtEmis type prior | 0.287 [0.220, 0.355] | -0.071* | 0.239 [0.178, 0.306] | -0.067* | 0.398 | 2.26 |
| - 2-hop/era down-weighting | 0.326 [0.255, 0.395] | -0.032* | 0.275 [0.209, 0.342] | -0.031* | 0.430 | 2.27 |
| Min-max prior (not rank) | 0.378 [0.305, 0.447] | +0.020 | 0.327 [0.258, 0.396] | +0.021 | 0.499 | 2.21 |
| - MMR (no penalty, no cap) | 0.502 [0.437, 0.563] | +0.144* | 0.406 [0.341, 0.474] | +0.100* | 0.498 | 1.87 |
| - Type cap (penalty only) | 0.358 [0.286, 0.428] | +0.000 | 0.306 [0.237, 0.372] | +0.000 | 0.465 | 2.26 |
| - Type penalty (cap only) | 0.491 [0.425, 0.556] | +0.133* | 0.401 [0.335, 0.470] | +0.095* | 0.495 | 1.95 |
| - Depth term (prior only) | 0.423 [0.350, 0.491] | +0.065* | 0.357 [0.286, 0.425] | +0.051* | 0.511 | 2.18 |
| - Prior (depth only) | 0.246 [0.187, 0.308] | -0.112* | 0.186 [0.134, 0.245] | -0.119* | 0.292 | 2.03 |
| - Generic-hub rule | 0.355 [0.285, 0.424] | -0.003 | 0.304 [0.236, 0.370] | -0.002 | 0.462 | 2.29 |
| Baseline: random | 0.240 [0.219, 0.262] | -0.118* | 0.181 [0.164, 0.199] | -0.125* | 0.298 | 1.71 |
| Baseline: most-linked (S_deg) | 0.280 [0.236, 0.326] | -0.078 | 0.178 [0.144, 0.215] | -0.128* | 0.248 | 1.85 |
| Reference: article link order | 0.228 [0.179, 0.282] | -0.130* | 0.161 [0.119, 0.205] | -0.145* | 0.282 | 1.90 |

### MENTION, strict artwork matches only: 77 artworks

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs full | MAP@5 [95% CI] | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|
| Full model | 0.369 [0.291, 0.447] | +0.000 | 0.316 [0.240, 0.393] | +0.000 | 0.473 | 2.25 |
| - Text similarity | 0.426 [0.350, 0.502] | +0.058* | 0.354 [0.276, 0.428] | +0.038 | 0.483 | 2.24 |
| - PPR | 0.312 [0.238, 0.387] | -0.056* | 0.265 [0.195, 0.337] | -0.051* | 0.408 | 2.24 |
| - Hub dampening | 0.367 [0.293, 0.440] | -0.001 | 0.308 [0.240, 0.381] | -0.008 | 0.468 | 2.28 |
| - ArtEmis type prior | 0.305 [0.230, 0.382] | -0.063* | 0.259 [0.188, 0.333] | -0.057* | 0.418 | 2.25 |
| - 2-hop/era down-weighting | 0.331 [0.255, 0.406] | -0.037* | 0.281 [0.207, 0.355] | -0.035* | 0.434 | 2.26 |
| Min-max prior (not rank) | 0.388 [0.310, 0.465] | +0.019 | 0.336 [0.264, 0.413] | +0.020 | 0.505 | 2.20 |
| - MMR (no penalty, no cap) | 0.496 [0.426, 0.567] | +0.127* | 0.405 [0.330, 0.479] | +0.089* | 0.502 | 1.85 |
| - Type cap (penalty only) | 0.369 [0.291, 0.447] | +0.000 | 0.316 [0.240, 0.393] | +0.000 | 0.474 | 2.25 |
| - Type penalty (cap only) | 0.484 [0.413, 0.557] | +0.115* | 0.399 [0.326, 0.475] | +0.083* | 0.499 | 1.94 |
| - Depth term (prior only) | 0.424 [0.347, 0.500] | +0.056* | 0.359 [0.287, 0.433] | +0.043 | 0.516 | 2.17 |
| - Prior (depth only) | 0.261 [0.195, 0.326] | -0.108* | 0.204 [0.144, 0.264] | -0.112* | 0.308 | 2.01 |
| - Generic-hub rule | 0.365 [0.288, 0.445] | -0.003 | 0.314 [0.238, 0.391] | -0.002 | 0.471 | 2.28 |
| Baseline: random | 0.234 [0.211, 0.257] | -0.135* | 0.176 [0.157, 0.196] | -0.140* | 0.295 | 1.68 |
| Baseline: most-linked (S_deg) | 0.274 [0.226, 0.322] | -0.095 | 0.176 [0.140, 0.217] | -0.140* | 0.247 | 1.83 |
| Reference: article link order | 0.240 [0.185, 0.298] | -0.128* | 0.168 [0.122, 0.216] | -0.148* | 0.280 | 1.89 |

### SEMANTIC (graded MiniLM lift, relevant if lift >= 0.05): 325 artworks

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs full | MAP@5 [95% CI] | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|
| Full model | 0.526 [0.502, 0.550] | +0.000 | 0.373 [0.344, 0.402] | +0.000 | 0.616 | 2.27 |
| - Text similarity | 0.553 [0.530, 0.576] | +0.027* | 0.414 [0.384, 0.444] | +0.041* | 0.639 | 2.25 |
| - PPR | 0.479 [0.454, 0.502] | -0.048* | 0.327 [0.298, 0.356] | -0.046* | 0.594 | 2.24 |
| - Hub dampening | 0.528 [0.504, 0.552] | +0.002 | 0.389 [0.359, 0.419] | +0.015* | 0.630 | 2.28 |
| - ArtEmis type prior | 0.477 [0.452, 0.500] | -0.049* | 0.328 [0.298, 0.357] | -0.045* | 0.590 | 2.27 |
| - 2-hop/era down-weighting | 0.503 [0.479, 0.527] | -0.023* | 0.348 [0.320, 0.378] | -0.025* | 0.603 | 2.26 |
| Min-max prior (not rank) | 0.524 [0.500, 0.547] | -0.002 | 0.367 [0.338, 0.397] | -0.006 | 0.631 | 2.23 |
| - MMR (no penalty, no cap) | 0.535 [0.510, 0.558] | +0.008 | 0.379 [0.349, 0.410] | +0.005 | 0.614 | 1.94 |
| - Type cap (penalty only) | 0.526 [0.502, 0.550] | +0.000 | 0.373 [0.344, 0.402] | +0.000 | 0.616 | 2.27 |
| - Type penalty (cap only) | 0.535 [0.510, 0.558] | +0.009 | 0.379 [0.349, 0.409] | +0.005 | 0.614 | 2.00 |
| - Depth term (prior only) | 0.541 [0.516, 0.564] | +0.014* | 0.385 [0.354, 0.414] | +0.011 | 0.637 | 2.20 |
| - Prior (depth only) | 0.439 [0.415, 0.463] | -0.087* | 0.296 [0.268, 0.322] | -0.078* | 0.521 | 2.00 |
| - Generic-hub rule | 0.523 [0.499, 0.547] | -0.003* | 0.370 [0.341, 0.399] | -0.003 | 0.616 | 2.29 |
| Baseline: random | 0.421 [0.407, 0.434] | -0.106* | 0.284 [0.268, 0.300] | -0.090* | 0.521 | 1.66 |
| Baseline: most-linked (S_deg) | 0.477 [0.449, 0.504] | -0.049* | 0.339 [0.308, 0.371] | -0.034 | 0.567 | 1.81 |
| Reference: article link order | 0.420 [0.396, 0.443] | -0.107* | 0.287 [0.260, 0.316] | -0.086* | 0.489 | 1.87 |

## C. Agreement between labels (within-artwork Spearman, mean over artworks, 95% CI)

| label_a | label_b | n_artworks | mean_rho | lo | hi |
|---|---|---|---|---|---|
| mention count | clickstream COMBINED gain | 87 | -0.010 | -0.059 | 0.041 |
| mention count | clicks, 17 languages | 60 | -0.016 | -0.074 | 0.049 |
| semantic lift | clickstream COMBINED gain | 346 | -0.008 | -0.039 | 0.022 |
| semantic lift | clicks, 17 languages | 262 | 0.000 | -0.035 | 0.034 |
| mention count | survey mean rating | 0 | nan | nan | nan |
| semantic lift | survey mean rating | 5 | 0.500 | 0.300 | 0.720 |
| clickstream COMBINED gain | survey mean rating | 5 | 0.539 | 0.155 | 0.869 |

## D. Which context types do viewers mention?

| relation_type | n_cards | mentions | pct_mentioned | sem_lift | w_artemis | mention_share | card_share | lift | click_share |
|---|---|---|---|---|---|---|---|---|---|
| MainSubject | 382 | 182.000 | 0.202 | 0.088 | 0.968 | 0.650 | 0.081 | 8.055 | 0.180 |
| Genre | 327 | 60.000 | 0.095 | 0.089 | 1.000 | 0.214 | 0.069 | 3.102 | 0.004 |
| CulturalInfluence | 2031 | 25.000 | 0.009 | 0.020 | 0.300 | 0.089 | 0.429 | 0.208 | 0.060 |
| HistoricalContext | 452 | 5.000 | 0.011 | 0.019 | 0.498 | 0.018 | 0.095 | 0.187 | 0.009 |
| Artist | 367 | 4.000 | 0.008 | 0.015 | 0.544 | 0.014 | 0.078 | 0.184 | 0.698 |
| ArtMovement | 470 | 4.000 | 0.009 | 0.016 | 0.637 | 0.014 | 0.099 | 0.144 | 0.045 |
| MaterialTechnique | 705 | 0.000 | 0.000 | 0.018 | 0.398 | 0.000 | 0.149 | 0.000 | 0.003 |

mention_share vs card_share -> lift. w_artemis = the old model's ArtEmis type prior. click_share = share of clickstream clicks on linked cards of the same artworks.
