"""
ExplainService – kayıtlı bir model için SHAP (global, segment, etkileşim) + LIME üretir,
JSON ve grafik olarak kaydeder.

CLI:  python -m cuvio.explain --processed data/processed/v2 [--key production behavioral]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.model_selection import train_test_split

from ..core.config import Paths, Settings
from ..core.constants import Files
from ..core.helpers import JsonIO
from ..features.builder import FeatureBuilder
from ..features.groups import ValueFeatures
from ..modeling.registry import ModelRegistry
from ..schemas import DatasetSchema
from .interactions import InteractionAnalyzer
from .lime_explainer import LimeExplainer
from .naming import FeatureNamer
from .shap_explainer import ShapExplainer


class ExplainService:
    N_EXPLAIN, N_BACKGROUND, N_PROXY_FIT = 300, 100, 2000

    def __init__(self, paths: Paths | None = None, settings: Settings | None = None) -> None:
        self.paths = (paths or Paths()).ensure()
        self.settings = settings or Settings.load()

    def run(self, processed_dir: Path | str, keys: list[str] | None = None, log=print, models_dir: Path | str | None = None) -> dict:
        processed_dir = Path(processed_dir)
        schema = DatasetSchema.from_json(processed_dir / Files.SCHEMA)
        df = pd.read_parquet(processed_dir / Files.FEATURES)
        builder = FeatureBuilder.load(processed_dir / Files.BUILDER_STATE, settings=self.settings)
        # kırılım boyutları: değer segmenti (veri setinin kendi kolonu ya da tahmini dilim) + türev boyutlar (yaş grubu, müşteri tipi ...)
        seg_cols = list(dict.fromkeys(c for c in [ValueFeatures.segment_column(schema, df), *builder.dimension_columns(df)] if c))
        registry = ModelRegistry.at(models_dir) if models_dir else ModelRegistry(self.paths.models, schema.name)
        df_tr, df_te = train_test_split(df, test_size=self.settings.test_size, stratify=df[schema.target],
                                        random_state=self.settings.random_state)
        out = {}
        for key in (keys or registry.keys()):
            b = registry.load(key)
            log(f"\n== {key}: {b.experiment}/{b.algorithm} ==")
            namer = FeatureNamer(schema, b.categorical)
            X_te = df_te.sample(n=min(self.N_EXPLAIN, len(df_te)), random_state=self.settings.random_state)
            X_bg = df_tr.sample(n=min(self.N_BACKGROUND, len(df_tr)), random_state=self.settings.random_state)

            t0 = time.time()
            shp = ShapExplainer(b, namer, X_bg, self.settings.random_state)
            sv = shp.values(X_te)
            log(f"  shap: {len(X_te)} rows in {time.time()-t0:.0f}s")
            imp = shp.global_importance(sv, X_te)
            log("  top-5: " + ", ".join(f"{d['feature']}({d['mean_abs_shap']:.3f})" for d in imp[:5]))

            segments = {c: shp.segment_importance(sv, df_te.loc[X_te.index, c]) for c in seg_cols}

            X_fit = df_tr.sample(n=min(self.N_PROXY_FIT, len(df_tr)), random_state=self.settings.random_state)
            inter = InteractionAnalyzer(b, namer, self.settings.random_state).top_pairs(X_fit, X_te)
            if inter and "display" in inter[0]:
                log("  interactions: " + "; ".join(d["display"] for d in inter[:3]))
            proba = b.predict_proba(X_te)
            top_idx = X_te.index[proba.argmax()]
            lime = LimeExplainer(b, df_tr, self.settings.random_state).explain(X_te.loc[[top_idx]])

            figs = self._figures(imp, segments, key, b.label, schema)
            payload = {"key": key, "label": b.label, "experiment": b.experiment, "algorithm": b.algorithm,
                       "dataset": schema.name, "n_explained": int(len(X_te)), "base_value": shp.base_value,
                       "global_importance": imp, "segment_importance": segments, "interactions": inter,
                       "lime_example": {"churn_prob": float(proba.max()), "weights": lime},
                       "figures": [str(p) for p in figs]}
            target = registry.path(Files.EXPLAIN.format(key=key))
            JsonIO.write(payload, target)
            out[key] = payload
            log(f"  [save] {target}")
        return out

    # ── grafikler ──────────────────────────────────────────────────────────
    def _figures(self, imp: list[dict], segments: dict, key: str, label: str, schema: DatasetSchema) -> list[Path]:
        figdir = self.paths.figures / schema.name; figdir.mkdir(parents=True, exist_ok=True)
        paths = []
        top = imp[:15][::-1]
        plt.figure(figsize=(8, 6))
        plt.barh([d["display"] for d in top], [d["mean_abs_shap"] for d in top],
                 color=["#EF4444" if d["direction"] == "increases_churn" else "#3B82F6" for d in top])
        plt.xlabel("mean |SHAP| (contribution to churn probability)"); plt.title(f"Global importance – {label}")
        plt.tight_layout(); p = figdir / f"shap_global_{key}.png"; plt.savefig(p, dpi=150); plt.close(); paths.append(p)
        for by, seg in segments.items():
            if not seg:
                continue
            feats = sorted({d["feature"] for v in seg.values() for d in v[:6]})
            mat = pd.DataFrame({s: {d["feature"]: d["mean_abs_shap"] for d in v} for s, v in seg.items()}).reindex(feats).fillna(0)
            plt.figure(figsize=(1.6 * len(seg) + 3, 0.45 * len(feats) + 2))
            plt.imshow(mat.to_numpy(), aspect="auto", cmap="Reds")
            plt.xticks(range(len(mat.columns)), mat.columns, rotation=30, ha="right")
            plt.yticks(range(len(feats)), [FeatureNamer(schema).display(f) for f in feats])
            plt.colorbar(label="mean |SHAP|"); plt.title(f"Segment drivers by {by} – {label}"); plt.tight_layout()
            p = figdir / f"shap_segment_{by}_{key}.png"; plt.savefig(p, dpi=150); plt.close(); paths.append(p)
        return paths


def main(argv: list[str] | None = None) -> None:
    import argparse
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Cuvio açıklanabilirlik servisi")
    ap.add_argument("--processed", required=True)
    ap.add_argument("--key", nargs="*", default=None)
    a = ap.parse_args(argv)
    ExplainService().run(a.processed, a.key)


if __name__ == "__main__":
    main()
