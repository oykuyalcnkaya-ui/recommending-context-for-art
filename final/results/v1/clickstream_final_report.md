# Final model: tuning and clickstream confirmation

Tuning half: 526 artworks, held-out test half: 536 artworks (COMBINED view; the 6 survey artworks are always in the test half). Model at n = 0. `*` = 95% bootstrap CI of the paired difference vs the final model excludes 0.

## 1. Tuning (120 settings, tuning half, COMBINED, NDCG@5)

Best setting: prior = rank, ArtEmis power = 0.0, hub beta = 0.75, reader level u = 1.0 -> NDCG@5 0.906.

Final model uses: prior = minmax, ArtEmis power = 0.0, hub beta = 0.75, start level u = 1.0.

Top 10 settings:

| prior | ArtEmis pow | hub beta | u | NDCG@5 (tune) |
|---|---|---|---|---|
| rank | 0.0 | 0.75 | 1.0 | 0.906 |
| minmax | 0.0 | 0.75 | 1.0 | 0.905 |
| rank | 0.0 | 1.0 | 1.0 | 0.903 |
| minmax | 0.0 | 0.5 | 1.0 | 0.903 |
| rank | 0.0 | 0.5 | 1.0 | 0.902 |
| minmax | 0.0 | 1.0 | 1.0 | 0.900 |
| rank | 0.25 | 1.0 | 1.0 | 0.899 |
| rank | 0.25 | 0.75 | 1.0 | 0.898 |
| minmax | 0.25 | 0.75 | 1.0 | 0.897 |
| minmax | 0.25 | 0.5 | 1.0 | 0.896 |

Mean NDCG@5 (tune) over the grid, one setting at a time (min-max prior only):

- artemis_pow: 0.0 -> mean 0.874 / best 0.905, 0.25 -> mean 0.867 / best 0.897, 0.5 -> mean 0.859 / best 0.889, 1.0 -> mean 0.832 / best 0.868
- hub_beta: 0.0 -> mean 0.843 / best 0.886, 0.25 -> mean 0.857 / best 0.894, 0.5 -> mean 0.863 / best 0.903, 0.75 -> mean 0.865 / best 0.905, 1.0 -> mean 0.861 / best 0.900
- u: 1.0 -> mean 0.882 / best 0.905, 1.5 -> mean 0.869 / best 0.892, 2.0 -> mean 0.822 / best 0.849

## 2. Held-out TEST half: COMBINED (pooled clicks, else article-link label): main table (536 artworks)

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | MAP@5 | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|---|
| Final model | 0.894 [0.881, 0.906] | +0.000 | 0.885 | 0.846 | +0.000 | 0.932 | 2.21 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.690 [0.672, 0.708] | -0.203* | 0.653 | 0.606 | -0.240* | 0.673 | 2.24 |
| Final, rank prior | 0.897 [0.884, 0.909] | +0.003 | 0.885 | 0.846 | +0.001 | 0.938 | 2.20 |
| Final, full ArtEmis prior (pow 1) | 0.858 [0.843, 0.873] | -0.035* | 0.847 | 0.806 | -0.040* | 0.884 | 2.16 |
| Final, half ArtEmis prior (pow 0.5) | 0.873 [0.859, 0.887] | -0.021* | 0.863 | 0.822 | -0.024* | 0.904 | 2.18 |
| Final, old hub dampening (beta 1) | 0.885 [0.871, 0.898] | -0.008* | 0.875 | 0.837 | -0.009* | 0.923 | 2.20 |
| Final, no hub dampening (beta 0) | 0.879 [0.864, 0.892] | -0.015* | 0.866 | 0.816 | -0.030* | 0.923 | 2.21 |
| Final, start level u=2 | 0.839 [0.822, 0.856] | -0.054* | 0.809 | 0.777 | -0.069* | 0.873 | 2.24 |
| Final - text similarity | 0.813 [0.795, 0.831] | -0.081* | 0.775 | 0.746 | -0.100* | 0.845 | 2.15 |
| Final - PPR | 0.886 [0.872, 0.899] | -0.008* | 0.878 | 0.833 | -0.013* | 0.929 | 2.19 |
| Final - 2-hop/era down-weighting | 0.879 [0.866, 0.893] | -0.014* | 0.868 | 0.822 | -0.023* | 0.922 | 2.20 |
| Final - MMR (no penalty, no cap) | 0.896 [0.882, 0.909] | +0.002 | 0.884 | 0.852 | +0.006 | 0.928 | 1.95 |
| Final - depth term (prior only) | 0.873 [0.858, 0.887] | -0.021* | 0.861 | 0.817 | -0.029* | 0.913 | 2.21 |
| Baseline: random | 0.303 [0.291, 0.314] | -0.591* | 0.223 | 0.231 | -0.614* | 0.364 | 1.68 |
| Baseline: most-linked (S_deg) | 0.184 [0.167, 0.200] | -0.710* | 0.044 | 0.109 | -0.736* | 0.210 | 1.92 |
| Reference: article link order | 0.927 [0.914, 0.940] | +0.034* | 0.922 | 0.899 | +0.054* | 0.945 | 1.97 |

