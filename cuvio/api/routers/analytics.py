from fastapi import APIRouter, Depends, HTTPException

from ...schemas.api import ThresholdOptRequest
from ..services import AnalyticsService
from ..state import AppState
from .deps import analytics, state

router = APIRouter(tags=["analytics"])


@router.get("/dashboard/summary")
def dashboard(model: str | None = None, a: AnalyticsService = Depends(analytics)):
    return a.dashboard(model)


@router.get("/segments")
def segments(model: str | None = None, a: AnalyticsService = Depends(analytics)):
    return a.segments(model)


@router.get("/retention/strategies")
def retention(model: str | None = None, a: AnalyticsService = Depends(analytics)):
    return a.retention(model)


@router.get("/explain/global")
def explain_global(model: str | None = None, s: AppState = Depends(state)):
    key = s.resolve_model(model)
    if key not in s.explain:
        raise HTTPException(404, f"explain_{key}.json yok; önce python -m cuvio.explain")
    return s.explain[key]


@router.get("/backtest")
def backtest(model: str | None = None, a: AnalyticsService = Depends(analytics)):
    return a.backtest(model)


@router.get("/population")
def population(s: AppState = Depends(state)):
    return s.population_info()


@router.delete("/population")
def reset_population(s: AppState = Depends(state)):
    """Drop the uploaded list: action pages go back to the customers of the training table who did not churn."""
    s.clear_population()
    return s.population_info()


@router.get("/metrics")
def metrics(s: AppState = Depends(state)):
    return s.metrics


@router.get("/models")
def models(a: AnalyticsService = Depends(analytics)):
    return a.models()


@router.post("/optimize/threshold")
def optimize(req: ThresholdOptRequest, a: AnalyticsService = Depends(analytics)):
    return a.optimize_threshold(req.fp_cost, req.fn_cost, req.model)
