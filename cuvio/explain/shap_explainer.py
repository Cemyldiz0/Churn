"""
ShapExplainer – model-bağımsız permütasyon SHAP, OLASILIK çıktısı üzerinde.
One-hot sütunları kaynak özelliğe toplar. Global, segment bazlı ve tekil açıklama üretir.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import shap

from ..modeling.registry import ModelBundle
from .naming import FeatureNamer


class ShapExplainer:
    def __init__(self, bundle: ModelBundle, namer: FeatureNamer, background: pd.DataFrame, seed: int = 42) -> None:
        self.bundle, self.namer = bundle, namer
        prep, model = bundle.preprocessor, bundle.model
        Xbg = prep.transform(background[bundle.features])
        self.cols = list(Xbg.columns)
        self.groups = namer.groups(self.cols)
        f = lambda a: model.predict_proba(pd.DataFrame(a, columns=self.cols))[:, 1]
        self._explainer = shap.PermutationExplainer(f, Xbg.to_numpy(), feature_names=self.cols, seed=seed)
        self.base_value: float | None = None

    # ── hesap ──────────────────────────────────────────────────────────────
    def values(self, X: pd.DataFrame) -> pd.DataFrame:
        """Satır × kaynak-özellik SHAP matrisi (olasılık puanı)."""
        Xt = self.bundle.preprocessor.transform(X[self.bundle.features])
        sv = self._explainer(Xt.to_numpy(), max_evals=2 * len(self.cols) + 1, silent=True)
        self.base_value = float(np.mean(sv.base_values))
        raw = pd.DataFrame(sv.values, columns=self.cols, index=X.index)
        return raw.T.groupby(raw.columns.map(self.groups)).sum().T

    # ── özetler ────────────────────────────────────────────────────────────
    def global_importance(self, shap_df: pd.DataFrame, X: pd.DataFrame) -> list[dict]:
        out = []
        for feat in shap_df.columns:
            v = shap_df[feat].to_numpy()
            if feat in X and pd.api.types.is_numeric_dtype(X[feat]) and X[feat].nunique() > 1:
                d = float(np.corrcoef(X[feat].to_numpy(dtype=float), v)[0, 1])
            else:
                d = float(np.sign(v.mean()))
            out.append({"feature": feat, "display": self.namer.display(feat), "mean_abs_shap": float(np.abs(v).mean()),
                        "mean_shap": float(v.mean()), "direction": "increases_churn" if d > 0 else "decreases_churn"})
        return sorted(out, key=lambda r: -r["mean_abs_shap"])

    def segment_importance(self, shap_df: pd.DataFrame, by: pd.Series, top: int = 8) -> dict:
        res = {}
        for seg, idx in by.groupby(by.astype(str), observed=True).groups.items():
            sub = shap_df.loc[idx]
            mean_abs = sub.abs().mean().sort_values(ascending=False).head(top)
            res[str(seg)] = [{"feature": f, "display": self.namer.display(f), "mean_abs_shap": float(v),
                              "mean_shap": float(sub[f].mean())} for f, v in mean_abs.items()]
        return res

    def explain_one(self, X_row: pd.DataFrame, top: int = 8) -> list[dict]:
        agg = self.values(X_row).iloc[0]
        items = []
        for feat, _ in agg.abs().sort_values(ascending=False).head(top).items():
            s = float(agg[feat]); raw = X_row.iloc[0][feat] if feat in X_row else None
            items.append({"feature": feat, "display": self.namer.display(feat),
                          "value": None if raw is None else (raw.item() if hasattr(raw, "item") else str(raw)),
                          "shap": s, "direction": "increases_churn" if s > 0 else "decreases_churn"})
        return items
