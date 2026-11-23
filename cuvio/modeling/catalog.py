"""
ModelCatalog – algoritma kataloğu.

Üretim modeli RANDOM FOREST'tır (kullanıcı kararı). Diğerleri isteğe bağlı
karşılaştırma modunda (--compare) eğitilir; raporda yer alır, üretime girmez.
"""
from __future__ import annotations

from dataclasses import dataclass

from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression


@dataclass
class ModelEntry:
    name: str
    estimator: object
    scale_numeric: bool = False


class ModelCatalog:
    PRODUCTION = "RandomForest"

    def __init__(self, random_state: int = 42, quick: bool = False) -> None:
        self.rs, self.quick = random_state, quick

    def random_forest(self) -> ModelEntry:
        n = 100 if self.quick else 500
        return ModelEntry(self.PRODUCTION, RandomForestClassifier(
            n_estimators=n, min_samples_leaf=2, max_features="sqrt", class_weight="balanced_subsample",
            n_jobs=-1, random_state=self.rs), False)

    def production(self) -> ModelEntry:
        return self.random_forest()

    def comparison(self) -> list[ModelEntry]:
        """Karşılaştırma seti: baseline + boosting'ler (kuruluysa)."""
        entries = [ModelEntry("LogisticRegression", LogisticRegression(max_iter=3000, random_state=self.rs), True),
                   self.random_forest()]
        n = 100 if self.quick else 400
        try:
            from xgboost import XGBClassifier
            entries.append(ModelEntry("XGBoost", XGBClassifier(n_estimators=n, learning_rate=0.05, max_depth=5, subsample=0.8,
                                                             colsample_bytree=0.8, eval_metric="logloss", n_jobs=-1,
                                                             random_state=self.rs, verbosity=0)))
        except ImportError:
            pass
        try:
            from lightgbm import LGBMClassifier
            entries.append(ModelEntry("LightGBM", LGBMClassifier(n_estimators=n, learning_rate=0.05, num_leaves=31, subsample=0.8,
                                                               subsample_freq=1, colsample_bytree=0.8, random_state=self.rs,
                                                               verbose=-1, n_jobs=-1)))
        except ImportError:
            pass
        try:
            from catboost import CatBoostClassifier
            entries.append(ModelEntry("CatBoost", CatBoostClassifier(iterations=n, learning_rate=0.05, depth=6,
                                                                   random_seed=self.rs, verbose=0, thread_count=-1)))
        except ImportError:
            pass
        return entries
