"""
DataService – veri servisinin dış yüzü. Yükle → şema (JSON + otomatik) →
temizle → profilleme → kaydet. Diğer servisler sadece bu sınıfı çağırır.

CLI:  python -m cuvio.data --input data/raw/Data_2025.xlsx --target churn --schema schemas/data_2025.json
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from ..core.config import Paths, Settings
from ..core.helpers import JsonIO
from ..core.schema import DatasetSchema
from .cleaner import DataCleaner
from .loader import DataLoader
from .profiler import DataProfiler, ProfileResult


class DataService:
    CLEAN_FILE = "clean.parquet"
    CLEANER_FILE = "cleaner_state.json"
    SCHEMA_FILE = "schema_resolved.json"
    PROFILE_FILE = "profile.json"
    PROFILE_MD = "eda_report.md"

    def __init__(self, paths: Paths | None = None, settings: Settings | None = None) -> None:
        self.paths = (paths or Paths()).ensure()
        self.settings = settings or Settings()
        self.schema: DatasetSchema | None = None
        self.cleaner: DataCleaner | None = None
        self.profile: ProfileResult | None = None

    # ── şema çözümleme ─────────────────────────────────────────────────────
    def resolve_schema(self, df: pd.DataFrame, target: str, schema_path: Path | str | None = None,
                       name: str = "dataset") -> DatasetSchema:
        overrides = DatasetSchema.from_json(schema_path) if schema_path else None
        if overrides and not overrides.auto_detect:
            self.schema = overrides
        else:
            self.schema = DatasetSchema.infer(df, target=target, name=(overrides.name if overrides else name),
                                              categorical_max_unique=self.settings.categorical_max_unique, overrides=overrides)
        return self.schema

    # ── uçtan uca ──────────────────────────────────────────────────────────
    def run(self, input_path: Path | str, target: str, schema_path: Path | str | None = None,
            out_dir: Path | str | None = None, profile: bool = True) -> dict:
        out_dir = Path(out_dir) if out_dir else self.paths.data_processed
        df = DataLoader().load(input_path)
        schema = self.resolve_schema(df, target, schema_path, name=Path(input_path).stem)
        self.cleaner = DataCleaner(schema, self.settings)
        clean = self.cleaner.fit_transform(df)

        out_dir.mkdir(parents=True, exist_ok=True)
        clean.to_parquet(out_dir / self.CLEAN_FILE, index=False)
        self.cleaner.save(out_dir / self.CLEANER_FILE)
        schema.to_json(out_dir / self.SCHEMA_FILE)

        result = {"rows": int(len(clean)), "columns": int(clean.shape[1]), "schema": schema.summary(),
                  "report": self.cleaner.report.to_dict(), "out_dir": str(out_dir)}
        if profile:
            from .visualizer import DataVisualizer
            self.profile = DataProfiler(schema, self.settings).run(clean)
            JsonIO.write({"overview": self.profile.overview,
                          "feature_tests": self.profile.feature_tests.to_dict(orient="records"),
                          "multicollinearity": self.profile.multicollinearity}, out_dir / self.PROFILE_FILE)
            DataProfiler(schema, self.settings).to_markdown(self.profile, out_dir / self.PROFILE_MD)
            figs = DataVisualizer(schema, self.paths.figures / schema.name).run(clean, self.profile)
            result["strong_features"] = self.profile.strong_features()
            result["overview"] = self.profile.overview
            result["figures"] = [str(f) for f in figs]
        return result

    # ── servis tarafı: kaydedilmiş durumu yükle, yeni veriyi aynı yoldan geçir ─
    @classmethod
    def load_state(cls, processed_dir: Path | str, settings: Settings | None = None) -> "DataService":
        obj = cls(settings=settings)
        processed_dir = Path(processed_dir)
        obj.cleaner = DataCleaner.load(processed_dir / cls.CLEANER_FILE, settings)
        obj.schema = obj.cleaner.schema
        return obj

    def clean_new(self, df: pd.DataFrame) -> pd.DataFrame:
        if self.cleaner is None:
            raise RuntimeError("önce run() veya load_state()")
        return self.cleaner.transform(df)


def main(argv: list[str] | None = None) -> None:
    import argparse
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Cuvio veri servisi")
    ap.add_argument("--input", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--schema", default=None, help="schemas/<ad>.json (isteğe bağlı)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--no-profile", action="store_true")
    a = ap.parse_args(argv)
    res = DataService().run(a.input, a.target, a.schema, a.out, profile=not a.no_profile)
    print(res["schema"])
    rep = res["report"]
    print(f"\n[clean] {rep['rows_in']} -> {res['rows']} satır, {res['columns']} kolon")
    for c, why in rep["dropped_columns"].items():
        print(f"  - atıldı: {c}  ({why})")
    for c, lv in rep["ordinal_maps"].items():
        print(f"  - ordinal: {c} ({len(lv)} seviye)")
    for w in rep["warnings"]:
        print(f"  ! {w}")
    if "strong_features" in res:
        print(f"\n[profile] etki ≥ 0.1: {res['strong_features']}")
    print(f"[out] {res['out_dir']}")


if __name__ == "__main__":
    main()
