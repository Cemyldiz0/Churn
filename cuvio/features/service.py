"""
FeatureService – temiz parquet'ten özellikli parquet'e; builder durumunu kaydeder.

CLI:  python -m cuvio.features --processed data/processed/v2
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from ..core.config import Paths, Settings
from ..core.helpers import JsonIO
from ..core.schema import DatasetSchema
from ..data.service import DataService
from .builder import FeatureBuilder


class FeatureService:
    FEATURES_FILE = "features.parquet"
    BUILDER_FILE = "feature_builder_state.json"
    SUMMARY_FILE = "feature_summary.json"

    def __init__(self, paths: Paths | None = None, settings: Settings | None = None) -> None:
        self.paths = (paths or Paths()).ensure()
        self.settings = settings or Settings()
        self.builder: FeatureBuilder | None = None

    def run(self, processed_dir: Path | str) -> dict:
        processed_dir = Path(processed_dir)
        schema = DatasetSchema.from_json(processed_dir / DataService.SCHEMA_FILE)
        df = pd.read_parquet(processed_dir / DataService.CLEAN_FILE)
        self.builder = FeatureBuilder(schema)
        feats = self.builder.fit_transform(df)
        feats.to_parquet(processed_dir / self.FEATURES_FILE, index=False)
        self.builder.save(processed_dir / self.BUILDER_FILE)

        y = feats[schema.target]
        new = self.builder.produced()
        signal = {c: float(feats[c].astype(float).corr(y)) for c in new if pd.api.types.is_numeric_dtype(feats[c])}
        summary = {"rows": int(len(feats)), "columns": int(feats.shape[1]), "produced": new,
                   "skipped": self.builder.skipped(),
                   "experiments": {e: len(self.builder.feature_columns(feats, e)) for e in FeatureBuilder.EXPERIMENTS},
                   "categorical": self.builder.categorical_columns(feats),
                   "action_columns": self.builder.action_columns(),
                   "signal_corr": dict(sorted(signal.items(), key=lambda kv: kv[1]))}
        JsonIO.write(summary, processed_dir / self.SUMMARY_FILE)
        return summary

    @classmethod
    def load_state(cls, processed_dir: Path | str) -> "FeatureService":
        obj = cls()
        obj.builder = FeatureBuilder.load(Path(processed_dir) / cls.BUILDER_FILE)
        return obj

    def build_new(self, df_clean: pd.DataFrame) -> pd.DataFrame:
        if self.builder is None:
            raise RuntimeError("önce run() veya load_state()")
        return self.builder.transform(df_clean)


def main(argv: list[str] | None = None) -> None:
    import argparse
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Cuvio özellik servisi")
    ap.add_argument("--processed", required=True, help="DataService çıktısı klasörü")
    a = ap.parse_args(argv)
    s = FeatureService().run(a.processed)
    print(f"[features] {s['rows']} satır × {s['columns']} kolon · üretilen: {len(s['produced'])}")
    print("  üretilen:", ", ".join(s["produced"]))
    if s["skipped"]:
        print("  atlanan (eksik rol):", s["skipped"])
    print("  deney setleri:", s["experiments"])
    print("  sinyal (corr ile hedef):", {k: round(v, 3) for k, v in list(s["signal_corr"].items())[:5]})


if __name__ == "__main__":
    main()
