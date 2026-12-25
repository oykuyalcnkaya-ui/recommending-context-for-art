# ArtContext app: one container = the React app + the FastAPI backend with the FINAL model.
# Build context = the project folder that contains demo/, final/, feedback/, ablation/ (the zip root).
FROM node:22-slim AS web
WORKDIR /web
COPY demo/frontend/package.json demo/frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY demo/frontend/ ./
# The real-user study is closed (25 Dec 2026): the main link opens the full app.
# To reopen the study, set VITE_STUDY=1 here and BAGLAM_STUDY_OPEN=1 below.
ENV VITE_STUDY=0
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 BAGLAM_STUDY_OPEN=0
WORKDIR /app
COPY demo/backend/requirements.txt demo/backend/requirements-server.txt demo/backend/
RUN pip install -r demo/backend/requirements.txt -r demo/backend/requirements-server.txt
COPY ablation/ablation_study.py ablation/
COPY feedback/feedback_motifs.py feedback/
COPY final/final_model.py final/final_model_v2.py final/type_prior_clicks.csv final/
COPY demo/backend/ demo/backend/
COPY demo/frontend/src/data/mock.json demo/frontend/src/data/mock.json
COPY --from=web /web/dist demo/frontend/dist
WORKDIR /app/demo/backend
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}"]
