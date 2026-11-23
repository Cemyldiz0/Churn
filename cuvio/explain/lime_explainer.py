"""LimeExplainer – tek müşteri için yerel doğrusal açıklama (LIME)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from lime.lime_tabular import LimeTabularExplainer

from ..modeling.registry import ModelBundle


class LimeExplainer:
    def __init__(self, bundle: ModelBundle, X_train: pd.DataFrame, seed: int = 42) -> None:
        self.bundle = bundle
        Xt = bundle.preprocessor.transform(X_train[bundle.features])
        self.cols = list(Xt.columns)
        self._explainer = LimeTabularExplainer(Xt.to_numpy(), feature_names=self.cols, class_names=["stay", "churn"],
                                               discretize_continuous=True, random_state=seed)

    def explain(self, X_row: pd.DataFrame, num_features: int = 8) -> list[dict]:
        xt = self.bundle.preprocessor.transform(X_row[self.bundle.features]).iloc[0].to_numpy()
        model = self.bundle.model
        exp = self._explainer.explain_instance(xt, lambda a: model.predict_proba(pd.DataFrame(a, columns=self.cols)),
                                               num_features=num_features)
        return [{"rule": r, "weight": float(w)} for r, w in exp.as_list()]
