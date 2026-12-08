"""AnalyticsService – dashboard, segmentler, retention matrisi, metrikler, eşik optimizasyonu."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from ...core.constants import Derived, RiskLevels, Roles
from ...retention import RetentionMatrix, ThresholdOptimizer
from ..state import AppState


class AnalyticsService:
    SCATTER_SAMPLE = 1500
    TOP_RISK = 10
    _top_cache: dict = {}            # shared across requests: SHAP for the top-risk list is computed once per population

    def __init__(self, state: AppState) -> None:
        self.s = state

    @staticmethod
    def _records(df: pd.DataFrame) -> list[dict]:
        return json.loads(df.to_json(orient="records", date_format="iso"))

    # ── overview: current customers only ───────────────────────────────────
    def dashboard(self, model: str | None = None) -> dict:
        """History (the training table, incl. customers who already left) is only used for the track record and for each
        segment's past churn rate. Every count and amount on the page is about customers who can still be contacted."""
        s = self.s; key = s.resolve_model(model); sc = s.schema
        df, p, ids = s.current(key)
        ref = s.reference; y = ref[sc.target]
        levels = pd.Series(s.bander.levels(p), index=df.index)
        high = levels == RiskLevels.HIGH
        value_col = s.value_column if s.value_column in df else None
        kpis = {"total_customers": int(len(df)), "high_risk": int(high.sum()), "medium_risk": int((levels == RiskLevels.MEDIUM).sum()),
                "low_risk": int((levels == RiskLevels.LOW).sum()), "avg_churn_prob": float(p.mean()) if len(p) else 0.0,
                "expected_churners": float(p.sum()), "historical_churn_rate": float(y.mean()),
                "flagged_at_threshold": int((p >= s.store.threshold).sum()),
                "value_at_risk": float(df.loc[high, value_col].sum()) if value_col else None,
                "value_total": float(df[value_col].sum()) if value_col else None,
                "expected_value_loss": float((df[value_col].to_numpy() * p).sum()) if value_col else None,
                "value_column": value_col, "value_label": s.namer(key).display(value_col) if value_col else None,
                "value_estimated": value_col == Derived.EST_VALUE}
        out = {"model": key, "model_label": s.models[key].label, "dataset": sc.name, "population": s.population_info(),
               "kpis": kpis, "segments": [], "by_type": [], "top_risk": self._top_risk(key), "track_record": self._track_record(key)}
        seg_col = s.segment_column if s.segment_column in df else None
        if seg_col:
            agg = {"customers": ("_p", "size"), "avg_prob": ("_p", "mean"), "high_risk": ("_h", "sum")}
            if value_col: agg["avg_value"] = (value_col, "mean")
            g = df.assign(_p=p, _h=high).groupby(seg_col, observed=True).agg(**agg).reset_index().rename(columns={seg_col: "segment"})
            g["past_churn_rate"] = g["segment"].map(ref.groupby(seg_col, observed=True)[sc.target].mean())
            out["segments"] = self._records(g.sort_values("avg_prob", ascending=False))
        type_col = Derived.CUSTOMER_TYPE_LABEL          # produced by DemographicFeatures when a customer-type role exists
        if type_col in df:
            g = (df.assign(_p=p, _h=high).groupby(type_col, observed=True)
                   .agg(customers=("_p", "size"), avg_prob=("_p", "mean"), high_risk=("_h", "sum")).reset_index().rename(columns={type_col: "type"}))
            out["by_type"] = self._records(g)
        return out

    def _top_risk(self, key: str) -> list[dict]:
        """Who to contact first: high-risk current customers ranked by expected loss (probability × value; probability alone
        when the dataset has no value column), with the main reason behind each score and the recommended action."""
        s = self.s
        df, p, ids = s.current(key)
        if not len(df):
            return []
        cache_key = (id(s), key, s.population_version)
        if self._top_cache.get("key") != cache_key:
            value_col = s.value_column if s.value_column in df else None
            worth = p * np.clip(df[value_col].fillna(0).to_numpy(dtype=float), 0, None) if value_col else p
            at_risk = np.array(s.bander.levels(p)) == RiskLevels.HIGH
            pool = np.flatnonzero(at_risk) if at_risk.any() else np.arange(len(p))
            order = pool[np.lexsort((-p[pool], -worth[pool]))][: self.TOP_RISK]
            top = df.iloc[order]
            try:
                shap = s.explainer(key).values(top)
            except Exception:                              # explanation is a nicety here; the list must still load
                shap = None
            seg_col = s.segment_column if s.segment_column in df else None
            rows = []
            for n, i in enumerate(order):
                prob = float(p[i]); level = s.bander.level(prob)
                seg = str(top[seg_col].iloc[n]) if seg_col else None
                reason = None
                if shap is not None:
                    feat = shap.iloc[n].idxmax()
                    if shap.iloc[n][feat] > 0:
                        reason = {"display": s.namer(key).display(feat), "points": float(shap.iloc[n][feat])}
                rec = s.recommend(seg, level)
                rows.append({"id": str(ids.iloc[i]), "churn_prob": prob, "risk_level": level, "segment": seg,
                             "value": float(top[value_col].iloc[n]) if value_col else None,
                             "expected_loss": float(worth[i]) if value_col else None, "reason": reason,
                             "action": rec["action"], "priority": rec["priority"]})
            self._top_cache.update(key=cache_key, rows=rows)
        return self._top_cache["rows"]

    def _track_record(self, key: str) -> dict | None:
        """Proof on customers the model never saw: of the top 20% riskiest test customers, how many really left."""
        t = self.s.models[key].test_metrics or {}
        n_test = self.s.metrics.get("n_test")
        if not n_test or "precision_at_top20" not in t:
            return None
        top_n = int(round(0.2 * n_test))
        return {"n_test": int(n_test), "top_n": top_n, "hits": int(round(t["precision_at_top20"] * top_n)),
                "precision_at_top20": t["precision_at_top20"], "recall_at_top20": t.get("recall_at_top20")}

    # ── segments ───────────────────────────────────────────────────────────
    def segments(self, model: str | None = None) -> dict:
        s = self.s; key = s.resolve_model(model); sc = s.schema
        df, p, _ = s.current(key)
        payload = dict(s.segments_json or {})
        payload["model"] = key
        payload["population"] = s.population_info()
        payload["column_labels"] = {c: s.namer(key).display(c) for c in payload.get("columns", [])}
        if s.clusterer is not None and len(df):
            names = s.clusterer.label_names(s.clusterer.predict(df))
            high = np.array(s.bander.levels(p)) == RiskLevels.HIGH
            prof = (df.assign(_p=p, _h=high, _c=names.to_numpy()).groupby("_c", observed=True)
                      .agg(customers=("_p", "size"), avg_prob=("_p", "mean"), high_risk=("_h", "sum"),
                           **{f"avg_{c}": (c, "mean") for c in s.clusterer.columns}).reset_index().rename(columns={"_c": "segment"}))
            past = s.reference.assign(_c=s.clusterer.label_names(s.clusterer.predict(s.reference)).to_numpy()).groupby("_c", observed=True)[sc.target].mean()
            prof["past_churn_rate"] = prof["segment"].map(past)
            payload["clusters"] = self._records(prof)
            x, yv = (s.clusterer.columns + [None, None])[:2]         # scatter: first two clustering columns
            if x and yv:
                sample = df.assign(_p=p, _c=names.to_numpy()).sample(n=min(self.SCATTER_SAMPLE, len(df)), random_state=s.settings.random_state)
                payload["scatter"] = self._records(sample[[x, yv, "_p", "_c"]].rename(columns={x: "x", yv: "y", "_p": "prob", "_c": "cluster"}))
                payload["scatter_axes"] = {"x": s.namer(key).display(x), "y": s.namer(key).display(yv)}
        payload["segment_shap"] = s.explain.get(key, {}).get("segment_importance", {})
        payload["value_estimated"] = s.segment_column == Derived.EST_VALUE_TIER
        return payload

    # ── retention ──────────────────────────────────────────────────────────
    def retention(self, model: str | None = None) -> dict:
        s = self.s; key = s.resolve_model(model); sc = s.schema
        df, p, _ = s.current(key)
        value_col = s.value_column if s.value_column in df else None
        seg_col = s.segment_column if s.segment_column in df else None
        rows = RetentionMatrix(s.rules, s.bander).build(df, p, seg_col, value_col, Derived.NBO_IS_UPGRADE, s.segment_order) if len(df) else []
        nbo = sc.col(Roles.NEXT_BEST_OFFER)
        nbo_dist = []
        if nbo and nbo in df:
            d = df.assign(_l=s.bander.levels(p)); d = d[d["_l"] == RiskLevels.HIGH]
            nbo_dist = self._records(d.groupby(nbo, observed=True).size().rename("count").reset_index().rename(columns={nbo: "offer"}))
        return {"model": key, "matrix": rows, "nbo_distribution_high_risk": nbo_dist, "assumption_note": s.rules.note,
                "population": s.population_info(),
                "value_column": value_col, "value_label": s.namer(key).display(value_col) if value_col else None,
                "value_estimated": value_col == Derived.EST_VALUE, "segment_column": seg_col}

    # ── track record on the locked test set ────────────────────────────────
    def _test_split(self, key: str) -> tuple[np.ndarray, np.ndarray]:
        s = self.s; sc = s.schema
        _, te = train_test_split(s.reference, test_size=s.settings.test_size, stratify=s.reference[sc.target], random_state=s.settings.random_state)
        return te[sc.target].to_numpy(), s.models[key].predict_proba(te)

    def backtest(self, model: str | None = None) -> dict:
        """"If you had contacted the riskiest X% ..." curve on the held-out test customers, plus actual vs predicted churn by signup month."""
        s = self.s; key = s.resolve_model(model); sc = s.schema
        y, p = self._test_split(key)
        order = np.argsort(-p); hits = np.cumsum(y[order]); n = len(y); total = max(1, int(y.sum()))
        gain = []
        for share in range(1, 101):
            k = max(1, int(round(n * share / 100)))
            gain.append({"share": share / 100, "contacted": k, "leavers_reached": int(hits[k - 1]),
                         "precision": float(hits[k - 1] / k), "recall": float(hits[k - 1] / total)})
        out = {"model": key, "model_label": s.models[key].label, "n_test": n, "leavers": int(y.sum()), "gain": gain,
               "current_customers": s.population_info()["customers"], "monthly_trend": []}
        date_col = sc.col(Roles.SIGNUP_DATE)
        if date_col and date_col in s.reference:
            df = s.reference
            m = (df.assign(_p=s.oof_scores(key), _m=df[date_col].dt.to_period("M").astype(str)).groupby("_m")
                   .agg(actual=(sc.target, "mean"), predicted=("_p", "mean"), customers=(sc.target, "size")).reset_index().rename(columns={"_m": "month"}))
            out["monthly_trend"] = self._records(m)
        return out

    # ── threshold optimisation (locked test set) ──────────────────────────
    def optimize_threshold(self, fp_cost: float, fn_cost: float, model: str | None = None) -> dict:
        s = self.s; key = s.resolve_model(model)
        y, p = self._test_split(key)
        return {"model": key, **ThresholdOptimizer().optimize(y, p, fp_cost, fn_cost, s.store.threshold)}

    # ── model bilgisi ──────────────────────────────────────────────────────
    def models(self) -> list[dict]:
        s = self.s
        return [{"key": k, "label": b.label, "experiment": b.experiment, "algorithm": b.algorithm, "trained_at": b.trained_at,
                 "test": b.test_metrics, "n_features": len(b.features), "active": k == s.store.active_model} for k, b in s.models.items()]

    def settings_view(self) -> dict:
        s = self.s; p = s.current(s.store.active_model)[1]
        return {**s.store.data, "flagged_at_threshold": int((p >= s.store.threshold).sum()), "total_customers": int(len(p))}
