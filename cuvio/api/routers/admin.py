from fastapi import APIRouter, Depends, HTTPException

from ...schemas.api import SettingsIn
from ..services import AnalyticsService
from ..state import AppState
from .deps import analytics, state

router = APIRouter(prefix="/settings", tags=["admin"])


@router.get("")
def get_settings(a: AnalyticsService = Depends(analytics)):
    return a.settings_view()


@router.put("")
def put_settings(body: SettingsIn, s: AppState = Depends(state), a: AnalyticsService = Depends(analytics)):
    if body.active_model and body.active_model not in s.models:
        raise HTTPException(404, f"model yok: {body.active_model}")
    s.store.update(**body.model_dump())
    return a.settings_view()
