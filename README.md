# Cuvio – Telecom Customer Churn Prediction & Behavioural Insight System

Capstone project (Bahçeşehir University, 2026) – Cem Yıldız (AI Engineering), Ezgi Karadeniz & Gönül Beyza Akbaş (Management Engineering).

Cuvio scores every customer for churn risk, explains *why* (SHAP / LIME, global, per-customer and per-segment), groups customers (CLV segments + K-Means), and turns that into a ranked retention action matrix, all behind a FastAPI service and a React dashboard.

## Generic mode (any churn dataset)

Upload any churn Excel/CSV → columns are understood automatically (rules → multilingual embedding → Claude) → you review and approve → a model is trained → one chart per column. Nothing in the code names a column or a segment: datasets without a CLV column (e.g. IBM Telco) get a spend-based value estimate, and the UI hides sections that have no counterpart in the active dataset. See **`docs/06_jenerik_sistem.md`** for how each part works and **`docs/03_mimari.md`** for the code structure.

```bash
uvicorn cuvio.api.app:app --port 8000        # API (manifest-driven)
cd frontend && npm run dev                    # UI on :5173
python -m pytest tests -q                     # tests
python -m cuvio.synth --input data/raw/Data_2025.xlsx --target churn --rows 30000   # synthetic data
```

## Run with Docker (recommended)

Only requirement: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running).

```bash
git clone https://github.com/Cemyldiz0/Churn.git
cd Churn
docker compose up --build        # first build downloads ~2 GB of ML libraries and the model bundle; later starts take seconds
```

While the repository is private the model bundle needs a GitHub token at build time: `GH_TOKEN=$(gh auth token) docker compose up --build` (PowerShell: `$env:GH_TOKEN = gh auth token; docker compose up --build`). The token is passed as a build secret and is not stored in the image.

Then open **http://localhost:8080**. Stop with `Ctrl+C`; `docker compose down` removes the containers (add `-v` to also wipe uploaded datasets).

| Service | URL |
|---|---|
| Cuvio UI | http://localhost:8080 |
| API + Swagger | http://localhost:8000/docs |
| MLflow experiment tracker (optional) | `docker compose --profile dev up` → http://localhost:5000 |

What you get out of the box:

- **A ready dataset.** The build downloads the trained models and the processed reference data from the GitHub Release named in `model_bundle.json` (sha256-verified), so every screen works immediately, with no training step.
- **Your own data.** On the *Datasets* page upload any churn Excel/CSV, review the detected columns, approve and train. `data/external/ibm_telco_churn.csv` in this repo is a good file to try. The column-matching embedding model is baked into the image, so no download happens at runtime.
- **Persistence.** Uploaded datasets, their models and the admin settings live in Docker volumes (`cuvio-datasets`, `cuvio-runtime`) and survive restarts and rebuilds.
- **Optional AI text.** Narrative insights use Claude. Copy `.env.example` to `.env` and set `ANTHROPIC_API_KEY` to enable them; without a key the app falls back to template text and everything else works.

If port 8080 or 8000 is taken, put `CUVIO_UI_PORT=9090` and/or `CUVIO_API_PORT=9000` in `.env`.

## Run for development

```bash
pip install -r requirements-dev.txt -c docker/constraints.txt   # same pinned versions the bundled models were trained with
python scripts/model_bundle.py fetch                        # trained models + processed data from the GitHub Release (private repo: set GH_TOKEN first)
uvicorn cuvio.api.app:app --reload --port 8000              # API
cd frontend && npm install && npm run dev                   # UI on :5173 (proxies /api → :8000)
python -m pytest tests -q                                   # tests (incl. a regression test on the bundled models)
ruff check .                                                # lint
```

CI (`.github/workflows/ci.yml`) runs the linter, the tests and the frontend build on every push and pull request.

## Sign-in

The app opens on a public home page; the dashboard and every API route except `/api/health` need a session. Set the account in `.env`:

```
CUVIO_AUTH_USER=admin
CUVIO_AUTH_PASSWORD=<a long password>
```

The session is an HttpOnly cookie signed with a key derived from the password, valid for 12 hours; changing the password signs everyone out. Leave `CUVIO_AUTH_PASSWORD` empty to switch sign-in off (local development, tests).

## Put it online for a demo

The quickest way is a tunnel from the machine that runs the app; nothing is deployed and the address disappears when you stop it.

