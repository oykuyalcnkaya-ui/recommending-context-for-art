# Real-user study: put the app online and collect data (app name: ArtContext, English UI)

The study compares two groups. People in the **ON** group use the full model, which learns from every swipe. People in the **OFF** group see the same app, but their swipes do not change the model. The server puts each person in a group at random and keeps the two groups the same size. Nobody can tell which group they are in, because the app looks identical for both.

What a participant does (about 10 minutes):
1. Reads a short English intro, ticks the consent box and, if they like, types a nickname. There is no login, name or email.
2. Answers the 3 onboarding questions.
3. Sees **10 artworks**. The first one is one of the 9 survey artworks, and the app picks each next one. On each artwork they swipe or rate the cards, and they can move on at any time.
4. Gives an optional 1–5 rating ("How useful were the cards?") and an optional comment.

What gets saved: every artwork opened, every card shown and swiped (with its rank and score parts), every early skip, the time, the group and the final rating. Each person has a random code.

---

## 0. Try it on your Mac first (optional, 5 minutes)

Start the backend and frontend as in `demo/README.md`, then open **http://localhost:5173/?study=1** and go through it once.
Your data is in `demo/backend/data/study.db`. Download it as CSV:
- http://127.0.0.1:8000/export/participants.csv
- http://127.0.0.1:8000/export/events.csv

(On your own computer these links need no password.)

To start again with an empty database, stop the backend and delete `demo/backend/data/study.db`.

---

## 1. Put the project on GitHub (private), about 5 minutes

Render deploys from a GitHub repository, so the code has to be there first.

1. Install **GitHub Desktop** (desktop.github.com) and sign in with your GitHub account. Create a free account first if you don't have one.
2. Unzip `baglam_app.zip`, for example into `Documents/baglam_app`. The top of the folder must contain `Dockerfile`, `render.yaml`, `demo/`, `final/`, `feedback/` and `ablation/`. It also holds the hidden files `.gitignore` and `.dockerignore`, which Finder hides (press Cmd+Shift+. to see them).
3. *(Recommended)* If you ran the backend on your Mac and it finished downloading the artwork titles and images, copy your `demo/backend/data/artwork_meta.json` into the new folder. The online app then starts with every title and image ready. Without the file it downloads them itself in about a minute after each start.
4. In GitHub Desktop, choose **File → Add Local Repository…** and pick the folder. It says "this directory does not appear to be a Git repository", so click **create a repository**, then **Create Repository**.
5. Click **Publish repository** and keep **"Keep this code private"** ticked.

## 2. Create the online app on Render (free), about 10 minutes

1. Go to **render.com**, choose **Get Started**, and sign up **with GitHub**. A free account needs no credit card.
2. In the dashboard, choose **New → Blueprint**. Connect your GitHub account if asked, and give Render access to the `baglam_app` repository.
3. Pick the repository. Render reads `render.yaml` and shows two things:
   - **baglam**, a web service (Free) that runs the app and the model;
   - **baglam-db**, a Postgres database (Free) that holds the study data.
   Click **Apply** (or **Deploy Blueprint**).
4. The first build takes about 5–10 minutes. Open the **baglam** service and watch **Logs**. It is ready when you see:
   ```
   ArtContext API (final v2 (click-learned type prior)): 1112 artworks, 14378 cards loaded ...
   Study data: Postgres (DATABASE_URL)
   Serving the app from /app/demo/frontend/dist
   ```
5. The address at the top of the service page, something like `https://baglam-xxxx.onrender.com`, is the **participant link**.
6. Find your **export password**: open the **baglam** service, go to **Environment**, find `BAGLAM_EXPORT_TOKEN`, and click the eye icon to reveal it. Keep it private.
7. Do one test run yourself with the nickname `test`. Then check the data arrived:
   `https://baglam-xxxx.onrender.com/export/summary?token=YOUR_TOKEN`

The normal demo (gallery, graph, level panel) is still available at `https://baglam-xxxx.onrender.com/?demo=1`.

## 3. Run the study

- Send the participant link to 10–20 people (more is better). Each person should finish in one go. If they reload the page, they can press "Continue where you left off" to continue.
- **Free-plan sleep:** after 15 minutes with no visitors, the service sleeps. The next visitor waits about a minute and sees "Waking up the server…". No data is lost. If you run a session with a group, open the link yourself a minute before.
- **The free database is deleted 30 days after you create it**, with a 14-day grace period. Download the data (step 4) as soon as the study ends, and once in between to be safe.
- If you change the code, commit and **Push origin** in GitHub Desktop. Render rebuilds and redeploys automatically, and the database keeps its data.

## 4. Download and analyse the data

In Terminal, from the project folder:

```bash
python demo/study/analyze_study.py --url https://baglam-xxxx.onrender.com --token YOUR_TOKEN --exclude test
```

It downloads both CSV files and writes everything to `demo/study/study_results/`:
- `study_report.md`: the results.
  - ON vs OFF positive-swipe rate ("Just right" + "Go deeper"), with a 95% bootstrap CI and a permutation p-value.
  - **Change from artworks 1–5 to 6–10 in each group**. This is the main personalisation test: both groups start with the same untrained model, and only ON learns.
  - Depth-mismatch rate ("Too basic" + "Basics first"), the top-ranked card only, skips, and the end rating.
- `by_artwork.csv` and `positive_by_artwork.png`: the rate at artwork 1, 2, …, 10 for each group.
- `per_participant.csv`, `participants_raw.csv` and `events_raw.csv`: the raw data (comments are in `participants_raw.csv`).

Options:
- `--exclude test,anothername` leaves out your own test runs, by nickname or participant code.
- `--min-swipes 5` leaves out people with fewer swipes (5 is the default).

If you saved the CSVs by hand: `python demo/study/analyze_study.py participants.csv events.csv`.

---

### Why there is no Vercel step

The coordinator's plan used Vercel for the frontend and Render for the backend. The Docker image builds the React app and the backend serves it from the same address, so a single Render service is enough. That means one account, one link, and no cross-site settings. If you still want the frontend on Vercel, build it with `VITE_API_URL=https://baglam-xxxx.onrender.com VITE_STUDY=1`.

### Settings (Render → baglam → Environment)

| Variable | What it does |
|---|---|
| `DATABASE_URL` | Set automatically from baglam-db. Without it, data goes to a SQLite file, which Render's free disk loses on every restart. |
| `BAGLAM_EXPORT_TOKEN` | The password for `/export/...`. |
| `BAGLAM_STUDY_ARTWORKS` | The number of artworks per person (default 10). |

### Files

- `demo/backend/study.py`: the database tables and CSV export.
- `demo/backend/app.py`: the `/study/*` endpoints, the group assignment, and the rebuilding of a session after a restart.
- `demo/frontend/src/StudyApp.jsx` and `src/lib/study.js`: the participant screens.
- `demo/study/analyze_study.py`: the analysis.
- `Dockerfile`, `render.yaml` and `.dockerignore` at the top of the project folder: the deployment.
