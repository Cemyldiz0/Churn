"""AnalyticsService – dashboard, segmentler, retention matrisi, metrikler, eşik optimizasyonu."""
from __future__ import annotations

import json

import pandas as pd
from sklearn.model_selection import train_test_split

from ...core.schema import Roles
from ...retention import RetentionMatrix, ThresholdOptimizer
from ..state import AppState


class AnalyticsService:
    def __init__(self, state: AppState) -> None:
        self.s = state

    def _records(self, df: pd.DataFrame) -> list[dict]:
        return json.loads(df.to_json(orient="records", date_format="iso"))

    # ── dashboard ──────────────────────────────────────────────────────────
    def dashboard(self, model: str | None = None) -> dict:
        s = self.s; key = s.resolve_model(model); sc = s.schema
        p = s.reference_scores(key); df = s.reference; y = df[sc.target]
        levels = pd.Series(s.bander.levels(p), index=df.index)
        high = levels == "High"
        value_col = sc.col(Roles.CLV_SCORE) if sc.col(Roles.CLV_SCORE) in df else None
        kpis = {"total_customers": int(len(df)), "high_risk": int(high.sum()), "medium_risk": int((levels == "Medium").sum()),
                "low_risk": int((levels == "Low").sum()), "avg_churn_prob": float(p.mean()), "actual_churn_rate": float(y.mean()),
                "flagged_at_threshold": int((p >= s.store.threshold).sum()),
                "value_at_risk": float(df.loc[high, value_col].sum()) if value_col else None,
                "value_total": float(df[value_col].sum()) if value_col else None, "value_column": value_col}
        out = {"model": key, "model_label": s.models[key].label, "dataset": sc.name, "kpis": kpis, "monthly_trend": [], "segments": [], "by_type": []}
        date_col = sc.col(Roles.SIGNUP_DATE)
        if date_col and date_col in df:
            m = (df.assign(_p=p, _m=df[date_col].dt.to_period("M").astype(str)).groupby("_m")
                   .agg(actual=(sc.target, "mean"), predicted=("_p", "mean"), customers=(sc.target, "size")).reset_index().rename(columns={"_m": "month"}))
            out["monthly_trend"] = self._records(m)
        seg_col = sc.col(Roles.SEGMENT)
        if seg_col and seg_col in df:
            agg = {"customers": (sc.target, "size"), "churn_rate": (sc.target, "mean"), "avg_prob": ("_p", "mean"), "high_risk": ("_h", "sum")}
            if value_col: agg["avg_value"] = (value_col, "mean")
            g = df.assign(_p=p, _h=high).groupby(seg_col, observed=True).agg(**agg).reset_index().rename(columns={seg_col: "segment"})
            out["segments"] = self._records(g.sort_values("churn_rate"))
        if "customer_type_label" in df:
            g = df.assign(_p=p).groupby("customer_type_label", observed=True).agg(customers=(sc.target, "size"), churn_rate=(sc.target, "mean"), avg_prob=("_p", "mean")).reset_index().rename(columns={"customer_type_label": "type"})
            out["by_type"] = self._records(g)
        return out

    # ── segmentler ─────────────────────────────────────────────────────────
    def segments(self, model: str | None = None) -> dict:
        s = self.s; key = s.resolve_model(model); sc = s.schema
        p = s.reference_scores(key); df = s.reference
        payload = dict(s.segments_json or {})
        payload["model"] = key
        payload["column_labels"] = {c: s.namer(key).display(c) for c in payload.get("columns", [])}
        if s.clusterer is not None:
            names = s.clusterer.label_names(s.clusterer.predict(df))
            prof = (df.assign(_p=p, _c=names.to_numpy()).groupby("_c", observed=True)
                      .agg(customers=(sc.target, "size"), churn_rate=(sc.target, "mean"), avg_prob=("_p", "mean"),
                           **{f"avg_{c}": (c, "mean") for c in s.clusterer.columns}).reset_index().rename(columns={"_c": "segment"}))
            payload["clusters"] = self._records(prof)
            x, yv = sc.col(Roles.MONETARY), sc.col(Roles.DATA_USAGE)
            if x in df and yv in df:
                sample = df.assign(_p=p, _c=names.to_numpy()).sample(n=min(1500, len(df)), random_state=s.settings.random_state)
                payload["scatter"] = self._records(sample[[x, yv, "_p", "_c"]].rename(columns={x: "x", yv: "y", "_p": "prob", "_c": "cluster"}))
                payload["scatter_axes"] = {"x": s.namer(key).display(x), "y": s.namer(key).display(yv)}
        payload["segment_shap"] = s.explain.get(key, {}).get("segment_importance", {})
        return payload

    # ── retention ──────────────────────────────────────────────────────────
    def retention(self, model: str | None = None) -> dict:
        s = self.s; key = s.resolve_model(model); sc = s.schema
        p = s.reference_scores(key); df = s.reference
        rows = RetentionMatrix(s.rules, s.bander).build(df, p, sc.col(Roles.SEGMENT), sc.col(Roles.CLV_SCORE), "nbo_is_upgrade")
        nbo = sc.col(Roles.NEXT_BEST_OFFER)
        nbo_dist = []
        if nbo and nbo in df:
            d = df.assign(_l=s.bander.levels(p)); d = d[d["_l"] == "High"]
            nbo_dist = self._records(d.groupby(nbo, observed=True).size().rename("count").reset_index().rename(columns={nbo: "offer"}))
        return {"model": key, "matrix": rows, "nbo_distribution_high_risk": nbo_dist, "assumption_note": s.rules.note,
                "value_column": sc.col(Roles.CLV_SCORE)}

    # ── eşik optimizasyonu (kilitli test setinde) ──────────────────────────
    def optimize_threshold(self, fp_cost: float, fn_cost: float, model: str | None = None) -> dict:
        s = self.s; key = s.resolve_model(model); sc = s.schema
        _, te = train_test_split(s.reference, test_size=s.settings.test_size, stratify=s.reference[sc.target], random_state=s.settings.random_state)
        p = s.models[key].predict_proba(te); y = te[sc.target].to_numpy()
        return {"model": key, **ThresholdOptimizer().optimize(y, p, fp_cost, fn_cost, s.store.threshold)}

    # ── model bilgisi ──────────────────────────────────────────────────────
    def models(self) -> list[dict]:
        s = self.s
        return [{"key": k, "label": b.label, "experiment": b.experiment, "algorithm": b.algorithm, "trained_at": b.trained_at,
                 "test": b.test_metrics, "n_features": len(b.features), "active": k == s.store.active_model} for k, b in s.models.items()]

    def settings_view(self) -> dict:
        s = self.s; p = s.reference_scores(s.store.active_model)
        return {**s.store.data, "flagged_at_threshold": int((p >= s.store.threshold).sum()), "total_customers": int(len(p))}