## 3. Held-out TEST half: ALL_ML: clicks pooled over 17 languages, all candidates (clicks only) (377 artworks)

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | MAP@5 | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|---|
| Final model | 0.898 [0.883, 0.912] | +0.000 | 0.893 | 0.849 | +0.000 | 0.933 | 2.20 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.684 [0.663, 0.704] | -0.214* | 0.645 | 0.591 | -0.258* | 0.656 | 2.25 |
| Final, rank prior | 0.900 [0.886, 0.914] | +0.003 | 0.891 | 0.849 | +0.000 | 0.938 | 2.19 |
| Final, full ArtEmis prior (pow 1) | 0.861 [0.844, 0.878] | -0.037* | 0.852 | 0.806 | -0.043* | 0.880 | 2.15 |
| Final, half ArtEmis prior (pow 0.5) | 0.875 [0.859, 0.892] | -0.022* | 0.869 | 0.821 | -0.028* | 0.899 | 2.17 |
| Final, old hub dampening (beta 1) | 0.890 [0.874, 0.905] | -0.008* | 0.884 | 0.840 | -0.009* | 0.922 | 2.19 |
| Final, no hub dampening (beta 0) | 0.872 [0.855, 0.889] | -0.025* | 0.859 | 0.810 | -0.039* | 0.918 | 2.21 |
| Final, start level u=2 | 0.841 [0.821, 0.860] | -0.056* | 0.814 | 0.774 | -0.075* | 0.872 | 2.25 |
| Final - text similarity | 0.818 [0.796, 0.838] | -0.080* | 0.783 | 0.749 | -0.099* | 0.846 | 2.12 |
| Final - PPR | 0.888 [0.872, 0.903] | -0.010* | 0.885 | 0.833 | -0.016* | 0.929 | 2.21 |
| Final - 2-hop/era down-weighting | 0.879 [0.863, 0.895] | -0.019* | 0.873 | 0.820 | -0.028* | 0.918 | 2.21 |
| Final - MMR (no penalty, no cap) | 0.906 [0.891, 0.920] | +0.009* | 0.896 | 0.864 | +0.015* | 0.930 | 1.92 |
| Final - depth term (prior only) | 0.876 [0.859, 0.892] | -0.022* | 0.866 | 0.817 | -0.032* | 0.912 | 2.21 |
| Baseline: random | 0.294 [0.281, 0.307] | -0.604* | 0.218 | 0.221 | -0.628* | 0.360 | 1.69 |
| Baseline: most-linked (S_deg) | 0.142 [0.124, 0.161] | -0.756* | 0.027 | 0.084 | -0.765* | 0.193 | 1.84 |
| Reference: article link order | 0.897 [0.878, 0.914] | -0.001 | 0.889 | 0.857 | +0.008 | 0.922 | 1.89 |