```bash
cd frontend && npm run build && cd ..            # the API serves frontend/dist itself when it exists
uvicorn cuvio.api.app:app --port 8000            # UI + API on one port
cloudflared tunnel --url http://localhost:8000   # prints a public https://….trycloudflare.com address
```

With Docker, point the tunnel at the UI container instead: `cloudflared tunnel --url http://localhost:8080`. Set `CUVIO_AUTH_PASSWORD` before sharing the address.

## Configuration

- **Constants** (role names, file names, labels, env variable names) live in `cuvio/core/constants.py`.
- **Thresholds** (leakage AUC, embedding acceptance, risk bands, upload limit…) live in `Settings` in `cuvio/core/config.py`. Override them for the whole install with `CUVIO_SETTINGS=<file.json>`, or for one dataset with `data/datasets/<id>/settings.json`, e.g. `{"embedding_accept": 0.7, "risk_high": 0.5}`.
- **Concepts** the system understands: `schemas/ontology.json`. **Retention actions** (value tier × risk level): `schemas/retention_rules.json`.

## Models live in a GitHub Release, not in the repo

Trained models (`artifacts/`) and processed data (`data/processed/`) are git-ignored to keep the repository small. `model_bundle.json` pins the release tag, asset name and sha256; `python scripts/model_bundle.py fetch` downloads, verifies and unpacks it.

To publish retrained models: bump `tag` in `model_bundle.json`, run `python scripts/model_bundle.py pack` (writes `dist/<asset>` and the new sha256), create the release with `gh release create <tag> dist/<asset>`, then commit `model_bundle.json`.

## Reproduce the bundled models

```bash
python -m cuvio.data --input data/raw/Data_2025.xlsx --target churn --schema schemas/data_2025.json   # clean + profile -> data/processed/v2
python -m cuvio.features --processed data/processed/v2      # derived features
python -m cuvio.modeling --processed data/processed/v2      # train + registry -> artifacts/models/data_2025
python -m cuvio.explain --processed data/processed/v2       # SHAP / LIME
python -m cuvio.segmentation --processed data/processed/v2  # K-Means segments
```

The `.joblib` files only load with the library versions pinned in `docker/constraints.txt`. If you retrain with different versions, update that file and publish a new release.

## Project layout

```
cuvio/         Python package
  core/          constants.py (all constants) · config.py (Paths + Settings) · helpers/ (class-based helpers)
  schemas/       DatasetSchema · Manifest · Ontology · API request models
  nlp/ data/ features/ modeling/ explain/ segmentation/ retention/ insights/ synth/   pipeline steps
  datasets/      upload → analyse → approve → train lifecycle
  api/           FastAPI: routers/ · services/ · state · runtime
frontend/src/  React dashboard: pages/ · components/ · api.js · constants.js
artifacts/     (git-ignored) models/<dataset>/ (trained bundles, metrics, explanations) · reports/figures/
data/          raw/ · processed/v2 (git-ignored, from the model bundle) · external/ (sample dataset) · test/
scripts/       model_bundle.py (pack / fetch the release bundle) · manual evaluation scripts
schemas/       ontology.json (concepts) · retention_rules.json · data_2025.json (schema of the bundled dataset)
tests/         API, dataset pipeline, NLP, core and regression tests
docs/          data audit, plan, architecture, feature dictionary, EDA report, system description
```

## Bundled models (`data_2025`)

| Key | Features | Algorithm | Test ROC-AUC | Purpose |
|---|---|---|---|---|
| `production` | core | Random Forest | 0.992 | Full model – uses spending |
| `behavioral` | behavioural only (no monetary) | Random Forest | 0.819 | Catches behaviour deterioration before spending drops |

Both are switchable from the Admin page.

## Known limits

- **One shared account.** Sign-in is a single username and password from `.env`, with no user management or roles. If `CUVIO_AUTH_PASSWORD` is empty the API is open to anyone who can reach it. Uploads are capped by `Settings.max_upload_mb` (50 MB).
- **Training jobs run in the server process.** Run a single worker; a restart marks a running job as failed and it has to be started again.
- **Estimated value is not a CLV model.** For datasets without a CLV column, value is a spend quartile, not a prediction of future value.
- **Retention costs and uplifts are placeholders** to be set by the business team.
- **Free-text columns** are detected but not used by the model.
