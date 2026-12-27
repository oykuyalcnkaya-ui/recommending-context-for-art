# Sensitivity of the user simulation

300 simulated users per scenario (same construction as final_simulation.py), n = 0-15. Each row changes one assumption. Cells: NDCG@5 gain of the part over n = 1-15 (full final model minus the variant without that part); `*` = 95% bootstrap CI over users excludes 0. Positive = the part helps.

| Scenario | Final NDCG@5 | Feedback (all) | Lambda decay | Depth learning | Type taste | Node motifs | Motif recovery |
|---|---|---|---|---|---|---|---|
| Baseline (as in final_simulation.py) | 0.847 | +0.032* | -0.002 | +0.005* | +0.012* | +0.012* | 56% |
| Noise 0.00 | 0.848 | +0.033* | -0.002 | +0.004* | +0.011* | +0.012* | 57% |
| Noise 0.25 | 0.842 | +0.027* | -0.004* | +0.003 | +0.011* | +0.009* | 53% |
| Noise 0.40 | 0.840 | +0.025* | -0.002 | +0.003* | +0.011* | +0.010* | 50% |
| Node taste off (NODE_W 0) | 0.855 | +0.016* | -0.001 | +0.004* | +0.014* | -0.003* | 49% |
| Node taste weak (NODE_W 0.5) | 0.853 | +0.025* | -0.002 | +0.004* | +0.012* | +0.005* | 53% |
| Node taste strong (NODE_W 2) | 0.832 | +0.040* | -0.003 | +0.006* | +0.010* | +0.021* | 60% |
| Clicks: position-biased | 0.847 | +0.032* | -0.001 | +0.005* | +0.010* | +0.012* | 56% |
| Clicks: sharp (gain^3) | 0.851 | +0.035* | -0.002 | +0.005* | +0.013* | +0.013* | 57% |
| Clicks: greedy (best card) | 0.851 | +0.036* | -0.002 | +0.005* | +0.014* | +0.014* | 57% |
| Feedback steps x0.5 | 0.842 | +0.026* | -0.001 | +0.004* | +0.007* | +0.011* | 56% |
| Feedback steps x2 | 0.848 | +0.032* | -0.005* | +0.004 | +0.014* | +0.015* | 57% |
| Depth taste weak (LAYER_BETA 1) | 0.854 | +0.019* | -0.011* | -0.006* | +0.010* | +0.013* | 56% |
| Depth taste strong (LAYER_BETA 3) | 0.828 | +0.042* | +0.005* | +0.013* | +0.013* | +0.013* | 56% |
| Favourite share 0.3 | 0.843 | +0.020* | -0.001 | +0.005* | +0.010* | +0.005* | 43% |