## 4. Held-out TEST half: ALL: English clicks, all candidates (clicks only) (335 artworks)

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | MAP@5 | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|---|
| Final model | 0.910 [0.893, 0.925] | +0.000 | 0.902 | 0.870 | +0.000 | 0.932 | 2.17 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.708 [0.687, 0.729] | -0.202* | 0.665 | 0.617 | -0.253* | 0.668 | 2.19 |
| Final, rank prior | 0.913 [0.896, 0.929] | +0.003 | 0.904 | 0.874 | +0.004 | 0.938 | 2.17 |
| Final, full ArtEmis prior (pow 1) | 0.875 [0.857, 0.894] | -0.034* | 0.867 | 0.829 | -0.041* | 0.889 | 2.15 |
| Final, half ArtEmis prior (pow 0.5) | 0.890 [0.872, 0.907] | -0.020* | 0.884 | 0.844 | -0.026* | 0.907 | 2.16 |
| Final, old hub dampening (beta 1) | 0.903 [0.886, 0.919] | -0.007* | 0.894 | 0.862 | -0.009 | 0.923 | 2.15 |
| Final, no hub dampening (beta 0) | 0.893 [0.876, 0.909] | -0.016* | 0.884 | 0.844 | -0.026* | 0.928 | 2.20 |
| Final, start level u=2 | 0.862 [0.841, 0.882] | -0.047* | 0.832 | 0.806 | -0.064* | 0.880 | 2.20 |
| Final - text similarity | 0.841 [0.820, 0.861] | -0.069* | 0.801 | 0.779 | -0.091* | 0.854 | 2.20 |
| Final - PPR | 0.900 [0.883, 0.916] | -0.010* | 0.892 | 0.852 | -0.018* | 0.931 | 2.15 |
| Final - 2-hop/era down-weighting | 0.891 [0.873, 0.908] | -0.019* | 0.879 | 0.840 | -0.030* | 0.917 | 2.17 |
| Final - MMR (no penalty, no cap) | 0.914 [0.897, 0.929] | +0.004 | 0.903 | 0.876 | +0.006 | 0.930 | 1.99 |
| Final - depth term (prior only) | 0.892 [0.873, 0.910] | -0.018* | 0.884 | 0.845 | -0.025* | 0.917 | 2.19 |
| Baseline: random | 0.322 [0.305, 0.339] | -0.588* | 0.237 | 0.244 | -0.626* | 0.371 | 1.66 |
| Baseline: most-linked (S_deg) | 0.233 [0.211, 0.253] | -0.677* | 0.088 | 0.141 | -0.730* | 0.235 | 2.08 |
| Reference: article link order | 0.924 [0.909, 0.939] | +0.015 | 0.914 | 0.897 | +0.027 | 0.940 | 2.07 |

## 5. Held-out TEST half: LINKED: English clicks, only cards linked in the article (clicks only) (170 artworks)

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | MAP@5 | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|---|
| Final model | 0.941 [0.923, 0.956] | +0.000 | 0.926 | 0.928 | +0.000 | 0.951 | 1.54 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.848 [0.825, 0.871] | -0.093* | 0.817 | 0.828 | -0.101* | 0.842 | 1.54 |
| Final, rank prior | 0.939 [0.922, 0.955] | -0.001 | 0.924 | 0.924 | -0.005 | 0.950 | 1.54 |
| Final, full ArtEmis prior (pow 1) | 0.922 [0.903, 0.940] | -0.018* | 0.909 | 0.911 | -0.017 | 0.930 | 1.54 |
| Final, half ArtEmis prior (pow 0.5) | 0.929 [0.910, 0.947] | -0.012* | 0.915 | 0.913 | -0.015 | 0.934 | 1.54 |
| Final, old hub dampening (beta 1) | 0.937 [0.919, 0.953] | -0.004 | 0.923 | 0.923 | -0.005 | 0.946 | 1.54 |
| Final, no hub dampening (beta 0) | 0.930 [0.912, 0.947] | -0.010 | 0.916 | 0.910 | -0.018* | 0.946 | 1.54 |
| Final, start level u=2 | 0.910 [0.889, 0.929] | -0.031* | 0.885 | 0.886 | -0.042* | 0.917 | 1.54 |
| Final - text similarity | 0.928 [0.908, 0.945] | -0.013 | 0.907 | 0.919 | -0.010 | 0.939 | 1.53 |
| Final - PPR | 0.940 [0.922, 0.956] | -0.000 | 0.927 | 0.925 | -0.003 | 0.952 | 1.54 |
| Final - 2-hop/era down-weighting | 0.940 [0.922, 0.956] | -0.001 | 0.925 | 0.926 | -0.002 | 0.951 | 1.54 |
| Final - MMR (no penalty, no cap) | 0.937 [0.918, 0.954] | -0.004 | 0.920 | 0.922 | -0.006 | 0.946 | 1.52 |
| Final - depth term (prior only) | 0.931 [0.912, 0.948] | -0.010* | 0.917 | 0.913 | -0.015* | 0.941 | 1.54 |
| Baseline: random | 0.794 [0.776, 0.811] | -0.147* | 0.738 | 0.753 | -0.175* | 0.783 | 1.52 |
| Baseline: most-linked (S_deg) | 0.757 [0.729, 0.786] | -0.183* | 0.702 | 0.702 | -0.227* | 0.706 | 1.54 |
| Reference: article link order | 0.923 [0.902, 0.940] | -0.018 | 0.902 | 0.891 | -0.037* | 0.944 | 1.53 |

