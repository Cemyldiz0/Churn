"""
Cuvio API uygulaması.
    uvicorn cuvio.api.app:app --reload --port 8000
Ortam: CUVIO_DATASET, CUVIO_PROCESSED, CUVIO_DATASETS, CUVIO_RULES, CUVIO_RUNTIME, CUVIO_CORS, ANTHROPIC_API_KEY
"""
from __future__ import annotations

from contextlib import asynccontextmanager

import math

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from .. import __version__
from ..datasets import DatasetPipeline, DatasetStore
from .config import ApiConfig
from .routers import ALL
from .runtime import load_state


def _finite(o):
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: _finite(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_finite(v) for v in o]
    return o


class SafeJSONResponse(JSONResponse):
    """NaN / sonsuz değerler JSON'da geçersizdir; jenerik veri setlerinde (boş grup, eksik değer) çıkabilir -> null."""
    def render(self, content) -> bytes:
        return super().render(_finite(content))


def create_app(cfg: ApiConfig | None = None) -> FastAPI:
    cfg = cfg or ApiConfig()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.base_cfg = cfg
        app.state.datasets = DatasetStore(cfg.datasets_dir)
        app.state.pipeline = DatasetPipeline(app.state.datasets)
        for d in app.state.datasets.list():          # eğitim işleri bellekte çalışır: yarım kalanı işaretle ki yeniden başlatılabilsin
            if d["status"] == "training":
                app.state.datasets.update(d["id"], status="failed", error="Sunucu yeniden başlatıldığı için eğitim yarıda kaldı; yeniden eğitin.")
        load_state(app)
        yield

    app = FastAPI(title="Cuvio API", version=__version__, lifespan=lifespan, default_response_class=SafeJSONResponse,
                  description="Customer churn prediction & behavioural insight API (dataset-generic, manifest-driven)")
    app.add_middleware(CORSMiddleware, allow_origins=list(cfg.cors_origins), allow_methods=["*"], allow_headers=["*"])
    for r in ALL:
        app.include_router(r, prefix="/api")
    return app


app = create_app()
