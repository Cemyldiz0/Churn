"""Bağımlılıklar: istekten uygulama durumuna ve servislere erişim."""
from __future__ import annotations

from fastapi import HTTPException, Request, UploadFile

from ..services import AnalyticsService, InsightService, ScoringService
from ..state import AppState


def state(request: Request) -> AppState:
    st = getattr(request.app.state, "cuvio", None)
    if st is None:
        raise HTTPException(503, "Aktif veri seti yok: Datasets sayfasından bir veri seti yükleyip eğitin ve etkinleştirin.")
    return st

async def read_upload(file: UploadFile, max_mb: int) -> bytes:
    """Yüklenen dosyayı okur; boyut sınırını (Settings.max_upload_mb) aşarsa 413 döner."""
    data = await file.read(max_mb * 1024 * 1024 + 1)
    if len(data) > max_mb * 1024 * 1024:
        raise HTTPException(413, f"dosya çok büyük: sınır {max_mb} MB")
    return data


def scoring(request: Request) -> ScoringService:
    return ScoringService(state(request))

def analytics(request: Request) -> AnalyticsService:
    return AnalyticsService(state(request))

def insights(request: Request) -> InsightService:
    st = state(request)
    return InsightService(st, AnalyticsService(st))
