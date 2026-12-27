# Baselines and circularity checks (held-out clickstream half)

Held-out test half of seed 2026 = the same split as `final_tune_confirm.py` (525 tuning / 537 test artworks in COMBINED). All learned parts (final-model tuning, click popularity, learning-to-rank) use the tuning half only. Model at n = 0. CI = 95% bootstrap over artworks. Δ = paired difference vs the final model on the same artworks; `*` = its CI excludes 0. p = two-sided Wilcoxon signed-rank on per-artwork NDCG@5, Holm-adjusted within the view.

## Standard baselines: COMBINED (pooled clicks, else article-link label), 537 test artworks

| Method | NDCG@5 [95% CI] | Δ NDCG@5 vs final [95% CI] | p (Holm) | MAP@5 | Δ MAP@5 | MRR | NDCG@10 | Type entropy |
|---|---|---|---|---|---|---|---|---|
| Final model | 0.897 [0.885, 0.910] | — | — | 0.846 | — | 0.938 | 0.913 | 2.20 |
| Text only: LSA cosine (S_text) | 0.809 [0.789, 0.827] | -0.088 [-0.106, -0.072]* | <0.001 | 0.733 | -0.113 [-0.137, -0.092]* | 0.844 | 0.837 | 1.76 |
| Text only: TF-IDF cosine | 0.869 [0.854, 0.884] | -0.028 [-0.041, -0.015]* | <0.001 | 0.811 | -0.036 [-0.053, -0.018]* | 0.900 | 0.885 | 1.81 |
| Text only: BM25 | 0.869 [0.854, 0.883] | -0.028 [-0.042, -0.014]* | 0.002 | 0.803 | -0.044 [-0.063, -0.026]* | 0.912 | 0.889 | 1.86 |
| Graph only: PPR | 0.343 [0.326, 0.361] | -0.554 [-0.574, -0.533]* | <0.001 | 0.218 | -0.628 [-0.649, -0.606]* | 0.283 | 0.468 | 1.97 |
| Graph only: Adamic-Adar | 0.289 [0.265, 0.313] | -0.608 [-0.635, -0.580]* | <0.001 | 0.222 | -0.624 [-0.653, -0.594]* | 0.357 | 0.418 | 1.41 |
| Popularity: KG degree | 0.185 [0.169, 0.202] | -0.712 [-0.732, -0.693]* | <0.001 | 0.110 | -0.736 [-0.757, -0.715]* | 0.210 | 0.366 | 1.92 |
| Popularity: context clicks (tuning half) | 0.749 [0.722, 0.773] | -0.148 [-0.177, -0.121]* | <0.001 | 0.682 | -0.165 [-0.197, -0.133]* | 0.762 | 0.789 | 1.58 |
| Popularity: context type (tuning half) | 0.926 [0.915, 0.937] | +0.029 [+0.015, +0.043]* | <0.001 | 0.882 | +0.035 [+0.016, +0.054]* | 0.962 | 0.940 | 1.85 |
| LTR: LambdaMART (LightGBM) | 0.946 [0.936, 0.956] | +0.049 [+0.037, +0.062]* | <0.001 | 0.916 | +0.069 [+0.053, +0.087]* | 0.967 | 0.955 | 1.87 |
| LTR: logistic regression | 0.949 [0.940, 0.957] | +0.052 [+0.039, +0.065]* | <0.001 | 0.919 | +0.072 [+0.054, +0.090]* | 0.970 | 0.957 | 1.87 |
| Random | 0.304 [0.292, 0.315] | -0.593 [-0.610, -0.577]* | <0.001 | 0.232 | -0.614 [-0.634, -0.594]* | 0.365 | 0.432 | 1.68 |
| Reference: article link order | 0.927 [0.914, 0.939] | +0.030 [+0.013, +0.047]* | <0.001 | 0.900 | +0.053 [+0.030, +0.076]* | 0.945 | 0.940 | 1.97 |

## Standard baselines: ALL_ML (real clicks only, 17 languages), 378 test artworks

