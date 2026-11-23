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

    def save(self, scored: pd.DataFrame, meta: dict) -> str:
        job_id = uuid.uuid4().hex[:10]
        scored.to_csv(self.dir / f"{job_id}.csv", index=False)
        JsonIO.write({"job_id": job_id, **meta}, self.dir / f"{job_id}.json")
        return job_id

    def path(self, job_id: str) -> Path:
        p = self.dir / f"{job_id}.csv"
        if not p.exists():
            raise FileNotFoundError(job_id)
        return p

    def list(self) -> list[dict]:
        return sorted((json.loads(p.read_text(encoding="utf-8")) for p in self.dir.glob("*.json")),
                      key=lambda m: m.get("created_at", ""), reverse=True)
