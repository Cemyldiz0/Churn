from fastapi import APIRouter, Depends

from ..state import AppState
from .deps import state

router = APIRouter(prefix="/schema", tags=["schema"])


@router.get("/input")
def input_schema(s: AppState = Depends(state)):
    """Tekil tahmin formu bu listeden üretilir (jenerik form)."""
    return {"dataset": s.schema.name, "target": s.schema.target, "fields": s.input_spec()}


@router.get("/dataset")
def dataset_schema(s: AppState = Depends(state)):
    return {"schema": s.schema.to_dict(), "clean_report": s.data.cleaner.report.to_dict(),
            "features": {"produced": s.features.builder.produced(), "skipped": s.features.builder.skipped()}}