| Method | NDCG@5 [95% CI] | Δ NDCG@5 vs final [95% CI] | p (Holm) | MAP@5 | Δ MAP@5 | MRR | NDCG@10 | Type entropy |
|---|---|---|---|---|---|---|---|---|
| Final model | 0.901 [0.886, 0.915] | — | — | 0.850 | — | 0.938 | 0.917 | 2.19 |
| Text only: LSA cosine (S_text) | 0.793 [0.769, 0.818] | -0.108 [-0.130, -0.086]* | <0.001 | 0.713 | -0.137 [-0.164, -0.111]* | 0.834 | 0.827 | 1.77 |
| Text only: TF-IDF cosine | 0.865 [0.847, 0.883] | -0.036 [-0.052, -0.021]* | <0.001 | 0.804 | -0.046 [-0.068, -0.026]* | 0.893 | 0.882 | 1.79 |
| Text only: BM25 | 0.859 [0.840, 0.878] | -0.042 [-0.060, -0.024]* | <0.001 | 0.791 | -0.059 [-0.084, -0.034]* | 0.903 | 0.883 | 1.84 |
| Graph only: PPR | 0.304 [0.284, 0.323] | -0.597 [-0.620, -0.575]* | <0.001 | 0.186 | -0.663 [-0.689, -0.638]* | 0.264 | 0.457 | 1.90 |
| Graph only: Adamic-Adar | 0.284 [0.256, 0.314] | -0.617 [-0.649, -0.582]* | <0.001 | 0.222 | -0.628 [-0.664, -0.589]* | 0.369 | 0.418 | 1.37 |
| Popularity: KG degree | 0.143 [0.125, 0.162] | -0.757 [-0.779, -0.735]* | <0.001 | 0.086 | -0.764 [-0.789, -0.741]* | 0.194 | 0.345 | 1.84 |
| Popularity: context clicks (tuning half) | 0.724 [0.693, 0.754] | -0.177 [-0.211, -0.143]* | <0.001 | 0.655 | -0.195 [-0.234, -0.155]* | 0.736 | 0.767 | 1.59 |
| Popularity: context type (tuning half) | 0.916 [0.901, 0.929] | +0.015 [-0.003, +0.034] | 0.577 | 0.877 | +0.028 [+0.002, +0.053]* | 0.952 | 0.929 | 1.81 |
| LTR: LambdaMART (LightGBM) | 0.941 [0.929, 0.953] | +0.041 [+0.025, +0.056]* | <0.001 | 0.913 | +0.064 [+0.042, +0.086]* | 0.959 | 0.950 | 1.87 |
| LTR: logistic regression | 0.943 [0.932, 0.954] | +0.043 [+0.026, +0.059]* | <0.001 | 0.918 | +0.068 [+0.046, +0.091]* | 0.963 | 0.951 | 1.87 |
| Random | 0.295 [0.282, 0.308] | -0.605 [-0.624, -0.586]* | <0.001 | 0.223 | -0.627 [-0.651, -0.604]* | 0.361 | 0.424 | 1.69 |
| Reference: article link order | 0.897 [0.880, 0.914] | -0.004 [-0.025, +0.018] | 1.000 | 0.857 | +0.008 [-0.021, +0.037] | 0.923 | 0.915 | 1.89 |

## Circularity checks: COMBINED (pooled clicks, else article-link label), 537 test artworks

| Method | NDCG@5 [95% CI] | Δ NDCG@5 vs final [95% CI] | p (Holm) | MAP@5 | Δ MAP@5 | MRR | NDCG@10 | Type entropy |
|---|---|---|---|---|---|---|---|---|
| Final model | 0.897 [0.885, 0.910] | — | — | 0.846 | — | 0.938 | 0.913 | 2.20 |
| Final, S_text rebuilt from own lead (check) | 0.897 [0.884, 0.909] | -0.000 [-0.005, +0.005] | 0.796 | 0.847 | +0.001 [-0.006, +0.007] | 0.939 | 0.914 | 2.20 |
| Final, own lead with linked words removed | 0.837 [0.821, 0.853] | -0.060 [-0.072, -0.047]* | <0.001 | 0.777 | -0.070 [-0.085, -0.054]* | 0.870 | 0.857 | 2.19 |
| Final, no artwork Wikipedia text (title + Wikidata facts) | 0.862 [0.848, 0.877] | -0.035 [-0.047, -0.023]* | <0.001 | 0.802 | -0.045 [-0.060, -0.029]* | 0.898 | 0.881 | 2.18 |
| Final, title only | 0.808 [0.790, 0.826] | -0.089 [-0.104, -0.074]* | <0.001 | 0.741 | -0.105 [-0.125, -0.087]* | 0.831 | 0.828 | 2.19 |
| Final, no text similarity | 0.811 [0.791, 0.828] | -0.086 [-0.103, -0.071]* | <0.001 | 0.742 | -0.104 [-0.127, -0.085]* | 0.838 | 0.834 | 2.22 |
| LTR: LambdaMART, no text features | 0.938 [0.928, 0.948] | +0.041 [+0.028, +0.055]* | <0.001 | 0.902 | +0.056 [+0.037, +0.075]* | 0.959 | 0.947 | 1.86 |
| Text only: title + Wikidata facts | 0.704 [0.682, 0.726] | -0.193 [-0.214, -0.171]* | <0.001 | 0.609 | -0.237 [-0.264, -0.210]* | 0.721 | 0.742 | 1.97 |

