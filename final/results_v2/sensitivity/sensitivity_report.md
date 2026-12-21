# Sensitivity of the user simulation

300 simulated users per scenario (same construction as final_simulation.py), n = 0-15. Each row changes one assumption. Cells: NDCG@5 gain of the part over n = 1-15 (full final model minus the variant without that part); `*` = 95% bootstrap CI over users excludes 0. Positive = the part helps.

| Scenario | Final NDCG@5 | Feedback (all) | Lambda decay | Depth learning | Type taste | Node motifs | Motif recovery |
|---|---|---|---|---|---|---|---|
| Baseline (as in final_simulation.py) | 0.847 | +0.029* | +0.002 | +0.011* | +0.009* | +0.012* | 56% |
| Noise 0.00 | 0.849 | +0.030* | +0.002 | +0.011* | +0.009* | +0.012* | 57% |
| Noise 0.25 | 0.843 | +0.024* | +0.001 | +0.008* | +0.008* | +0.010* | 52% |
| Noise 0.40 | 0.839 | +0.020* | +0.000 | +0.006* | +0.007* | +0.008* | 49% |
| Node taste off (NODE_W 0) | 0.859 | +0.015* | +0.005* | +0.011* | +0.009* | -0.005* | 48% |
| Node taste weak (NODE_W 0.5) | 0.855 | +0.022* | +0.002 | +0.011* | +0.010* | +0.004* | 53% |
| Node taste strong (NODE_W 2) | 0.827 | +0.035* | +0.000 | +0.010* | +0.008* | +0.019* | 59% |
| Clicks: position-biased | 0.847 | +0.029* | +0.004* | +0.012* | +0.009* | +0.011* | 56% |
| Clicks: sharp (gain^3) | 0.852 | +0.033* | +0.004* | +0.012* | +0.010* | +0.014* | 60% |
| Clicks: greedy (best card) | 0.853 | +0.035* | +0.003* | +0.012* | +0.010* | +0.015* | 59% |
| Feedback steps x0.5 | 0.840 | +0.021* | +0.003 | +0.007* | +0.005* | +0.010* | 55% |
| Feedback steps x2 | 0.847 | +0.029* | -0.003 | +0.008* | +0.010* | +0.012* | 56% |
| Depth taste weak (LAYER_BETA 1) | 0.856 | +0.014* | -0.007* | -0.001 | +0.007* | +0.012* | 55% |
| Depth taste strong (LAYER_BETA 3) | 0.825 | +0.039* | +0.007* | +0.020* | +0.011* | +0.012* | 57% |
| Favourite share 0.3 | 0.845 | +0.023* | +0.005* | +0.010* | +0.009* | +0.005* | 44% |
