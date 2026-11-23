"""
ModelingService – uçtan uca: özellikli parquet → eğitim → kayıt → metrics.json.

Üretim kaydı (her zaman Random Forest):
  production : "core" deney setinde RF
  behavioral : "behavioral" (monetary'siz) deney setinde RF  — monetary rolü varsa
--compare ile her deney setinde katalogdaki tüm algoritmalar da koşulur (rapor için).

CLI:  python -m cuvio.modeling --processed data/processed/v2 [--compare] [--quick] [--no-mlflow]
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

from ..core.config import Paths, Settings
from ..core.schema import DatasetSchema, Roles
from ..data.service import DataService
from ..features.builder import FeatureBuilder
from ..features.service import FeatureService
from .catalog import ModelCatalog
from .evaluator import Evaluator
from .registry import ModelBundle, ModelRegistry
from .tracking import ExperimentTracker
from .trainer import ChurnTrainer


class ModelingService:
    REGISTRY_PLAN = {"production": ("core", "Production (Random Forest)"),
                     "behavioral": ("behavioral", "Behavioral (no spending)")}

    def __init__(self, paths: Paths | None = None, settings: Settings | None = None) -> None:
        self.paths = (paths or Paths()).ensure()
        self.settings = settings or Settings()

    def run(self, processed_dir: Path | str, compare: bool = False, quick: bool = False,
            mlflow: bool = True, log=print, models_dir: Path | str | None = None) -> dict:
        processed_dir = Path(processed_dir)
        schema = DatasetSchema.from_json(processed_dir / DataService.SCHEMA_FILE)
        builder = FeatureBuilder.load(processed_dir / FeatureService.BUILDER_FILE)
        df = pd.read_parquet(processed_dir / FeatureService.FEATURES_FILE)

        tracker = ExperimentTracker(enabled=mlflow, db_path=self.paths.root / "artifacts" / "mlflow.db", experiment=f"cuvio-{schema.name}")
        trainer = ChurnTrainer(schema, builder, self.settings, tracker)
        trainer.split(df)
        log(f"[split] train {len(trainer.df_tr)} / test {len(trainer.df_te)} · pozitif oran %{df[schema.target].mean()*100:.1f}")

        catalog = ModelCatalog(self.settings.random_state, quick)
        entries = catalog.comparison() if compare else [catalog.production()]
        experiments = [e for e in FeatureBuilder.EXPERIMENTS
                       if not (e == "behavioral" and not (schema.col(Roles.MONETARY) or schema.suspect_columns))
                       and not (e == "with_derived" and not schema.derived_columns)]
        results = {exp: trainer.train_experiment(exp, entries, log) for exp in experiments}

        registry = ModelRegistry.at(models_dir) if models_dir else ModelRegistry(self.paths.models, schema.name)
        y_te, evaluator = trainer.y_test(), Evaluator(self.settings.cv_folds, self.settings.random_state)
        registry_out = {}
        for key, (exp, label) in self.REGISTRY_PLAN.items():
            if exp not in results:
                continue
            r = results[exp]["models"][ModelCatalog.PRODUCTION]
            bundle = ModelBundle(key=key, label=label, experiment=exp, algorithm=ModelCatalog.PRODUCTION,
                                 pipeline=r["_pipeline"], features=results[exp]["features"],
                                 categorical=[c for c in results[exp]["features"] if c in builder.categorical_columns(df)],
                                 dataset=schema.name, test_metrics=r["test"])
            registry.save(bundle)
            registry_out[key] = {"experiment": exp, "algorithm": ModelCatalog.PRODUCTION, "label": label,
                                 "test": r["test"], "cv": r["cv"], **evaluator.curves(y_te, r["_proba"])}
            log(f"[registry] {key:10s} = {exp}/{ModelCatalog.PRODUCTION} -> {registry.dir / (key + '.joblib')}")

        metrics = {"dataset": schema.name, "generated_at": datetime.now().isoformat(timespec="seconds"),
                   "quick": quick, "compare": compare, "n_train": int(len(trainer.df_tr)), "n_test": int(len(trainer.df_te)),
                   "cv_folds": self.settings.cv_folds, "test_size": self.settings.test_size,
                   "experiments": {exp: {"n_features": len(r["features"]), "best_by_cv_auc": r["best_by_cv_auc"],
                                         "models": {m: {k: v for k, v in mr.items() if not k.startswith("_")} for m, mr in r["models"].items()}}
                                   for exp, r in results.items()},
                   "registry": registry_out, "mlflow": tracker.enabled}
        registry.write_metrics(metrics)
        log(f"[metrics] {registry.dir / ModelRegistry.METRICS_FILE}")
        return metrics


def main(argv: list[str] | None = None) -> None:
    import argparse
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Cuvio modelleme servisi (üretim: Random Forest)")
    ap.add_argument("--processed", required=True)
    ap.add_argument("--compare", action="store_true", help="tüm algoritmaları da koş (rapor)")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--no-mlflow", action="store_true")
    a = ap.parse_args(argv)
    ModelingService().run(a.processed, compare=a.compare, quick=a.quick, mlflow=not a.no_mlflow)


if __name__ == "__main__":
    main()
