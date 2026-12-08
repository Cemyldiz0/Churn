# Cuvio API imajı (cuvio/ paketi). Build context = proje kökü; docker-compose bunu ayarlar.
#   docker compose up --build
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    MLFLOW_DISABLE_AGENT_HINT=1 MPLBACKEND=Agg HF_HOME=/opt/hf
WORKDIR /app

# LightGBM / CatBoost / XGBoost için OpenMP çalışma zamanı
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

# Bağımlılıklar önce (katman önbelleği). torch'un CPU sürümü: GPU tekerleği ~2 GB daha büyük.
COPY docker/constraints.txt docker/constraints.txt
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0
COPY requirements.txt requirements.txt
RUN pip install -r requirements.txt -c docker/constraints.txt

# Kolon adı eşleştirme modeli imaja gömülür: ilk veri seti yüklemesinde indirme beklenmez, internet gerekmez.
ARG CUVIO_EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
ENV CUVIO_EMBEDDING_MODEL=${CUVIO_EMBEDDING_MODEL}
RUN python -c "import os; from sentence_transformers import SentenceTransformer; SentenceTransformer(os.environ['CUVIO_EMBEDDING_MODEL'])"
ENV HF_HUB_OFFLINE=1

# Hazır eğitilmiş modeller + işlenmiş referans veri: GitHub Release'ten indirilir, sha256 ile doğrulanır
# (sürüm model_bundle.json içinde). Uygulama eğitim yapmadan açılır.
COPY scripts/model_bundle.py scripts/model_bundle.py
COPY model_bundle.json model_bundle.json
# Repo gizliyse token build secret olarak verilir (imaja yazılmaz):  GH_TOKEN=$(gh auth token) docker compose up --build
# Build secret verilemeyen ortamlarda (ör. Coolify) aynı token build argümanı olarak da verilebilir; bu durumda imaj geçmişinde görünür.
ARG GH_TOKEN=""
RUN --mount=type=secret,id=gh_token,required=false \
    SECRET="$(cat /run/secrets/gh_token 2>/dev/null || true)"; \
    GH_TOKEN="${SECRET:-$GH_TOKEN}" python scripts/model_bundle.py fetch

# Hazır eğitilmiş örnek veri setleri (Datasets sayfası boş gelmesin). Depo bir volume olduğu için imajda ayrı bir
# klasöre açılır; uygulama ilk açılışta, depo boşsa buradan kopyalar (bkz. cuvio/datasets/seed.py).
COPY dataset_seed.json dataset_seed.json
RUN --mount=type=secret,id=gh_token,required=false \
    SECRET="$(cat /run/secrets/gh_token 2>/dev/null || true)"; \
    GH_TOKEN="${SECRET:-$GH_TOKEN}" python scripts/model_bundle.py --lock dataset_seed.json fetch
ENV CUVIO_DATASETS_SEED=/app/seed/data/datasets

COPY cuvio cuvio
COPY schemas schemas

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=90s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health').status==200 else 1)"
# Tek işçi: eğitim işleri ve aktif veri seti süreç belleğinde tutulur
CMD ["uvicorn", "cuvio.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
