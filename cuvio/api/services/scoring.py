"""ScoringService – tekil tahmin + SHAP + öneri, what-if, toplu skorlama."""
from __future__ import annotations

import json
from datetime import datetime

import numpy as np
import pandas as pd

from ..state import AppState


class ScoringService:
    PREVIEW_ROWS = 200

    def __init__(self, state: AppState) -> None:
        self.s = state

    def predict_one(self, customer: dict, model: str | None = None, top: int = 8) -> dict:
        s = self.s
        key = s.resolve_model(model)
        b = s.models[key]
        X = s.frame_from_input(customer)
        prob = float(b.predict_proba(X)[0])
        level = s.bander.level(prob)
        seg_col = s.segment_column
        segment = str(X[seg_col].iloc[0]) if seg_col and seg_col in X else None
        explainer = s.explainer(key)
        return {"model": key, "model_label": b.label, "churn_prob": prob, "risk_level": level,
                "threshold": s.store.threshold, "flagged": prob >= s.store.threshold,
                "base_value": explainer.base_value, "shap_top": explainer.explain_one(X, top),
                "segment": segment, "recommendation": s.recommend(segment, level)}

    def whatif(self, customer: dict, overrides: dict, model: str | None = None) -> dict:
        key = self.s.resolve_model(model)
        b = self.s.models[key]
        base = float(b.predict_proba(self.s.frame_from_input(customer))[0])
        new = float(b.predict_proba(self.s.frame_from_input({**customer, **overrides}))[0])
        return {"model": key, "base_prob": base, "new_prob": new, "delta": new - base, "changed_fields": overrides}

    def batch(self, df_raw: pd.DataFrame, model: str | None = None) -> dict:
        s = self.s
        key = s.resolve_model(model)
        p = s.models[key].predict_proba(s.frame_from_raw(df_raw))
        out = s.data.cleaner.transform(df_raw).copy()
        out["churn_prob"] = np.round(p, 4)
        out["risk_level"] = s.bander.levels(p)
        out["flagged"] = p >= s.store.threshold
        id_col = s.schema.id_column
        if id_col and id_col in df_raw and id_col not in out:
            out.insert(0, id_col, df_raw[id_col].to_numpy())
        meta = {"model": key, "n_rows": int(len(out)), "risk_counts": out["risk_level"].value_counts().to_dict(),
                "flagged": int(out["flagged"].sum()), "avg_prob": float(p.mean()), "created_at": datetime.now().isoformat(timespec="seconds")}
        job_id = s.jobs.save(out, meta)
        return {"job_id": job_id, **meta, "columns": list(out.columns),
                "preview": json.loads(out.head(self.PREVIEW_ROWS).to_json(orient="records", date_format="iso"))}
