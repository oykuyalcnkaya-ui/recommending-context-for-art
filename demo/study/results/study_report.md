# Real-user study: feedback ON vs OFF

Participants: 44 started, 25 finished. Included (at least 5 swipes): **17 ON, 17 OFF**. Swipes analysed: 1185. Straight-liners (one answer for every card) included: 1.

Unit = participant (each person's rate counts once). CI = bootstrap 95% over participants, p = two-sided permutation test.

## 1. Overall

| Measure | ON | OFF | ON − OFF [95% CI] | p | Better if |
|---|---|---|---|---|---|
| Positive swipe rate | 0.758 | 0.768 | -0.009 [-0.143, 0.118] | 0.892 | higher |
| Positive rate, top-ranked card | 0.758 | 0.768 | -0.009 [-0.139, 0.122] | 0.897 | higher |
| Depth mismatch rate | 0.081 | 0.095 | -0.014 [-0.089, 0.056] | 0.739 | lower |
| Pass rate | 0.161 | 0.138 | 0.023 [-0.102, 0.159] | 0.750 | lower |
| End rating 1–5 (optional) | 3.909 | 3.929 | -0.019 [-0.506, 0.506] | 1.000 | higher |
| Artworks left early (skips) | 1.059 | 2.353 | -1.294 [-3.647, 1.000] | 0.290 | lower |

## 2. Learning over the task (artworks 6–10 minus 1–5)

Both groups start with the same model; only ON learns from the swipes. If personalisation works, ON's positive rate should rise more (or fall less) than OFF's, and its depth mismatch should drop more.

| Measure | ON change | OFF change | Difference in differences [95% CI] | p |
|---|---|---|---|---|
| Positive swipe rate | 0.047 | 0.084 | -0.037 [-0.220, 0.125] | 0.704 |
| Depth mismatch rate | -0.009 | -0.047 | 0.038 [-0.074, 0.172] | 0.628 |

## 3. Positive swipe rate by artwork

| Artwork | ON | OFF | people ON / OFF |
|---|---|---|---|
| 1 | 0.776 | 0.709 | 17 / 17 |
| 2 | 0.744 | 0.793 | 16 / 15 |
| 3 | 0.826 | 0.757 | 13 / 14 |
| 4 | 0.908 | 0.867 | 13 / 12 |
| 5 | 0.779 | 0.817 | 12 / 12 |
| 6 | 0.891 | 0.785 | 11 / 13 |
| 7 | 0.800 | 0.750 | 11 / 12 |
| 8 | 0.820 | 0.846 | 10 / 13 |
| 9 | 0.860 | 0.818 | 10 / 11 |
| 10 | 0.824 | 0.850 | 11 / 12 |

## 4. Engagement

- Swipes per person: ON 34.2, OFF 35.5
- Median time a card was on top (ms): ON 2874, OFF 2706
- Event mix: just_right 719, deep_dive 232, pass 150, too_basic 57, need_basics 27

## How to read this

- With 10–20 people the CIs will be wide; report the direction and the CI, not just p.
- Section 2 is the main personalisation test. Section 1 is diluted by the first cards, where both groups still use the same untrained model.
- Comments people left are in participants_raw.csv / the participants export (column comment).