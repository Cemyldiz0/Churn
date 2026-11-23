"""ApiConfig – ortam değişkenlerinden okunan servis ayarları."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from ..core.config import Paths


@dataclass(frozen=True)
class ApiConfig:
    paths: Paths = field(default_factory=Paths)
    dataset: str = os.getenv("CUVIO_DATASET", "data_2025")
    processed_dir: Path = Path(os.getenv("CUVIO_PROCESSED", "data/processed/v2"))
    rules_path: Path | None = Path(os.environ["CUVIO_RULES"]) if os.getenv("CUVIO_RULES") else None
    runtime_dir: Path = Path(os.getenv("CUVIO_RUNTIME", "artifacts/runtime"))
    datasets_dir: Path = Path(os.getenv("CUVIO_DATASETS", "data/datasets"))     # yüklenen veri setleri (registry.db + <id>/)
    models_dir: Path | None = None            # verilirse modeller buradan okunur (yüklenen veri setleri için)
    dataset_id: str | None = None             # aktif yüklenmiş veri seti; None = gömülü (legacy) veri seti
    cors_origins: tuple[str, ...] = tuple(os.getenv("CUVIO_CORS", "http://localhost:5173,http://127.0.0.1:5173").split(","))

    @property
    def settings_file(self) -> Path: return self.runtime_dir / "settings.json"
    @property
    def jobs_dir(self) -> Path: return self.runtime_dir / "jobs"