## 6. Held-out TEST half: LINKED, position-adjusted clicks (clicks only) (170 artworks)

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | MAP@5 | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|---|
| Final model | 0.937 [0.919, 0.954] | +0.000 | 0.920 | 0.928 | +0.000 | 0.951 | 1.54 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.856 [0.832, 0.881] | -0.082* | 0.824 | 0.828 | -0.101* | 0.842 | 1.54 |
| Final, rank prior | 0.935 [0.917, 0.951] | -0.003 | 0.917 | 0.924 | -0.005 | 0.950 | 1.54 |
| Final, full ArtEmis prior (pow 1) | 0.925 [0.905, 0.943] | -0.013 | 0.907 | 0.911 | -0.017 | 0.930 | 1.54 |
| Final, half ArtEmis prior (pow 0.5) | 0.926 [0.907, 0.944] | -0.011 | 0.909 | 0.913 | -0.015 | 0.934 | 1.54 |
| Final, old hub dampening (beta 1) | 0.934 [0.916, 0.950] | -0.004 | 0.917 | 0.923 | -0.005 | 0.946 | 1.54 |
| Final, no hub dampening (beta 0) | 0.920 [0.901, 0.937] | -0.018* | 0.902 | 0.910 | -0.018* | 0.946 | 1.54 |
| Final, start level u=2 | 0.908 [0.886, 0.927] | -0.030* | 0.882 | 0.886 | -0.042* | 0.917 | 1.54 |
| Final - text similarity | 0.928 [0.909, 0.946] | -0.009 | 0.908 | 0.919 | -0.010 | 0.939 | 1.53 |
| Final - PPR | 0.936 [0.917, 0.952] | -0.001 | 0.920 | 0.925 | -0.003 | 0.952 | 1.54 |
| Final - 2-hop/era down-weighting | 0.937 [0.918, 0.953] | -0.001 | 0.918 | 0.926 | -0.002 | 0.951 | 1.54 |
| Final - MMR (no penalty, no cap) | 0.935 [0.916, 0.951] | -0.002 | 0.916 | 0.922 | -0.006 | 0.946 | 1.52 |
| Final - depth term (prior only) | 0.929 [0.909, 0.946] | -0.009* | 0.913 | 0.913 | -0.015* | 0.941 | 1.54 |
| Baseline: random | 0.801 [0.783, 0.818] | -0.136* | 0.747 | 0.753 | -0.175* | 0.783 | 1.52 |
| Baseline: most-linked (S_deg) | 0.753 [0.725, 0.781] | -0.185* | 0.693 | 0.702 | -0.227* | 0.706 | 1.54 |
| Reference: article link order | 0.903 [0.882, 0.921] | -0.034* | 0.877 | 0.891 | -0.037* | 0.944 | 1.53 |

