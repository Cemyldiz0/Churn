"""BatchJobStore – toplu skorlama çıktılarının diskte saklanması ve geri verilmesi."""
from __future__ import annotations

import json
import uuid
from pathlib import Path

import pandas as pd

from ..core.helpers import JsonIO


class BatchJobStore:
    def __init__(self, directory: Path) -> None:
        self.dir = directory
        self.dir.mkdir(parents=True, exist_ok=True)

    def save(self, scored: pd.DataFrame, meta: dict, features: pd.DataFrame | None = None) -> str:
        job_id = uuid.uuid4().hex[:10]
        scored.to_csv(self.dir / f"{job_id}.csv", index=False)
        if features is not None:        # model-ready rows: customer lookup and group advice work on these
            features.to_parquet(self.dir / f"{job_id}.features.parquet", index=False)
        JsonIO.write({"job_id": job_id, **meta}, self.dir / f"{job_id}.json")
        return job_id

    def path(self, job_id: str) -> Path:
        p = self.dir / f"{job_id}.csv"
        if not p.exists():
            raise FileNotFoundError(job_id)
        return p

    def features(self, job_id: str) -> pd.DataFrame:
        p = self.dir / f"{job_id}.features.parquet"
        if not p.exists():
            raise FileNotFoundError(job_id)
        return pd.read_parquet(p)

    def meta(self, job_id: str) -> dict:
        p = self.dir / f"{job_id}.json"
        if not p.exists():
            raise FileNotFoundError(job_id)
        return json.loads(p.read_text(encoding="utf-8"))

    def delete(self, job_id: str) -> None:
        for suffix in (".csv", ".json", ".features.parquet"):
            (self.dir / f"{job_id}{suffix}").unlink(missing_ok=True)

    def list(self) -> list[dict]:
        return sorted((json.loads(p.read_text(encoding="utf-8")) for p in self.dir.glob("*.json")),
                      key=lambda m: m.get("created_at", ""), reverse=True)
