"""
Cuvio API uygulaması.
    uvicorn cuvio.api.app:app --reload --port 8000
Ortam değişkenleri: bkz. cuvio/core/constants.py içindeki Env
"""
from __future__ import annotations

import math
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import __version__
from ..core.constants import DatasetStatus
from ..datasets import DatasetPipeline, DatasetStore
from ..datasets.seed import seed_datasets
from .auth import OPEN_PATHS, Auth
from .config import ApiConfig
from .routers import ALL
from .runtime import Runtime


class SafeJSONResponse(JSONResponse):
    """NaN / sonsuz değerler JSON'da geçersizdir; jenerik veri setlerinde (boş grup, eksik değer) çıkabilir -> null."""
    @classmethod
    def _finite(cls, o):
        if isinstance(o, float):
            return o if math.isfinite(o) else None
        if isinstance(o, dict):
            return {k: cls._finite(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [cls._finite(v) for v in o]
        return o

    def render(self, content) -> bytes:
        return super().render(self._finite(content))


def create_app(cfg: ApiConfig | None = None) -> FastAPI:
    cfg = cfg or ApiConfig()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.base_cfg = cfg
        seed_datasets(cfg.datasets_seed_dir, cfg.datasets_dir)
        app.state.datasets = DatasetStore(cfg.datasets_dir)
        app.state.pipeline = DatasetPipeline(app.state.datasets)
        for d in app.state.datasets.list():          # eğitim işleri bellekte çalışır: yarım kalanı işaretle ki yeniden başlatılabilsin
            if d["status"] == DatasetStatus.TRAINING:
                app.state.datasets.update(d["id"], status=DatasetStatus.FAILED, error="Sunucu yeniden başlatıldığı için eğitim yarıda kaldı; yeniden eğitin.")
        Runtime.load(app)
        yield

    app = FastAPI(title="Cuvio API", version=__version__, lifespan=lifespan, default_response_class=SafeJSONResponse,
                  description="Customer churn prediction & behavioural insight API (dataset-generic, manifest-driven)")
    app.add_middleware(CORSMiddleware, allow_origins=list(cfg.cors_origins), allow_methods=["*"], allow_headers=["*"])
    app.state.auth = Auth(cfg.auth_user, cfg.auth_password)

    @app.middleware("http")
    async def require_session(request, call_next):
        path = request.url.path
        if (path.startswith("/api/") and not path.startswith(OPEN_PATHS) and request.method != "OPTIONS"
                and not app.state.auth.authenticated(request)):
            return JSONResponse({"detail": "Sign in to continue."}, status_code=401)
        return await call_next(request)

    for r in ALL:
        app.include_router(r, prefix="/api")
    # Derlenmiş arayüz varsa (cd frontend && npm run build) aynı porttan sunulur: tek süreç, tek adres.
    ui = cfg.paths.root / "frontend" / "dist"
    if (ui / "index.html").exists():
        app.mount("/", StaticFiles(directory=ui, html=True), name="ui")
    return app


app = create_app()
