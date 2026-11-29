from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from ...core.helpers import TableIO
from ...schemas.api import PredictRequest, WhatIfRequest
from ..services import ScoringService
from ..state import AppState
from .deps import read_upload, scoring, state

router = APIRouter(tags=["predict"])


@router.post("/predict")
def predict(req: PredictRequest, svc: ScoringService = Depends(scoring)):
    try:
        return svc.predict_one(req.customer, req.model)
    except KeyError as e:
        raise HTTPException(404, str(e))


@router.post("/whatif")
def whatif(req: WhatIfRequest, svc: ScoringService = Depends(scoring)):
    return svc.whatif(req.customer, req.overrides, req.model)


@router.post("/predict/batch")
async def predict_batch(file: UploadFile = File(...), model: str | None = Query(None), svc: ScoringService = Depends(scoring)):
    data = await read_upload(file, svc.s.settings.max_upload_mb)
    try:
        df = TableIO.read_bytes(data, file.filename or "upload.csv")
    except Exception as e:
        raise HTTPException(400, f"dosya okunamadı: {e}")
    try:
        return svc.batch(df, model)
    except Exception as e:
        raise HTTPException(422, f"skorlama hatası: {e}")


@router.get("/jobs")
def jobs(s: AppState = Depends(state)):
    return s.jobs.list()


@router.get("/jobs/{job_id}/download")
def download(job_id: str, s: AppState = Depends(state)):
    try:
        return FileResponse(s.jobs.path(job_id), filename=f"cuvio_scored_{job_id}.csv", media_type="text/csv")
    except FileNotFoundError:
        raise HTTPException(404, "job bulunamadı")
