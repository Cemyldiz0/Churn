from fastapi import APIRouter, Depends, HTTPException

from ...schemas.api import InsightRequest
from ..services import InsightService
from .deps import insights

router = APIRouter(tags=["insights"])


@router.post("/insights")
def generate(req: InsightRequest, svc: InsightService = Depends(insights)):
    try:
        return svc.generate(req.scope, req.payload, req.model, req.language)
    except ValueError as e:
        raise HTTPException(400, str(e))
