# Recommending Context for Understanding Art

**[Try the live app](https://baglam.onrender.com)**: nothing to install. It runs on a free server that sleeps when nobody uses it, so the first load can take about a minute.

Course project, VBA343E Recommender Systems.

**Authors:** Sudenaz Bayırlı and Öykü Yalçınkaya. Both worked on all stages.

Museums and Wikipedia surround a painting with hundreds of facts. This project recommends which five to read first. For a chosen artwork it ranks short **context cards** (artist, movement, main subject, historical context, genre, technique, influence) from a knowledge graph, and it adapts to the reader's level and swipes.

- **Data:** 1,112 artworks and 1,678 contexts, giving 14,015 artwork-card pairs, built from Wikidata and English Wikipedia.
- **Relevance:** which article Wikipedia readers open next from the artwork's article (public clickstream, Dec 2025 to Nov 2026, 17 languages).
- **App:** a FastAPI backend and a React frontend, "ArtContext".

## How the model works

1. **Prior score.** Text similarity (TF-IDF + LSA) and personalised PageRank are combined 60/40. Cards that hang on almost every artwork, such as oil paint, are damped. The result is multiplied by a card-type weight learned from reader clicks.
2. **Depth.** Every card has a layer: 1 basics, 2 context, 3 details. Cards near the reader's level score higher. The level starts from three onboarding questions.
3. **Balance.** λ moves from 0.70 (mostly prior) towards 0.35 (mostly depth) as the reader opens more artworks.
4. **Diversity.** An MMR-style step lowers the score of repeated card types.
5. **Feedback.** Swipes update the reader's level, liked card types and liked parts of the graph.

**Keeping test data out of training.** Artworks are split in half at random (seed 2026, `final/split_fixed.csv`). Settings and type weights use the tuning half only. All results below are on the other half. The six survey artworks are never used for tuning. The choice to add the click-learned type weights was made after seeing baseline results on the test half, so read the gain over v1 with that in mind.

## Results

Held-out artworks, all methods at the first visit of a new reader. Scores have two decimals, or three where methods are close and the difference matters. The full tables are linked below.

| Method | NDCG@5 | NDCG@10 | Recall@5 | MAP@5 |
|---|---|---|---|---|
| **Final model (v2)** | **0.919** | **0.936** | **0.926** | **0.873** |
| Same model without click-learned type weights (v1) | 0.89 | 0.91 | 0.92 | 0.85 |
| Our first model | 0.69 | 0.72 | 0.90 | 0.61 |
| TF-IDF text similarity | 0.87 | 0.89 | 0.91 | 0.81 |
| BM25 | 0.87 | 0.89 | 0.90 | 0.80 |
| Personalised PageRank only | 0.34 | 0.47 | 0.66 | 0.22 |
| Random order | 0.30 | 0.43 | 0.46 | 0.23 |
| Most-clicked card types first | 0.926 | 0.940 | 0.937 | 0.882 |
| LambdaMART (LightGBM) | 0.946 | 0.955 | 0.961 | 0.916 |

The first three rows and the random row use 536 test artworks. The others come from the baseline script, which has 537. Recall@5 is computed on 537 for every row. It is high for all text methods because an artwork has only about 12 cards.

- Two baselines score higher. Sorting by card type alone does slightly better (NDCG@5 0.926 against our 0.919), and LambdaMART does better still (0.946). Our model has a more varied top five than either (type entropy 2.17 against 1.85 and 1.87 bits) and adapts to the reader.
- **Real-user test** (44 people started, 34 analysed): no clear difference between feedback on and off. Positive swipes were 76% and 77% (p = 0.89). The study used the cards as they were before the main-subject correction of 26 December.
- **Simulation** (600 users built from survey answers): feedback adds 0.03 NDCG@5. This checks behaviour, not relevance.
- **ArtEmis viewer comments** and an **88-person survey** are extra human checks.
- **Methods from the lectures** (neighbourhoods, SLIM, matrix factorization, factorization machine) were tried on the survey ratings in [course_methods/](course_methods/course_methods.ipynb). The best one, item-item cosine, has an error (RMSE) of 0.89 rating points, against 0.93 for person and card averages. They need ratings for every card, which only the 30 survey cards have, so they are not in the app.

Full tables: [final model](final/results/v2/clickstream_v2_report.md), [baselines](final/results/baselines/baselines_report.md), [Recall@K](final/results/recall_at_k.csv), [simulation](final/results/v2/simulation/sim_report.md), [survey](final/results/v2/survey/survey_final_report.md), [ArtEmis](artemis_eval/results/artemis_eval_report.md), [user study](demo/study/results/study_report.md).

### What did not work

- **Collaborative filtering** (SVD, BPR and others in `main_subject/exam_original.ipynb`): common materials such as oil paint and canvas took over the lists, so we moved to a content and graph model.
- **ArtEmis as a type weight:** it lowered the click scores, so tuning removed it. It is now only an evaluation label.
- **A new rule for judging the reader's level** (`level_rule/`): it scored lower in the simulation, so it is not in the app.

## Optional: run it yourself

You don't need this to see the app. Use it to run the code or check the results.

Python 3.10 or newer.

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python recommend.py "The Starry Night"                 # five cards for a new reader
python recommend.py "The Starry Night" --level 3       # the same painting for an expert
```

### Run the app

Needs Node 18 or newer. Use two terminals.

```bash
cd demo/backend && uvicorn app:app --port 8000
cd demo/frontend && npm install && npm run dev         # open http://localhost:5173
```

The header should say **Live model · 1112 artworks**. More detail is in [demo/README.md](demo/README.md).

### Reproduce the main results

Run these from the project root. The first two take a few minutes together, and the third repeats them.

```bash
python -m zipfile -e clickstream/prep/wikitext.zip clickstream/prep/
CARDS=demo/backend/data/phase1_phase2_clean_1200artworks.csv
python final/final_v2_build.py --big $CARDS --out out/v2                  # final model, ablations
python final/baselines_eval.py --big $CARDS --out out/baselines --seeds 1 # baselines
python final/recall_at_k.py --big $CARDS --out out/recall                 # both again, with Recall@K
```

The first command writes `final/type_prior_clicks.csv` again with the same numbers. LightGBM results can differ slightly between library versions, in the third decimal.

## Folders

| Folder | Contents |
|---|---|
| `main_subject/` | Notebooks and script that collect the artworks and cards from Wikidata and Wikipedia |
| `influence_cards/` | Influence cards from a directed graph of stated Wikidata relations |
| `main_subject_fix/` | The 26 December correction that put missing main subjects back |
| `clickstream/` | Download and filtering of the clickstream, relevance labels, first ablation |
| `ablation/` | Core recommender functions and the first ablation study |
| `feedback/` | Learning from swipes (level, card types, graph motifs) |
| `final/` | Final model, tuning, baselines, survey check, simulation, results |
| `artemis_eval/` | Check against ArtEmis viewer comments |
| `survey/` | Google Form generator, survey cards and analysis |
| `demo/` | The app, the user-study mode and its analysis |
| `course_methods/` | Lecture methods (kNN, SLIM, matrix factorization, factorization machine) on the survey ratings |
| `overload_check/`, `level_rule/`, `checks/` | Smaller side checks |

The dataset is `demo/backend/data/phase1_phase2_clean_1200artworks.csv`.

## Participants' answers

- **Survey** (107 people, 88 after removing those who gave every card the same rating): `survey/six/responses.csv` and `responses_clean.csv`.
- **App study** (44 people): `demo/study/data/participants.csv` and `events.csv`.

No names or email addresses were asked for. Participants were told that their answers are anonymous and used only for this course project, so please do not share these files or use them for anything else.

```bash
CARDS=demo/backend/data/phase1_phase2_clean_1200artworks.csv
python final/final_v2_rerun.py --big $CARDS --out out/v2 --only survey    # survey check
python final/final_v2_rerun.py --big $CARDS --out out/v2 --only sim       # simulation, several minutes
python demo/study/analyze_study.py demo/study/data/participants.csv demo/study/data/events.csv --out out/study
```

The study ran on the cards as they were before 26 December, so row numbers in `events.csv` refer to that file (`git show 131e264:demo/backend/data/phase1_phase2_clean_1200artworks.csv`).

## Timeline

| Date (2026) | Step |
|---|---|
| 8 Nov | Course homework that led to the project: collaborative filtering with Surprise on a small graph of 30 artworks and 18 context cards |
| 21-22 Nov | Course homework that led to the project: neural collaborative filtering (NeuMF) with 5-fold cross-validation, no significant gain over the item-bias baseline |
| 4 Dec | Project defined as content- and graph-based. First card files checked: most cards had only 1-3 words of text, and the Adamic-Adar score was 0 for most pairs |
| 8 Dec | Official course project guideline released |
| 9 Dec | ArtEmis viewer comments matched to the cards, first benchmark with three random seeds on that data |
| 16 Dec | Card collector split into steps, main subjects added |
| 17-18 Dec | Survey built and sent, first ablation code, app started |
| 20 Dec | Survey analysed, clickstream becomes the main evaluation, feedback loop, model tuned |
| 21 Dec | Baselines, click-learned type weights (v2), ArtEmis check, influence cards rebuilt, app online |
| 22-25 Dec | Real-user study prepared, run and closed |
| 26 Dec | Missing main subjects restored, all evaluations rerun |
| 27 Dec | Lecture methods tried on the survey ratings, Recall@K added, all project code collected in this repository |

Also done before 16 December, without a recorded date: the first project plan, the 45-card survey text, the idea of simulated user types, the formula for a new reader's starting level, and the move to about 1,200 artworks with three depth layers.

The steps up to 9 December come from our own notes and are not in the commit history. Their benchmark used different data and labels, so its scores are not comparable with the results above.

The commit history holds the app's development from 21 December. The research code was kept outside Git until 27 December, so it arrives in the last commits.

## Not in this repository

- **The ArtEmis comments**, which have to be requested from [their authors](https://www.artemisdataset.org).
- **Raw clickstream dumps** (several GB). `clickstream/clickstream_prep.py` downloads them. The filtered rows we use are included.

To rebuild the dataset correction, first get the card file from before it:

```bash
mkdir -p main_subject_fix/before
git show 545ceda^:demo/backend/data/phase1_phase2_clean_1200artworks.csv > main_subject_fix/before/cards_before_subject_fix.csv
python main_subject_fix/code/build_final.py out_cards.csv
```

## Sources and AI tools

- Data: [Wikidata](https://www.wikidata.org) (CC0), Wikipedia text (CC BY-SA 4.0), [Wikimedia clickstream](https://dumps.wikimedia.org/other/clickstream/) (CC0), ArtEmis (Achlioptas et al., 2021), images from Wikimedia Commons.
- Libraries: pandas, NumPy, scikit-learn, NetworkX, LightGBM, FastAPI, React, react-force-graph. The `all-MiniLM-L6-v2` model is used to match ArtEmis comments to cards.
- AI tools: Claude (Anthropic) was used to write and review code, run the evaluations and draft documentation, including this README.
