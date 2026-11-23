"""ContextBuilder – servis çıktılarından LLM'e verilecek kompakt bağlam sözlükleri."""
from __future__ import annotations


class ContextBuilder:
    @staticmethod
    def executive(model_label: str, dashboard: dict, retention: dict, explain: dict) -> dict:
        k = dashboard["kpis"]
        return {"model": model_label,
                "kpis": {"total_customers": k["total_customers"], "high_risk": k["high_risk"],
                         "high_risk_share": f"{k['high_risk'] / max(1, k['total_customers']):.0%}",
                         "avg_churn_prob": f"{k['avg_churn_prob']:.0%}", "actual_churn_rate": f"{k['actual_churn_rate']:.0%}"},
                "segments": [{"segment": s["segment"], "customers": s["customers"], "churn_rate": f"{s['churn_rate']:.0%}"} for s in dashboard.get("segments", [])],
                "global_drivers": [{"display": g["display"], "mean_abs_shap_points": round(g["mean_abs_shap"] * 100, 1), "direction": g["direction"]}
                                   for g in explain.get("global_importance", [])[:6]],
                "top_actions": [{k2: (round(v, 1) if isinstance(v, float) else v) for k2, v in a.items()
                                 if k2 in ("segment", "risk_level", "customers", "action", "expected_customers_saved", "total_cost", "value_saved", "priority")}
                                for a in retention.get("matrix", [])[:5]],
                "assumption_note": retention.get("assumption_note", "")}

    @staticmethod
    def customer(model_label: str, prediction: dict, customer: dict, keys: list[str]) -> dict:
        return {"model": model_label, **{k: prediction.get(k) for k in ("churn_prob", "risk_level", "threshold", "flagged", "base_value")},
                "shap_top": [{"display": s["display"], "value": s.get("value"), "shap": round(s["shap"], 3)} for s in prediction.get("shap_top", [])[:6]],
                "recommendation": prediction.get("recommendation"),
                "customer": {k: customer.get(k) for k in keys if k in customer}}

    @staticmethod
    def segment(model_label: str, segment: str, profile: dict, drivers: list[dict], action: str) -> dict:
        return {"model": model_label, "segment": segment,
                "profile": {k: (round(v, 2) if isinstance(v, float) else v) for k, v in profile.items()},
                "segment_drivers": [{"display": d["display"], "mean_shap_points": round(d["mean_shap"] * 100, 1)} for d in drivers[:6]],
                "action": action}
