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
async def predict_batch(file: UploadFile = File(...), model: str | None = Query(None),
                        use_as_current: bool = Query(False, description="make this list the current customers shown on Overview, Segments and Retention plan"),
                        svc: ScoringService = Depends(scoring)):
    data = await read_upload(file, svc.s.settings.max_upload_mb)
    try:
        df = TableIO.read_bytes(data, file.filename or "upload.csv")
    except Exception as e:
        raise HTTPException(400, f"Could not read the file: {e}")
    try:
        return svc.batch(df, model, file.filename, use_as_current)
    except Exception as e:
        raise HTTPException(422, f"Could not score this file. It must have the same columns as the active dataset. Detail: {e}")


@router.get("/customers/{customer_id}")
def customer(customer_id: str, model: str | None = Query(None), job_id: str | None = Query(None), svc: ScoringService = Depends(scoring)):
    """Find a customer by id (scored list, current list, then training data): form values + score + reasons."""
    try:
        return svc.customer(customer_id, model, job_id)
    except KeyError as e:
        raise HTTPException(404, str(e.args[0]))


@router.get("/jobs")
def jobs(s: AppState = Depends(state)):
    return s.jobs.list()


@router.get("/jobs/{job_id}")
def job(job_id: str, svc: ScoringService = Depends(scoring)):
    try:
        return svc.job(job_id)
    except FileNotFoundError:
        raise HTTPException(404, "Scored list not found.")


@router.put("/jobs/{job_id}/current")
def show_everywhere(job_id: str, on: bool = Query(True), s: AppState = Depends(state)):
    """Switch Overview, Segments and Retention plan to this scored list (on) or back to the default list (off)."""
    from ..population import PopulationStore
    if on:
        try:
            f, m = s.jobs.features(job_id), s.jobs.meta(job_id)
        except FileNotFoundError:
            raise HTTPException(404, "Scored list not found; upload the file again.")
        s.set_population(f.drop(columns=[PopulationStore.ID]), f[PopulationStore.ID].astype(str).tolist(),
                         {"filename": m.get("filename"), "created_at": m.get("created_at"), "job_id": job_id})
    elif s.population_info().get("job_id") == job_id:
        s.clear_population()
    return {"is_current": on, "population": s.population_info()}


@router.delete("/jobs/{job_id}")
def discard(job_id: str, s: AppState = Depends(state)):
    """Remove a scored list from the server. If Overview was showing it, Overview goes back to the default list."""
    s.jobs.delete(job_id)
    if s.population_info().get("job_id") == job_id:
        s.clear_population()
    return {"deleted": job_id, "population": s.population_info()}


@router.get("/jobs/{job_id}/download")
def download(job_id: str, s: AppState = Depends(state)):
    try:
        return FileResponse(s.jobs.path(job_id), filename=f"cuvio_scored_{job_id}.csv", media_type="text/csv")
    except FileNotFoundError:
        raise HTTPException(404, "Scored list not found.")
