"""
DataService – veri servisinin dış yüzü. Yükle → şema → temizle → profilleme → kaydet.

Şema iki yoldan gelir:
  --schema schemas/<ad>.json   : elle yazılmış şema (gömülü Data_2025 veri seti böyle üretilir)
  (verilmezse)                 : NLP katmanı kolonları analiz eder, taslak manifest şemaya çevrilir (LLM'siz)

CLI:  python -m cuvio.data --input data/raw/Data_2025.xlsx --target churn --schema schemas/data_2025.json
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from ..core.config import Paths, Settings
from ..core.constants import Files
from ..core.helpers import JsonIO, TableIO
from ..schemas import DatasetSchema
from .cleaner import DataCleaner
from .profiler import DataProfiler, ProfileResult


class DataService:
    DEFAULT_OUT = "v2"               # data/processed/<ad>: gömülü veri setinin işlenmiş hali

    def __init__(self, paths: Paths | None = None, settings: Settings | None = None) -> None:
        self.paths = (paths or Paths()).ensure()
        self.settings = settings or Settings.load()
        self.schema: DatasetSchema | None = None
        self.cleaner: DataCleaner | None = None
        self.profile: ProfileResult | None = None

    # ── şema çözümleme ─────────────────────────────────────────────────────
    def resolve_schema(self, df: pd.DataFrame, target: str, schema_path: Path | str | None = None,
                       name: str = "dataset") -> DatasetSchema:
        if schema_path:
            self.schema = DatasetSchema.from_json(schema_path)
        else:
            from ..nlp import ColumnAnalyzer             # ağır bağımlılık (embedding modeli): yalnızca gerekince
            manifest, _ = ColumnAnalyzer(settings=self.settings).analyze(df, name, target=target, use_llm=False)
            self.schema = manifest.approve().to_schema()
        return self.schema

    # ── uçtan uca ──────────────────────────────────────────────────────────
    def run(self, input_path: Path | str, target: str, schema_path: Path | str | None = None,
            out_dir: Path | str | None = None, profile: bool = True) -> dict:
        out_dir = Path(out_dir) if out_dir else self.paths.data_processed / self.DEFAULT_OUT
        df = TableIO.read(input_path)
        if df.empty:
            raise ValueError("boş tablo")
        schema = self.resolve_schema(df, target, schema_path, name=Path(input_path).stem)
        self.cleaner = DataCleaner(schema, self.settings)
        clean = self.cleaner.fit_transform(df)

        out_dir.mkdir(parents=True, exist_ok=True)
        clean.to_parquet(out_dir / Files.CLEAN, index=False)
        self.cleaner.save(out_dir / Files.CLEANER_STATE)
        schema.to_json(out_dir / Files.SCHEMA)

        result = {"rows": int(len(clean)), "columns": int(clean.shape[1]), "schema": schema.summary(),
                  "report": self.cleaner.report.to_dict(), "out_dir": str(out_dir)}
        if profile:
            from .visualizer import DataVisualizer
            profiler = DataProfiler(schema, self.settings)
            self.profile = profiler.run(clean)
            JsonIO.write(self.profile.to_dict(), out_dir / Files.PROFILE)
            profiler.to_markdown(self.profile, out_dir / Files.EDA_REPORT)
            figs = DataVisualizer(schema, self.paths.figures / schema.name).run(clean, self.profile)
            result["strong_features"] = self.profile.strong_features()
            result["overview"] = self.profile.overview
            result["figures"] = [str(f) for f in figs]
        return result

    # ── servis tarafı: kaydedilmiş durumu yükle, yeni veriyi aynı yoldan geçir ─
    @classmethod
    def load_state(cls, processed_dir: Path | str, settings: Settings | None = None) -> "DataService":
        obj = cls(settings=settings)
        obj.cleaner = DataCleaner.load(Path(processed_dir) / Files.CLEANER_STATE, settings)
        obj.schema = obj.cleaner.schema
        return obj


def main(argv: list[str] | None = None) -> None:
    import argparse
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Cuvio veri servisi")
    ap.add_argument("--input", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--schema", default=None, help="schemas/<ad>.json (verilmezse kolonlar NLP ile analiz edilir)")
    ap.add_argument("--out", default=None, help=f"çıktı klasörü (varsayılan: data/processed/{DataService.DEFAULT_OUT})")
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
