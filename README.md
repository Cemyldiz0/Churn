# Cuvio – Telecom Customer Churn Prediction & Behavioural Insight System

Capstone project (Bahçeşehir University, 2026) – Cem Yıldız (AI Engineering), Ezgi Karadeniz & Gönül Beyza Akbaş (Management Engineering).

Cuvio scores every customer for churn risk, explains *why* (SHAP / LIME, global, per-customer and per-segment), groups customers (CLV segments + K-Means), and turns that into a ranked retention action matrix, all behind a FastAPI service and a React dashboard.

## Generic mode (any churn dataset)

Upload any churn Excel/CSV → columns are understood automatically (rules → multilingual embedding → Claude) → you review and approve → a model is trained → one chart per column. See **`docs/08_jenerik_sistem.md`** for how each part works.

```bash
uvicorn cuvio.api.app:app --port 8000        # API (manifest-driven)
cd frontend && npm run dev                    # UI on :5173
python -m pytest tests -q                     # 29 tests
python -m cuvio.synth --input data/raw/Data_2025.xlsx --target churn --rows 30000   # synthetic data
```

## Run with Docker (recommended)

Only requirement: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running).

```bash
git clone https://github.com/Cemyldiz0/Churn.git
cd Churn
docker compose up --build        # first build downloads ~2 GB of ML libraries; later starts take seconds
```

Then open **http://localhost:8080**. Stop with `Ctrl+C`; `docker compose down` removes the containers (add `-v` to also wipe uploaded datasets).

| Service | URL |
|---|---|
| Cuvio UI | http://localhost:8080 |
| API + Swagger | http://localhost:8000/docs |
| MLflow experiment tracker (optional) | `docker compose --profile dev up` → http://localhost:5000 |

What you get out of the box:

- **A ready dataset.** The image ships with the trained models (`artifacts/models/data_2025`) and the processed reference data, so every screen works immediately, with no training step.
- **Your own data.** On the *Datasets* page upload any churn Excel/CSV, review the detected columns, approve and train. `data/external/ibm_telco_churn.csv` in this repo is a good file to try. The column-matching embedding model is baked into the image, so no download happens at runtime.
- **Persistence.** Uploaded datasets, their models and the admin settings live in Docker volumes (`cuvio-datasets`, `cuvio-runtime`) and survive restarts and rebuilds.
- **Optional AI text.** Narrative insights use Claude. Copy `.env.example` to `.env` and set `ANTHROPIC_API_KEY` to enable them; without a key the app falls back to template text and everything else works.

If port 8080 or 8000 is taken, put `CUVIO_UI_PORT=9090` and/or `CUVIO_API_PORT=9000` in `.env`.

## Run for development

```bash
pip install -r requirements.txt
uvicorn cuvio.api.app:app --reload --port 8000              # API
cd frontend && npm install && npm run dev                   # UI on :5173 (proxies /api → :8000)
python -m pytest tests -q                                   # tests
```

## Reproduce the bundled models

```bash
python -m cuvio.data --input data/raw/Data_2025.xlsx --target churn --schema schemas/data_2025.json   # clean + profile -> data/processed/v2
python -m cuvio.features --processed data/processed/v2      # derived features
python -m cuvio.modeling --processed data/processed/v2      # train + registry -> artifacts/models/data_2025
python -m cuvio.explain --processed data/processed/v2       # SHAP / LIME
python -m cuvio.segmentation --processed data/processed/v2  # K-Means segments
```

If you retrain with different library versions, update `docker/constraints.txt` so the Docker image can load the new models.

## Project layout

```
cuvio/         Python package: api/ (FastAPI) · data/ · features/ · modeling/ · explain/ · segmentation/
               retention/ · insights/ (Claude) · nlp/ (column understanding) · datasets/ (upload → train) · synth/
frontend/src/  React dashboard: pages/ · components/ · api.js
artifacts/     models/<dataset>/ (trained bundles, metrics, explanations) · reports/figures/
data/          raw/ · processed/v2 (bundled reference data) · external/ (sample dataset) · test/
schemas/       dataset schema for the bundled dataset
tests/         API, dataset pipeline and NLP tests
docs/          data audit, plan, feature dictionary, EDA report, system description
```

## Bundled models (`data_2025`)

| Key | Features | Algorithm | Test ROC-AUC | Purpose |
|---|---|---|---|---|
| `production` | core | Random Forest | 0.992 | Full model – uses spending |
| `behavioral` | behavioural only (no monetary) | Random Forest | 0.819 | Catches behaviour deterioration before spending drops |

Both are switchable from the Admin page.
