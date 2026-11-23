"""Bağımlılıklar: istekten uygulama durumuna ve servislere erişim."""
from __future__ import annotations

from fastapi import HTTPException, Request

from ..services import AnalyticsService, InsightService, ScoringService
from ..state import AppState


def state(request: Request) -> AppState:
    st = getattr(request.app.state, "cuvio", None)
    if st is None:
        raise HTTPException(503, "Aktif veri seti yok: Datasets sayfasından bir veri seti yükleyip eğitin ve etkinleştirin.")
    return st

def scoring(request: Request) -> ScoringService:
    return ScoringService(state(request))

def analytics(request: Request) -> AnalyticsService:
    return AnalyticsService(state(request))

def insights(request: Request) -> InsightService:
    st = state(request)
    return InsightService(st, AnalyticsService(st))
