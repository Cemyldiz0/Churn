"""InsightService – kapsamına göre bağlam kurar, InsightEngine'i çağırır."""
from __future__ import annotations

from ...core.constants import RiskLevels, Roles
from ...insights.context_builder import ContextBuilder
from ..state import AppState
from .analytics import AnalyticsService


class InsightService:
    def __init__(self, state: AppState, analytics: AnalyticsService) -> None:
        self.s, self.a = state, analytics

    def generate(self, scope: str, payload: dict, model: str | None, language: str) -> dict:
        key = self.s.resolve_model(model); label = self.s.models[key].label; sc = self.s.schema
        if scope == "executive":
            ctx = ContextBuilder.executive(label, self.a.dashboard(key), self.a.retention(key), self.s.explain.get(key, {}))
        elif scope == "customer":
            keys = [c for c in [sc.col(r) for r in (Roles.CUSTOMER_TYPE, Roles.AGE, Roles.OCCUPATION, Roles.PACKAGE, Roles.SEGMENT, Roles.CONTRACT,
                                                    Roles.MONETARY, Roles.DATA_USAGE, Roles.SATISFACTION, Roles.COMPLAINTS, Roles.FREQUENCY, Roles.TENURE)] if c]
            ctx = ContextBuilder.customer(label, payload, payload.get("customer", {}), keys)
        elif scope == "segment":
            seg = str(payload.get("segment"))
            prof = next((x for x in self.a.dashboard(key).get("segments", []) if str(x.get("segment")) == seg), {})
            drivers = self.s.explain.get(key, {}).get("segment_importance", {}).get(self.s.segment_column or "", {}).get(seg, [])
            ctx = ContextBuilder.segment(label, seg, prof, drivers, self.s.recommend(seg, RiskLevels.HIGH)["action"])
        elif scope == "group":
            from .scoring import ScoringService
            try:
                g = ScoringService(self.s).group(key, payload.get("job_id"), payload.get("ids"), payload.get("risk_level"))
            except FileNotFoundError:
                raise ValueError("Scored list not found; upload the file again.")
            ctx = ContextBuilder.group(label, g, self.s.rules.note)
        else:
            raise ValueError(f"unknown scope: {scope}")
        out = self.s.insights.generate(scope, ctx, language)
        return {"scope": scope, "model": key, "language": language, "llm": self.s.insights.status(), **out}
