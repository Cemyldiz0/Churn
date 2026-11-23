"""
InteractionAnalyzer – SHAP etkileşim değerleri.

TreeExplainer.shap_interaction_values maliyeti ağaç derinliğiyle karesel büyür;
Random Forest (derin ağaçlar, yüzlerce ağaç) üzerinde saatler sürebilir.
Bu yüzden etkileşimler, aynı dönüştürülmüş veride eğitilen SIĞ bir
gradient boosting vekil modelinden (depth 4, 150 ağaç) hesaplanır ve çıktıda
"source: proxy" olarak işaretlenir. Vekil, ana modelin tahminlerini (olasılık)
hedef alır; yani ana modelin öğrendiği yüzeyin etkileşim yapısını özetler.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import shap

from ..modeling.registry import ModelBundle
from .naming import FeatureNamer


class InteractionAnalyzer:
    def __init__(self, bundle: ModelBundle, namer: FeatureNamer, seed: int = 42) -> None:
        self.bundle, self.namer, self.seed = bundle, namer, seed

    def _proxy(self, Xt: pd.DataFrame, target: np.ndarray):
        try:
            from lightgbm import LGBMClassifier
            return LGBMClassifier(n_estimators=150, learning_rate=0.1, max_depth=4, num_leaves=15, verbose=-1,
                                  random_state=self.seed).fit(Xt, target), "proxy LightGBM (depth 4) fitted to model predictions"
        except ImportError:
            from sklearn.ensemble import GradientBoostingClassifier
            return GradientBoostingClassifier(n_estimators=150, max_depth=3, random_state=self.seed).fit(Xt, target), \
                "proxy sklearn GBM (depth 3) fitted to model predictions"

    def top_pairs(self, X_fit: pd.DataFrame, X_eval: pd.DataFrame, top: int = 10, max_rows: int = 200) -> list[dict]:
        prep = self.bundle.preprocessor
        Xt_fit = prep.transform(X_fit[self.bundle.features])
        # vekil hedef: ana modelin kararı (olasılık >= 0.5)
        target = (self.bundle.model.predict_proba(Xt_fit)[:, 1] >= 0.5).astype(int)
        if target.min() == target.max():
            return [{"note": "interaction unavailable: model predicts a single class on the fit sample"}]
        proxy, source = self._proxy(Xt_fit, target)
        Xt = prep.transform(X_eval[self.bundle.features].iloc[:max_rows])
        cols = list(Xt.columns)
        try:
            inter = shap.TreeExplainer(proxy).shap_interaction_values(Xt)
            if isinstance(inter, list):
                inter = inter[1]
            if inter.ndim == 4:
                inter = inter[..., 1]
        except Exception as e:
            return [{"note": f"interaction unavailable: {e}"}]
        groups = self.namer.groups(cols)
        feats = sorted(set(groups.values()))
        gi = {f: [i for i, c in enumerate(cols) if groups[c] == f] for f in feats}
        pairs = []
        for i, a in enumerate(feats):
            for b in feats[i + 1:]:
                block = inter[:, gi[a], :][:, :, gi[b]]
                pairs.append({"feature_a": a, "feature_b": b,
                              "display": f"{self.namer.display(a)} × {self.namer.display(b)}",
                              "mean_abs_interaction": float(np.abs(block.sum(axis=(1, 2))).mean()), "source": source})
        return sorted(pairs, key=lambda d: -d["mean_abs_interaction"])[:top]
