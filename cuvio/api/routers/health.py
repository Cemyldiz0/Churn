from fastapi import APIRouter, Request

from ..state import AppState

router = APIRouter(tags=["health"])


@router.get("/health")
def health(request: Request):
    s: AppState | None = getattr(request.app.state, "cuvio", None)
    if s is None:        # henüz hiçbir veri seti eğitilmemiş: API ayakta, analitik uçlar 503 döner
        return {"status": "ok", "dataset": None, "dataset_id": None, "models": [], "active_model": None,
                "llm": None, "llm_available": False, "modules": {}, "segment_tiers": {}, "risk_bands": None, "population": None, "load_error": getattr(request.app.state, "load_error", None)}
    return {"status": "ok", "dataset": s.schema.name, "dataset_id": s.dataset_id, "models": list(s.models),
            "active_model": s.store.active_model, "llm": s.insights.status(), "llm_available": s.insights.available,
            "modules": s.modules(), "segment_tiers": s.segment_tiers,
            "risk_bands": {"high": s.bander.high, "medium": s.bander.medium}, "population": s.population_info()}