## 7. All artworks: COMBINED (pooled clicks, else article-link label): main table (1062 artworks)

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | MAP@5 | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|---|
| Final model | 0.899 [0.890, 0.909] | +0.000 | 0.891 | 0.856 | +0.000 | 0.935 | 2.20 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.694 [0.682, 0.706] | -0.205* | 0.657 | 0.610 | -0.246* | 0.673 | 2.23 |
| Final, rank prior | 0.901 [0.892, 0.910] | +0.002 | 0.890 | 0.857 | +0.001 | 0.939 | 2.19 |
| Final, full ArtEmis prior (pow 1) | 0.861 [0.851, 0.871] | -0.038* | 0.847 | 0.813 | -0.043* | 0.886 | 2.16 |
| Final, half ArtEmis prior (pow 0.5) | 0.881 [0.870, 0.890] | -0.019* | 0.870 | 0.835 | -0.021* | 0.911 | 2.18 |
| Final, old hub dampening (beta 1) | 0.892 [0.883, 0.901] | -0.007* | 0.883 | 0.849 | -0.007* | 0.926 | 2.19 |
| Final, no hub dampening (beta 0) | 0.883 [0.873, 0.892] | -0.017* | 0.870 | 0.823 | -0.033* | 0.925 | 2.21 |
| Final, start level u=2 | 0.844 [0.832, 0.855] | -0.055* | 0.814 | 0.784 | -0.072* | 0.878 | 2.23 |
| Final - text similarity | 0.821 [0.808, 0.834] | -0.078* | 0.786 | 0.758 | -0.098* | 0.850 | 2.15 |
| Final - PPR | 0.890 [0.881, 0.900] | -0.009* | 0.884 | 0.842 | -0.014* | 0.929 | 2.18 |
| Final - 2-hop/era down-weighting | 0.884 [0.875, 0.894] | -0.015* | 0.875 | 0.833 | -0.023* | 0.923 | 2.20 |
| Final - MMR (no penalty, no cap) | 0.901 [0.892, 0.910] | +0.002 | 0.889 | 0.862 | +0.006* | 0.929 | 1.95 |
| Final - depth term (prior only) | 0.877 [0.867, 0.887] | -0.022* | 0.867 | 0.826 | -0.030* | 0.915 | 2.21 |
| Baseline: random | 0.305 [0.297, 0.313] | -0.595* | 0.225 | 0.233 | -0.623* | 0.365 | 1.68 |
| Baseline: most-linked (S_deg) | 0.193 [0.181, 0.205] | -0.706* | 0.050 | 0.115 | -0.741* | 0.213 | 1.91 |
| Reference: article link order | 0.937 [0.928, 0.945] | +0.037* | 0.930 | 0.914 | +0.058* | 0.953 | 1.96 |

## 8. All artworks: ALL_ML: clicks pooled over 17 languages, all candidates (clicks only) (747 artworks)

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | MAP@5 | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|---|
| Final model | 0.903 [0.891, 0.914] | +0.000 | 0.898 | 0.858 | +0.000 | 0.937 | 2.20 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.687 [0.673, 0.702] | -0.216* | 0.647 | 0.596 | -0.262* | 0.658 | 2.25 |
| Final, rank prior | 0.904 [0.893, 0.915] | +0.001 | 0.895 | 0.857 | -0.000 | 0.940 | 2.19 |
| Final, full ArtEmis prior (pow 1) | 0.868 [0.855, 0.880] | -0.035* | 0.856 | 0.816 | -0.042* | 0.889 | 2.15 |
| Final, half ArtEmis prior (pow 0.5) | 0.885 [0.873, 0.897] | -0.018* | 0.877 | 0.837 | -0.021* | 0.911 | 2.17 |
| Final, old hub dampening (beta 1) | 0.896 [0.884, 0.907] | -0.007* | 0.890 | 0.849 | -0.008* | 0.926 | 2.19 |
| Final, no hub dampening (beta 0) | 0.878 [0.866, 0.890] | -0.025* | 0.866 | 0.817 | -0.040* | 0.924 | 2.20 |
| Final, start level u=2 | 0.843 [0.829, 0.856] | -0.060* | 0.815 | 0.778 | -0.080* | 0.875 | 2.24 |
| Final - text similarity | 0.829 [0.813, 0.844] | -0.074* | 0.796 | 0.762 | -0.096* | 0.858 | 2.12 |
| Final - PPR | 0.892 [0.880, 0.904] | -0.011* | 0.890 | 0.841 | -0.016* | 0.931 | 2.20 |
| Final - 2-hop/era down-weighting | 0.885 [0.873, 0.896] | -0.018* | 0.880 | 0.831 | -0.027* | 0.922 | 2.20 |
| Final - MMR (no penalty, no cap) | 0.910 [0.899, 0.920] | +0.007* | 0.898 | 0.869 | +0.011* | 0.933 | 1.92 |
| Final - depth term (prior only) | 0.878 [0.866, 0.890] | -0.025* | 0.870 | 0.823 | -0.035* | 0.914 | 2.20 |
| Baseline: random | 0.295 [0.286, 0.304] | -0.608* | 0.219 | 0.223 | -0.635* | 0.359 | 1.68 |
| Baseline: most-linked (S_deg) | 0.155 [0.142, 0.169] | -0.748* | 0.030 | 0.090 | -0.768* | 0.197 | 1.84 |
| Reference: article link order | 0.910 [0.899, 0.921] | +0.007 | 0.901 | 0.877 | +0.019* | 0.933 | 1.89 |