## Circularity checks: ALL_ML (real clicks only, 17 languages), 378 test artworks

| Method | NDCG@5 [95% CI] | Δ NDCG@5 vs final [95% CI] | p (Holm) | MAP@5 | Δ MAP@5 | MRR | NDCG@10 | Type entropy |
|---|---|---|---|---|---|---|---|---|
| Final model | 0.901 [0.886, 0.915] | — | — | 0.850 | — | 0.938 | 0.917 | 2.19 |
| Final, S_text rebuilt from own lead (check) | 0.900 [0.885, 0.915] | -0.000 [-0.006, +0.006] | 1.000 | 0.850 | +0.000 [-0.008, +0.009] | 0.938 | 0.917 | 2.20 |
| Final, own lead with linked words removed | 0.846 [0.828, 0.866] | -0.054 [-0.069, -0.040]* | <0.001 | 0.788 | -0.061 [-0.081, -0.043]* | 0.874 | 0.865 | 2.19 |
| Final, no artwork Wikipedia text (title + Wikidata facts) | 0.867 [0.850, 0.884] | -0.033 [-0.047, -0.019]* | <0.001 | 0.807 | -0.042 [-0.060, -0.024]* | 0.898 | 0.885 | 2.18 |
| Final, title only | 0.816 [0.795, 0.836] | -0.085 [-0.103, -0.069]* | <0.001 | 0.747 | -0.102 [-0.126, -0.081]* | 0.830 | 0.833 | 2.18 |
| Final, no text similarity | 0.816 [0.794, 0.836] | -0.085 [-0.105, -0.066]* | <0.001 | 0.746 | -0.104 [-0.129, -0.080]* | 0.839 | 0.840 | 2.21 |
| LTR: LambdaMART, no text features | 0.933 [0.920, 0.946] | +0.032 [+0.014, +0.051]* | <0.001 | 0.904 | +0.054 [+0.028, +0.080]* | 0.950 | 0.941 | 1.86 |
| Text only: title + Wikidata facts | 0.702 [0.676, 0.729] | -0.198 [-0.225, -0.172]* | <0.001 | 0.611 | -0.239 [-0.271, -0.207]* | 0.729 | 0.746 | 1.95 |

## Closing the gap (diagnostics, not the reported model): COMBINED (pooled clicks, else article-link label), 537 test artworks

| Method | NDCG@5 [95% CI] | Δ NDCG@5 vs final [95% CI] | p (Holm) | MAP@5 | Δ MAP@5 | MRR | NDCG@10 | Type entropy |
|---|---|---|---|---|---|---|---|---|
| Final model | 0.897 [0.885, 0.910] | — | — | 0.846 | — | 0.938 | 0.913 | 2.20 |
| Final + type prior learned from tuning-half clicks | 0.918 [0.907, 0.930] | +0.021 [+0.009, +0.034]* | 0.004 | 0.867 | +0.020 [+0.005, +0.037]* | 0.964 | 0.933 | 2.13 |
| Final with LambdaMART score as prior (depth + MMR kept) | 0.935 [0.925, 0.945] | +0.039 [+0.027, +0.051]* | <0.001 | 0.895 | +0.049 [+0.033, +0.065]* | 0.967 | 0.947 | 2.16 |

## Closing the gap (diagnostics, not the reported model): ALL_ML (real clicks only, 17 languages), 378 test artworks

