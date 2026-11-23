"""ScoringService – tekil tahmin + SHAP + öneri, what-if, toplu skorlama."""
from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd

from ...core.schema import Roles
from ..state import AppState


class ScoringService:
    def __init__(self, state: AppState) -> None:
        self.s = state

    def predict_one(self, customer: dict, model: str | None = None, top: int = 8) -> dict:
        key = self.s.resolve_model(model)
        b = self.s.models[key]
        X = self.s.frame_from_input(customer)
        prob = float(b.predict_proba(X)[0])
        shap_top = self.s.explainer(key).explain_one(X, top)
        level = self.s.bander.level(prob)
        seg_col = self.s.schema.col(Roles.SEGMENT)
        segment = str(customer.get(seg_col)) if seg_col and customer.get(seg_col) is not None else None
        return {"model": key, "model_label": b.label, "churn_prob": prob, "risk_level": level,
                "threshold": self.s.store.threshold, "flagged": prob >= self.s.store.threshold,
                "base_value": self.s.explainer(key).base_value, "shap_top": shap_top,
                "recommendation": self.s.rules.recommend(segment, level)}

    def whatif(self, customer: dict, overrides: dict, model: str | None = None) -> dict:
        key = self.s.resolve_model(model)
        b = self.s.models[key]
        base = float(b.predict_proba(self.s.frame_from_input(customer))[0])
        new = float(b.predict_proba(self.s.frame_from_input({**customer, **overrides}))[0])
        return {"model": key, "base_prob": base, "new_prob": new, "delta": new - base, "changed_fields": overrides}

    def batch(self, df_raw: pd.DataFrame, model: str | None = None, preview_rows: int = 200) -> dict:
        key = self.s.resolve_model(model)
        X = self.s.frame_from_raw(df_raw)
        p = self.s.models[key].predict_proba(X)
        out = self.s.data.cleaner.transform(df_raw).copy()
        out["churn_prob"] = np.round(p, 4)
        out["risk_level"] = self.s.bander.levels(p)
        out["flagged"] = p >= self.s.store.threshold
        if self.s.schema.id_column and self.s.schema.id_column in df_raw and self.s.schema.id_column not in out:
            out.insert(0, self.s.schema.id_column, df_raw[self.s.schema.id_column].to_numpy())
        meta = {"model": key, "n_rows": int(len(out)), "risk_counts": out["risk_level"].value_counts().to_dict(),
                "flagged": int(out["flagged"].sum()), "avg_prob": float(p.mean()), "created_at": datetime.now().isoformat(timespec="seconds")}
        job_id = self.s.jobs.save(out, meta)
        import json
        return {"job_id": job_id, **meta, "columns": list(out.columns),
                "preview": json.loads(out.head(preview_rows).to_json(orient="records", date_format="iso"))}
