"""
ChurnTrainer – ayrım, eğitim, değerlendirme.

train_experiment(exp, entries) her algoritma için: pipeline kur → CV → fit → test.
Sonuç: {algoritma: {cv, test, fit_seconds, pipeline, proba}}.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from ..core.config import Settings
from ..core.schema import DatasetSchema
from ..features.builder import FeatureBuilder
from .catalog import ModelEntry
from .evaluator import Evaluator
from .preprocessor import PreprocessorFactory
from .tracking import ExperimentTracker


class ChurnTrainer:
    def __init__(self, schema: DatasetSchema, builder: FeatureBuilder, settings: Settings | None = None,
                 tracker: ExperimentTracker | None = None) -> None:
        self.schema, self.builder = schema, builder
        self.settings = settings or Settings()
        self.evaluator = Evaluator(self.settings.cv_folds, self.settings.random_state)
        self.tracker = tracker or ExperimentTracker(enabled=False)
        self.df_tr: pd.DataFrame | None = None
        self.df_te: pd.DataFrame | None = None

    def split(self, df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        self.df_tr, self.df_te = train_test_split(df, test_size=self.settings.test_size,
                                                  stratify=df[self.schema.target], random_state=self.settings.random_state)
        return self.df_tr, self.df_te

    def build_pipeline(self, entry: ModelEntry, cols: list[str]) -> Pipeline:
        cat = [c for c in cols if c in self.builder.categorical_columns(self.df_tr)]
        num = [c for c in cols if c not in cat]
        # clone: aynı katalog nesnesi birden çok deneyde paylaşılmasın (son fit öncekileri ezer)
        return Pipeline([("prep", PreprocessorFactory.make(cat, num, entry.scale_numeric)), ("model", clone(entry.estimator))])

    def train_experiment(self, experiment: str, entries: list[ModelEntry], log) -> dict:
        cols = self.builder.feature_columns(self.df_tr, experiment)
        X_tr, y_tr = self.df_tr[cols], self.df_tr[self.schema.target].to_numpy()
        X_te, y_te = self.df_te[cols], self.df_te[self.schema.target].to_numpy()
        log(f"\n== {experiment}: {len(cols)} özellik ==")
        results = {"features": cols, "models": {}}
        for e in entries:
            t0 = time.time()
            pipe = self.build_pipeline(e, cols)
            cv = self.evaluator.cross_validate(pipe, X_tr, y_tr)
            pipe.fit(X_tr, y_tr)
            proba = pipe.predict_proba(X_te)[:, 1]
            test = self.evaluator.holdout(y_te, proba)
            secs = round(time.time() - t0, 1)
            self.tracker.log_run(f"{experiment}/{e.name}", {"experiment": experiment, "model": e.name, "n_features": len(cols)},
                                 {**{f"cv_{k}": v["mean"] for k, v in cv.items()}, **{f"test_{k}": v for k, v in test.items()}})
            results["models"][e.name] = {"cv": cv, "test": test, "fit_seconds": secs, "_pipeline": pipe, "_proba": proba}
            log(f"  {e.name:18s} CV AUC {cv['roc_auc']['mean']:.4f}±{cv['roc_auc']['std']:.4f} | test AUC {test['roc_auc']:.4f} "
                f"F1 {test['f1']:.4f} P@20 {test['precision_at_top20']:.3f} | {secs}s")
        results["best_by_cv_auc"] = max(results["models"], key=lambda m: results["models"][m]["cv"]["roc_auc"]["mean"])
        return results

    def y_test(self) -> np.ndarray:
        return self.df_te[self.schema.target].to_numpy()
