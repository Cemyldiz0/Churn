"""
SegmentationService – K-Means (üretim) + yöntem karşılaştırması; profiller ve kalite metrikleri.
Çıktı: artifacts/models/<ds>/segments.joblib (clusterer) ve segments.json

CLI:  python -m cuvio.segmentation --processed data/processed/v2 [--k 4]
"""
from __future__ import annotations

import sys
from pathlib import Path

import joblib
import pandas as pd

from ..core.config import Paths, Settings
from ..core.helpers import JsonIO
from ..core.schema import DatasetSchema, Roles
from ..data.service import DataService
from ..features.service import FeatureService
from ..modeling.registry import ModelRegistry
from .clusterer import Clusterer


class SegmentationService:
    CLUSTERER_FILE = "segments.joblib"
    JSON_FILE = "segments.json"

    def __init__(self, paths: Paths | None = None, settings: Settings | None = None) -> None:
        self.paths = (paths or Paths()).ensure()
        self.settings = settings or Settings()

    def run(self, processed_dir: Path | str, k: int = 4, log=print, models_dir: Path | str | None = None) -> dict:
        processed_dir = Path(processed_dir)
        schema = DatasetSchema.from_json(processed_dir / DataService.SCHEMA_FILE)
        df = pd.read_parquet(processed_dir / FeatureService.FEATURES_FILE)
        registry = ModelRegistry.at(models_dir) if models_dir else ModelRegistry(self.paths.models, schema.name)

        cl = Clusterer(schema, self.settings.random_state)
        cols = cl.select_columns(df)
        log(f"[segments] kümeleme kolonları: {cols}")
        comparison = cl.compare(df, k)
        for r in comparison:
            log(f"  {r.method:7s} n={r.n_clusters} silhouette={r.silhouette and round(r.silhouette, 3)} "
                f"davies_bouldin={r.davies_bouldin and round(r.davies_bouldin, 3)} noise={r.noise_share:.1%} {r.params}")
        prod = cl.fit_kmeans(df, k)
        names = cl.label_names(prod.labels)
        joblib.dump(cl, registry.path(self.CLUSTERER_FILE), compress=3)

        payload = {"dataset": schema.name, "method": "kmeans", "k": k, "columns": cols,
                   "quality": {r.method: {"n_clusters": r.n_clusters, "silhouette": r.silhouette, "davies_bouldin": r.davies_bouldin,
                                          "noise_share": r.noise_share, "params": r.params} for r in comparison},
                   "clusters": self._profile(df.assign(cluster=names.to_numpy()), "cluster", schema, cols),
                   "value_segments": (self._profile(df, schema.col(Roles.SEGMENT), schema, cols) if schema.col(Roles.SEGMENT) in df else [])}
        JsonIO.write(payload, registry.path(self.JSON_FILE))
        log(f"  [save] {registry.path(self.JSON_FILE)}")
        return payload

    def _profile(self, df: pd.DataFrame, by: str, schema: DatasetSchema, cols: list[str]) -> list[dict]:
        extra = [c for c in [schema.col(Roles.CLV_SCORE), schema.col(Roles.AGE)] if c and c in df and c not in cols]
        g = df.groupby(by, observed=True)
        out = g.agg(customers=(schema.target, "size"), churn_rate=(schema.target, "mean"),
                    **{f"avg_{c}": (c, "mean") for c in cols + extra}).reset_index().rename(columns={by: "segment"})
        return out.round(4).to_dict(orient="records")


def main(argv: list[str] | None = None) -> None:
    import argparse
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Cuvio segmentasyon servisi")
    ap.add_argument("--processed", required=True)
    ap.add_argument("--k", type=int, default=4)
    a = ap.parse_args(argv)
    SegmentationService().run(a.processed, a.k)


if __name__ == "__main__":
    main()