## 9. All artworks: ALL: English clicks, all candidates (clicks only) (667 artworks)

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | MAP@5 | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|---|
| Final model | 0.917 [0.905, 0.928] | +0.000 | 0.907 | 0.880 | +0.000 | 0.939 | 2.17 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.710 [0.695, 0.726] | -0.207* | 0.671 | 0.623 | -0.257* | 0.671 | 2.18 |
| Final, rank prior | 0.919 [0.908, 0.930] | +0.002 | 0.911 | 0.883 | +0.003 | 0.943 | 2.16 |
| Final, full ArtEmis prior (pow 1) | 0.882 [0.869, 0.894] | -0.035* | 0.871 | 0.838 | -0.042* | 0.899 | 2.15 |
| Final, half ArtEmis prior (pow 0.5) | 0.900 [0.888, 0.912] | -0.017* | 0.893 | 0.860 | -0.020* | 0.920 | 2.16 |
| Final, old hub dampening (beta 1) | 0.910 [0.898, 0.922] | -0.007* | 0.901 | 0.872 | -0.008* | 0.930 | 2.15 |
| Final, no hub dampening (beta 0) | 0.902 [0.890, 0.914] | -0.015* | 0.894 | 0.858 | -0.023* | 0.936 | 2.20 |
| Final, start level u=2 | 0.865 [0.851, 0.879] | -0.052* | 0.837 | 0.811 | -0.070* | 0.885 | 2.19 |
| Final - text similarity | 0.846 [0.831, 0.861] | -0.071* | 0.811 | 0.786 | -0.094* | 0.861 | 2.20 |
| Final - PPR | 0.909 [0.897, 0.921] | -0.008* | 0.902 | 0.867 | -0.013* | 0.938 | 2.14 |
| Final - 2-hop/era down-weighting | 0.901 [0.889, 0.913] | -0.016* | 0.891 | 0.856 | -0.024* | 0.927 | 2.16 |
| Final - MMR (no penalty, no cap) | 0.919 [0.907, 0.930] | +0.002 | 0.906 | 0.883 | +0.003 | 0.935 | 1.98 |
| Final - depth term (prior only) | 0.897 [0.885, 0.910] | -0.019* | 0.890 | 0.854 | -0.026* | 0.922 | 2.19 |
| Baseline: random | 0.328 [0.317, 0.338] | -0.589* | 0.242 | 0.250 | -0.630* | 0.373 | 1.65 |
| Baseline: most-linked (S_deg) | 0.253 [0.236, 0.268] | -0.664* | 0.089 | 0.154 | -0.726* | 0.240 | 2.08 |
| Reference: article link order | 0.939 [0.930, 0.948] | +0.022* | 0.928 | 0.918 | +0.038* | 0.952 | 2.06 |

## 10. All artworks: LINKED: English clicks, only cards linked in the article (clicks only) (309 artworks)

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | MAP@5 | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|---|
| Final model | 0.942 [0.928, 0.954] | +0.000 | 0.924 | 0.928 | +0.000 | 0.952 | 1.52 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.837 [0.819, 0.856] | -0.105* | 0.806 | 0.814 | -0.114* | 0.826 | 1.52 |
| Final, rank prior | 0.942 [0.929, 0.954] | +0.000 | 0.923 | 0.927 | -0.002 | 0.952 | 1.52 |
| Final, full ArtEmis prior (pow 1) | 0.922 [0.907, 0.935] | -0.020* | 0.906 | 0.910 | -0.018* | 0.931 | 1.52 |
| Final, half ArtEmis prior (pow 0.5) | 0.931 [0.917, 0.944] | -0.011* | 0.914 | 0.917 | -0.011* | 0.939 | 1.52 |
| Final, old hub dampening (beta 1) | 0.938 [0.924, 0.950] | -0.004 | 0.921 | 0.924 | -0.004 | 0.948 | 1.52 |
| Final, no hub dampening (beta 0) | 0.935 [0.922, 0.948] | -0.006 | 0.917 | 0.918 | -0.010 | 0.948 | 1.52 |
| Final, start level u=2 | 0.904 [0.888, 0.919] | -0.038* | 0.877 | 0.877 | -0.051* | 0.909 | 1.52 |
| Final - text similarity | 0.920 [0.906, 0.934] | -0.022* | 0.892 | 0.903 | -0.026* | 0.930 | 1.51 |
| Final - PPR | 0.941 [0.928, 0.953] | -0.001 | 0.922 | 0.925 | -0.003 | 0.949 | 1.52 |
| Final - 2-hop/era down-weighting | 0.941 [0.928, 0.953] | -0.001 | 0.921 | 0.926 | -0.002* | 0.952 | 1.52 |
| Final - MMR (no penalty, no cap) | 0.938 [0.925, 0.950] | -0.004 | 0.920 | 0.923 | -0.005 | 0.949 | 1.51 |
| Final - depth term (prior only) | 0.929 [0.915, 0.942] | -0.013* | 0.911 | 0.910 | -0.018* | 0.939 | 1.52 |
| Baseline: random | 0.792 [0.779, 0.806] | -0.149* | 0.727 | 0.751 | -0.177* | 0.780 | 1.51 |
| Baseline: most-linked (S_deg) | 0.773 [0.751, 0.793] | -0.169* | 0.709 | 0.722 | -0.206* | 0.730 | 1.52 |
| Reference: article link order | 0.932 [0.917, 0.945] | -0.010 | 0.906 | 0.904 | -0.024* | 0.954 | 1.51 |

