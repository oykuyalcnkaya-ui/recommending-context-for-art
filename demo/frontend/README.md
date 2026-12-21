# Bağlam demo frontend

React + Vite + Tailwind v4 + Framer Motion + react-force-graph-2d. Turkish UI. Talks to the FastAPI backend in ../backend (live model); falls back to the offline mock model when no backend answers. See ../README.md for how to run both.

## Run
    npm install
    npm run dev        # http://localhost:5173

## Screens
- Onboarding (src/components/Onboarding.jsx): the survey's 3 questions (S1 familiarity, S2 movement quiz, S3 preferred depth) -> u0.
- Artwork page (ArtworkPage.jsx): big image, swipeable card deck, feedback buttons, live re-ranked "next cards" list.
- Swipe card (SwipeCard.jsx): type chip, L1-L3 badge, "Neden burada" line (relation_tr), short text + "Devamını oku", score breakdown.
  Drag right = Tam bana göre, left = Geç, up = Daha derine. Keys: arrows, 1 = Çok basit, 2 = Önce temeller.
- Graph view (GraphView.jsx): artwork in the centre, KG neighbours on L1/L2/L3 rings, coloured by type.
- User panel (UserPanel.jsx): u_eff, global vs per-movement offset, level history, personalisation (1 - lambda), type preferences, feedback log.

## Data and logic
- src/data/mock.json is built by ../scripts/build_mock_data.py from the 45 survey cards + the 1,200-artwork CSV.
- src/lib/engine.js: one interface (onboard / recommend / feedback) with a live engine (FastAPI) and an offline engine.
- src/lib/recommender.js: the small client-side model used only in offline mode (old formulas, option-B style feedback).
- Images: put <qid>.jpg files in public/img/ to bundle them; otherwise they load from Wikimedia Commons.
