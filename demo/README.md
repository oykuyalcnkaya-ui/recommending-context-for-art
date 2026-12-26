# Bağlam demo (frontend + FastAPI backend)

```
demo/
  backend/   FastAPI app serving the FINAL model + graph-motif feedback Session
  frontend/  React + Vite app (Turkish UI)
  scripts/   build_mock_data.py -> frontend/src/data/mock.json (artworks, Turkish survey cards, KG neighbours)
```
The backend imports, without changing them: `final/final_model.py` (FINAL settings, `final_prior`,
`start_level`), `feedback/feedback_motifs.py` (`MotifModel`, `Session`, `explain`) and
`ablation/ablation_study.py`. Keep the project folder layout (demo/, final/, feedback/, ablation/ side by side).

## Real-user study (A/B test) and putting the app online

See **[STUDY.md](STUDY.md)**: participant mode (`?study=1`), logging, CSV export, the analysis script, and step-by-step free hosting on Render.

## Run it (two terminals, backend first)

1. **Backend** (Python 3.10+):
   ```
   cd demo/backend
   pip install -r requirements.txt
   uvicorn app:app --port 8000
   ```
   The CSV is already in `demo/backend/data/` (or set `BAGLAM_CARDS=/path/to/phase1_phase2_clean_1200artworks.csv`).
   It must print `ArtContext API (final v2 (click-learned type prior)): 1112 artworks, 14015 cards loaded ...` and keep running. Leave this terminal open.
   Check in the browser: http://127.0.0.1:8000/health shows `"artworks": 1112`.
   On first start it downloads titles, years and image names for all artworks from Wikidata in the background
   (~1 minute, saved to `data/artwork_meta.json`); the app shows the progress. `python meta.py` does the same by hand.

2. **Frontend** (Node 18+), in a second terminal:
   ```
   cd demo/frontend
   npm install
   npm run dev
   ```
   Open http://localhost:5173. The dev server forwards `/api` to the backend at 127.0.0.1:8000, so there are no
   CORS or localhost problems. Other backend address: `BAGLAM_API=http://host:port npm run dev`.

**How to tell it works:** the header shows **Canlı model · 1112 eser**. If it shows **Çevrimdışı demo · 9 eser**,
a red bar at the top says why (usually: the backend is not running, or not on port 8000). Start the backend; the
bar turns green with a **Canlı modele geç** button.

VS Code may underline `ablation_study`, `feedback_motifs`, `final_model` in app.py ("could not be resolved"). That is
only the editor: app.py adds those folders to the path when it runs. Opening the unzipped top folder in VS Code
picks up `.vscode/settings.json`, which removes the warning.

## API
| Endpoint | What it does |
|---|---|
| `POST /onboard` `{q1, q2, q3}` or `{}` | new session; u0 = `start_level(answers)` (no answers -> 1.0) |
| `GET /recommend?session_id&artwork=Q…` | ranked unseen cards for the artwork (max 5 per artwork), with score parts and `because` (= `Session.explain`) + user state. Moving to a new artwork calls `next_artwork()` |
| `POST /feedback` `{session_id, artwork, row, event}` | event = need_basics / too_basic / just_right / deep_dive / pass -> `Session.feedback`, returns the re-ranked cards + state |
| `GET /artworks` | all 1,112 artworks (title, artist, year, movement, image URL); the 9 survey artworks first |
| `GET /graph?artwork=Q…` | neighbourhood graph: the artwork, its contexts, its 10 most related artworks (idf-weighted shared contexts, generic hubs left out) and the contexts they share |
| `GET /collection` | all artworks as one map, each linked to its 3 most related artworks |
| `GET /health` | status, metadata cache progress |

`/recommend` and `/feedback` also return `state.next`: the suggested next artwork (related to this one and to the
learned motifs, not visited yet, small bonus for another movement) with the context they share.

App screens: searchable gallery of all artworks (search, movement filter, "Gezdiklerim"); artwork page with the
swipe deck and a "Sıradaki eser" suggestion; graph view with Komşuluk 2B / 3B (the graph grows as you open
artworks) and Koleksiyon 3B (all 1,112 artworks, coloured by movement, with search and fly-to).

Card texts: the 45 survey cards keep their Turkish label / relation / summary. Other cards the model picks get
the Turkish relation template for their type and the English Wikipedia summary (marked in the app).
Sessions live in memory (restart = all sessions gone), fine for a demo.

### "CERTIFICATE_VERIFY_FAILED" while fetching Wikidata (macOS)
`meta.py` uses certifi's certificate bundle (installed by `pip install -r requirements.txt`).
If you still see the error, run `pip install -U certifi` in the same venv, or start the backend with
`SSL_CERT_FILE=$(python -m certifi) uvicorn app:app --port 8000`.