| Method | NDCG@5 [95% CI] | Δ NDCG@5 vs final [95% CI] | p (Holm) | MAP@5 | Δ MAP@5 | MRR | NDCG@10 | Type entropy |
|---|---|---|---|---|---|---|---|---|
| Final model | 0.901 [0.886, 0.915] | — | — | 0.850 | — | 0.938 | 0.917 | 2.19 |
| Final + type prior learned from tuning-half clicks | 0.908 [0.894, 0.923] | +0.008 [-0.009, +0.025] | 1.000 | 0.861 | +0.011 [-0.012, +0.033] | 0.956 | 0.924 | 2.13 |
| Final with LambdaMART score as prior (depth + MMR kept) | 0.928 [0.916, 0.941] | +0.028 [+0.013, +0.044]* | <0.001 | 0.893 | +0.043 [+0.023, +0.065]* | 0.958 | 0.939 | 2.17 |

## Variance over 1 tuning/test splits (each re-tuned / re-trained on its own tuning half)

| View | Method | NDCG@5 mean ± SD | min – max | Δ vs final mean ± SD | best Δ over seeds |
|---|---|---|---|---|---|
| COMBINED | Final model | 0.897 ± nan | 0.897 – 0.897 | — | — |
| COMBINED | Text only: LSA cosine (S_text) | 0.809 ± nan | 0.809 – 0.809 | -0.088 ± nan | -0.088 |
| COMBINED | Text only: TF-IDF cosine | 0.869 ± nan | 0.869 – 0.869 | -0.028 ± nan | -0.028 |
| COMBINED | Text only: BM25 | 0.869 ± nan | 0.869 – 0.869 | -0.028 ± nan | -0.028 |
| COMBINED | Graph only: PPR | 0.343 ± nan | 0.343 – 0.343 | -0.554 ± nan | -0.554 |
| COMBINED | Graph only: Adamic-Adar | 0.289 ± nan | 0.289 – 0.289 | -0.608 ± nan | -0.608 |
| COMBINED | Popularity: KG degree | 0.185 ± nan | 0.185 – 0.185 | -0.712 ± nan | -0.712 |
| COMBINED | Popularity: context clicks (tuning half) | 0.749 ± nan | 0.749 – 0.749 | -0.148 ± nan | -0.148 |
| COMBINED | Popularity: context type (tuning half) | 0.926 ± nan | 0.926 – 0.926 | +0.029 ± nan | +0.029 |
| COMBINED | LTR: LambdaMART (LightGBM) | 0.946 ± nan | 0.946 – 0.946 | +0.049 ± nan | +0.049 |
| COMBINED | LTR: logistic regression | 0.949 ± nan | 0.949 – 0.949 | +0.052 ± nan | +0.052 |
| COMBINED | Random | 0.304 ± nan | 0.304 – 0.304 | -0.593 ± nan | -0.593 |
| COMBINED | Reference: article link order | 0.927 ± nan | 0.927 – 0.927 | +0.030 ± nan | +0.030 |
| COMBINED | Final, S_text rebuilt from own lead (check) | 0.897 ± nan | 0.897 – 0.897 | -0.000 ± nan | -0.000 |
| COMBINED | Final, own lead with linked words removed | 0.837 ± nan | 0.837 – 0.837 | -0.060 ± nan | -0.060 |
| COMBINED | Final, no artwork Wikipedia text (title + Wikidata facts) | 0.862 ± nan | 0.862 – 0.862 | -0.035 ± nan | -0.035 |
| COMBINED | Final, title only | 0.808 ± nan | 0.808 – 0.808 | -0.089 ± nan | -0.089 |
| COMBINED | Final, no text similarity | 0.811 ± nan | 0.811 – 0.811 | -0.086 ± nan | -0.086 |
| COMBINED | LTR: LambdaMART, no text features | 0.938 ± nan | 0.938 – 0.938 | +0.041 ± nan | +0.041 |
| COMBINED | Text only: title + Wikidata facts | 0.704 ± nan | 0.704 – 0.704 | -0.193 ± nan | -0.193 |
| COMBINED | Final + type prior learned from tuning-half clicks | 0.918 ± nan | 0.918 – 0.918 | +0.021 ± nan | +0.021 |
| COMBINED | Final with LambdaMART score as prior (depth + MMR kept) | 0.935 ± nan | 0.935 – 0.935 | +0.039 ± nan | +0.039 |
| ALL_ML | Final model | 0.901 ± nan | 0.901 – 0.901 | — | — |
| ALL_ML | Text only: LSA cosine (S_text) | 0.793 ± nan | 0.793 – 0.793 | -0.108 ± nan | -0.108 |
| ALL_ML | Text only: TF-IDF cosine | 0.865 ± nan | 0.865 – 0.865 | -0.036 ± nan | -0.036 |
| ALL_ML | Text only: BM25 | 0.859 ± nan | 0.859 – 0.859 | -0.042 ± nan | -0.042 |
| ALL_ML | Graph only: PPR | 0.304 ± nan | 0.304 – 0.304 | -0.597 ± nan | -0.597 |
| ALL_ML | Graph only: Adamic-Adar | 0.284 ± nan | 0.284 – 0.284 | -0.617 ± nan | -0.617 |
| ALL_ML | Popularity: KG degree | 0.143 ± nan | 0.143 – 0.143 | -0.757 ± nan | -0.757 |
| ALL_ML | Popularity: context clicks (tuning half) | 0.724 ± nan | 0.724 – 0.724 | -0.177 ± nan | -0.177 |
| ALL_ML | Popularity: context type (tuning half) | 0.916 ± nan | 0.916 – 0.916 | +0.015 ± nan | +0.015 |
| ALL_ML | LTR: LambdaMART (LightGBM) | 0.941 ± nan | 0.941 – 0.941 | +0.041 ± nan | +0.041 |
| ALL_ML | LTR: logistic regression | 0.943 ± nan | 0.943 – 0.943 | +0.043 ± nan | +0.043 |
| ALL_ML | Random | 0.295 ± nan | 0.295 – 0.295 | -0.605 ± nan | -0.605 |
| ALL_ML | Reference: article link order | 0.897 ± nan | 0.897 – 0.897 | -0.004 ± nan | -0.004 |
| ALL_ML | Final, S_text rebuilt from own lead (check) | 0.900 ± nan | 0.900 – 0.900 | -0.000 ± nan | -0.000 |
| ALL_ML | Final, own lead with linked words removed | 0.846 ± nan | 0.846 – 0.846 | -0.054 ± nan | -0.054 |
| ALL_ML | Final, no artwork Wikipedia text (title + Wikidata facts) | 0.867 ± nan | 0.867 – 0.867 | -0.033 ± nan | -0.033 |
| ALL_ML | Final, title only | 0.816 ± nan | 0.816 – 0.816 | -0.085 ± nan | -0.085 |
| ALL_ML | Final, no text similarity | 0.816 ± nan | 0.816 – 0.816 | -0.085 ± nan | -0.085 |
| ALL_ML | LTR: LambdaMART, no text features | 0.933 ± nan | 0.933 – 0.933 | +0.032 ± nan | +0.032 |
| ALL_ML | Text only: title + Wikidata facts | 0.702 ± nan | 0.702 – 0.702 | -0.198 ± nan | -0.198 |
| ALL_ML | Final + type prior learned from tuning-half clicks | 0.908 ± nan | 0.908 – 0.908 | +0.008 ± nan | +0.008 |
| ALL_ML | Final with LambdaMART score as prior (depth + MMR kept) | 0.928 ± nan | 0.928 – 0.928 | +0.028 ± nan | +0.028 |

Final-model setting chosen on each tuning half:

| Seed | prior | ArtEmis pow | hub beta | u | NDCG@5 (tune) | click type-prior power (diagnostic) |
|---|---|---|---|---|---|---|
| 2026 | rank | 0.0 | 0.75 | 1.0 | 0.906 | 2.0 |

## What S_text uses, and how much the artwork's own article matters

- COMBINED: the card's name appears in the artwork's 2-sentence lead for 68% of clicked/linked candidates and 8% of the others (12892 candidates).
- ALL_ML: the card's name appears in the artwork's 2-sentence lead for 67% of clicked/linked candidates and 9% of the others (9513 candidates).
- Within-artwork Spearman between the stored S_text and S_text rebuilt from the own lead: median 0.94 (the rebuild is faithful, so the masked / no-Wikipedia variants change only the artwork text).
