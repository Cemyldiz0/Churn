"""
PopulationStore – the "current customers" list that the action pages (Overview, Segments, Retention plan) work on.

The training table is history: it contains customers who already left. Action pages must only show customers who can
still be contacted. Two sources:
  default   -> rows of the training table that did not churn, scored out-of-fold (see AppState.oof_scores)
  uploaded  -> the latest file scored on "Score a list" with use_as_current=True; stored here as a feature frame
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd

from ..core.helpers import JsonIO


class PopulationStore:
    ID = "_cuvio_id"                 # display identifier of each row (id column of the upload, or its row number)
    FRAME, META = "features.parquet", "meta.json"

    def __init__(self, directory: Path) -> None:
        self.dir = directory

    def save(self, features: pd.DataFrame, ids: list[str], meta: dict) -> dict:
        self.dir.mkdir(parents=True, exist_ok=True)
        features.reset_index(drop=True).assign(**{self.ID: ids}).to_parquet(self.dir / self.FRAME, index=False)
        JsonIO.write(meta, self.dir / self.META)
        return meta

    def load(self) -> tuple[pd.DataFrame, dict] | None:
        frame, meta = self.dir / self.FRAME, self.dir / self.META
        if not (frame.exists() and meta.exists()):
            return None
        return pd.read_parquet(frame), JsonIO.read(meta)

    def clear(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)