## 11. All artworks: LINKED, position-adjusted clicks (clicks only) (309 artworks)

| Variant | NDCG@5 [95% CI] | dNDCG@5 vs final | NDCG@3 | MAP@5 | dMAP@5 | MRR | Type entropy top-5 |
|---|---|---|---|---|---|---|---|
| Final model | 0.939 [0.926, 0.951] | +0.000 | 0.918 | 0.928 | +0.000 | 0.952 | 1.52 |
| Old model (rank, ArtEmis, hub 1, u=2) | 0.846 [0.827, 0.864] | -0.093* | 0.813 | 0.814 | -0.114* | 0.826 | 1.52 |
| Final, rank prior | 0.938 [0.924, 0.950] | -0.001 | 0.916 | 0.927 | -0.002 | 0.952 | 1.52 |
| Final, full ArtEmis prior (pow 1) | 0.926 [0.911, 0.939] | -0.013* | 0.906 | 0.910 | -0.018* | 0.931 | 1.52 |
| Final, half ArtEmis prior (pow 0.5) | 0.930 [0.916, 0.943] | -0.009* | 0.910 | 0.917 | -0.011* | 0.939 | 1.52 |
| Final, old hub dampening (beta 1) | 0.936 [0.923, 0.949] | -0.003 | 0.916 | 0.924 | -0.004 | 0.948 | 1.52 |
| Final, no hub dampening (beta 0) | 0.926 [0.912, 0.939] | -0.013* | 0.904 | 0.918 | -0.010 | 0.948 | 1.52 |
| Final, start level u=2 | 0.902 [0.886, 0.918] | -0.037* | 0.875 | 0.877 | -0.051* | 0.909 | 1.52 |
| Final - text similarity | 0.921 [0.907, 0.935] | -0.018* | 0.892 | 0.903 | -0.026* | 0.930 | 1.51 |
| Final - PPR | 0.937 [0.923, 0.949] | -0.002 | 0.915 | 0.925 | -0.003 | 0.949 | 1.52 |
| Final - 2-hop/era down-weighting | 0.938 [0.925, 0.950] | -0.001 | 0.915 | 0.926 | -0.002* | 0.952 | 1.52 |
| Final - MMR (no penalty, no cap) | 0.937 [0.924, 0.949] | -0.002 | 0.917 | 0.923 | -0.005 | 0.949 | 1.51 |
| Final - depth term (prior only) | 0.928 [0.913, 0.941] | -0.012* | 0.907 | 0.910 | -0.018* | 0.939 | 1.52 |
| Baseline: random | 0.800 [0.786, 0.814] | -0.139* | 0.736 | 0.751 | -0.177* | 0.780 | 1.51 |
| Baseline: most-linked (S_deg) | 0.768 [0.748, 0.789] | -0.171* | 0.701 | 0.722 | -0.206* | 0.730 | 1.52 |
| Reference: article link order | 0.914 [0.899, 0.927] | -0.025* | 0.882 | 0.904 | -0.024* | 0.954 | 1.51 |
