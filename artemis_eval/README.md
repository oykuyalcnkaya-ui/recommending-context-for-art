# ArtEmis evaluation (cell R)

ArtEmis is used as an evaluation label only, not in the scoring. Nothing outside this folder was changed.

- `artemis_labels.py` (R1) matches pool artworks to ArtEmis paintings and labels every candidate card with viewer mentions (alias match + MiniLM). It downloads all-MiniLM-L6-v2 (ONNX) on its first run.
- `artemis_eval.py` (R2) scores the final, old and ablation variants (NDCG@5, MAP@5, bootstrap CIs) and computes agreement with the clickstream and survey labels.
- `results/` holds artemis_eval_report.md (all tables) and the match, summary and agreement CSVs. The label and evidence files contain or derive from ArtEmis sentences, so they are not in the repository; R1 writes them again.
- The ArtEmis file `artemisreviews - Contrastive.csv` is not included. Request it at https://www.artemisdataset.org and put it in the project root.

Run:
    python artemis_labels.py --big phase1_phase2_clean_1200artworks.csv --out results
    python artemis_eval.py   --big phase1_phase2_clean_1200artworks.csv --out results
Needs: pandas, numpy, onnxruntime, tokenizers<1 (or sentence-transformers).
