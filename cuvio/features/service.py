"""
FeatureService – temiz parquet'ten özellikli parquet'e; builder durumunu kaydeder.

CLI:  python -m cuvio.features --processed data/processed/v2
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from ..core.config import Paths, Settings
from ..core.constants import Experiments, Files
from ..core.helpers import JsonIO
from ..schemas import DatasetSchema
from .builder import FeatureBuilder


class FeatureService:
    def __init__(self, paths: Paths | None = None, settings: Settings | None = None) -> None:
        self.paths = (paths or Paths()).ensure()
        self.settings = settings or Settings.load()
        self.builder: FeatureBuilder | None = None

    def run(self, processed_dir: Path | str) -> dict:
        processed_dir = Path(processed_dir)
        schema = DatasetSchema.from_json(processed_dir / Files.SCHEMA)
        df = pd.read_parquet(processed_dir / Files.CLEAN)
        self.builder = FeatureBuilder(schema, settings=self.settings)
        feats = self.builder.fit_transform(df)
        feats.to_parquet(processed_dir / Files.FEATURES, index=False)
        self.builder.save(processed_dir / Files.BUILDER_STATE)

        y = feats[schema.target]
        new = self.builder.produced()
        signal = {c: float(feats[c].astype(float).corr(y)) for c in new if pd.api.types.is_numeric_dtype(feats[c])}
        summary = {"rows": int(len(feats)), "columns": int(feats.shape[1]), "produced": new,
                   "skipped": self.builder.skipped(),
                   "experiments": {e: len(self.builder.feature_columns(feats, e)) for e in Experiments.ALL},
                   "categorical": self.builder.categorical_columns(feats),
                   "action_columns": self.builder.action_columns(),
                   "signal_corr": dict(sorted(signal.items(), key=lambda kv: kv[1]))}
        JsonIO.write(summary, processed_dir / Files.FEATURE_SUMMARY)
        self._write_dictionary(schema, summary, processed_dir / Files.FEATURE_DICTIONARY)
        return summary

    def _write_dictionary(self, schema: DatasetSchema, summary: dict, path: Path) -> None:
        """Okunur özellik sözlüğü (Markdown): türev özellikler, deney setleri ve aksiyon kolonları."""
        lines = [f"# Özellik Sözlüğü – {schema.name}", "",
                 "Otomatik üretildi: `python -m cuvio.features`. Kaynak: `cuvio/features/groups/` içindeki FeatureSpec tanımları.", "",
                 "## Türev özellikler", "", "| Grup | Özellik | Tür | Gereken kavramlar | Açıklama | Bu veri setinde |", "|---|---|---|---|---|---|"]
        for r in self.builder.dictionary():
            lines.append(f"| {r['group']} | `{r['feature']}` | {r['kind']} | {', '.join(r['requires']) or '–'} | {r['description']} | "
                         f"{'üretildi' if r['produced'] else 'atlandı (kavram yok)'} |")
        lines += ["", "## Deney setleri (özellik sayısı)", ""] + [f"- `{e}`: {n}" for e, n in summary["experiments"].items()]
        lines += ["", "## Modele girmeyen aksiyon / raporlama kolonları", "", ", ".join(f"`{c}`" for c in summary["action_columns"]) or "yok",
                  "", "## Türetilmiş sayılan ham kolonlar (yalnızca `with_derived` setinde)", "",
                  ", ".join(f"`{c}`" for c in schema.derived_columns) or "yok", ""]
        path.write_text("\n".join(lines), encoding="utf-8")

    @classmethod
    def load_state(cls, processed_dir: Path | str, settings: Settings | None = None) -> "FeatureService":
        obj = cls(settings=settings)
        obj.builder = FeatureBuilder.load(Path(processed_dir) / Files.BUILDER_STATE, settings=settings)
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
