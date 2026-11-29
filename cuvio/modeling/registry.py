"""
ModelRegistry – eğitilmiş paketlerin (bundle) diskteki kaydı.

Bir bundle: sklearn Pipeline (ön işleme + model) + özellik listesi + meta.
Klasör: artifacts/models/<dataset>/<key>.joblib ve metrics.json
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import joblib

from ..core.constants import Files
from ..core.helpers import JsonIO


@dataclass
class ModelBundle:
    key: str                      # production | behavioral | ...
    label: str
    experiment: str
    algorithm: str
    pipeline: object
    features: list[str]
    categorical: list[str]
    dataset: str
    trained_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    test_metrics: dict = field(default_factory=dict)

    def predict_proba(self, X):
        return self.pipeline.predict_proba(X[self.features])[:, 1]

    @property
    def preprocessor(self):
        return self.pipeline.named_steps["prep"]

    @property
    def model(self):
        return self.pipeline.named_steps["model"]


class ModelRegistry:
    def __init__(self, root: Path | str, dataset: str) -> None:
        self.dir = Path(root) / dataset
        self.dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def at(cls, directory: Path | str) -> "ModelRegistry":
        """Klasörü doğrudan ver (data/datasets/<id>/models gibi)."""
        d = Path(directory)
        return cls(d.parent, d.name)

    def save(self, bundle: ModelBundle) -> Path:
        path = self.dir / f"{bundle.key}.joblib"
        joblib.dump(bundle, path, compress=3)
        return path

    def load(self, key: str) -> ModelBundle:
        path = self.dir / f"{key}.joblib"
        if not path.exists():
            raise FileNotFoundError(f"model yok: {path}")
        return joblib.load(path)

    RESERVED = {Path(Files.CLUSTERER).stem}          # aynı klasördeki model olmayan joblib'ler

    def keys(self) -> list[str]:
        return sorted(p.stem for p in self.dir.glob("*.joblib") if p.stem not in self.RESERVED)

    def write_metrics(self, metrics: dict) -> Path:
        return JsonIO.write(metrics, self.dir / Files.METRICS)

    def read_metrics(self) -> dict:
        return JsonIO.read(self.dir / Files.METRICS)

    def path(self, name: str) -> Path:
        return self.dir / name
