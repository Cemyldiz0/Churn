"""RetentionMatrix – segment × risk hücreleri için beklenen kurtarılan müşteri ve değer."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..core.constants import ValueTiers
from .risk import RiskBander
from .rules import RetentionRules


class RetentionMatrix:
    def __init__(self, rules: RetentionRules, bander: RiskBander) -> None:
        self.rules, self.bander = rules, bander

    def build(self, df: pd.DataFrame, proba: np.ndarray, segment_col: str | None, value_col: str | None,
              upgrade_col: str | None = None, segment_order: list[str] | None = None) -> list[dict]:
        """segment_col yoksa tek satır grubu ("All customers") oluşur ve yalnızca risk seviyesine göre aksiyon önerilir."""
        has_segment = bool(segment_col and segment_col in df)
        d = df.assign(_p=proba, _level=self.bander.levels(proba))
        d["_seg"] = d[segment_col].astype(str) if has_segment else ValueTiers.ALL_CUSTOMERS
        agg = {"customers": ("_p", "size"), "avg_prob": ("_p", "mean")}
        if value_col and value_col in d: agg["avg_value"] = (value_col, "mean")
        if upgrade_col and upgrade_col in d: agg["upgrade_share"] = (upgrade_col, "mean")
        cell = d.groupby(["_seg", "_level"], observed=True).agg(**agg).reset_index()
        rows = []
        for _, r in cell.iterrows():
            rule = self.rules.recommend(r["_seg"] if has_segment else None, r["_level"], segment_order)
            n, p = int(r["customers"]), float(r["avg_prob"])
            saved = n * p * rule["expected_retention_uplift"]
            avg_value = float(r["avg_value"]) if "avg_value" in r else 1.0       # değer kolonu yoksa "kurtarılan müşteri" sayılır
            rows.append({"segment": r["_seg"], "tier": rule["matched_tier"], "risk_level": r["_level"], "customers": n, "avg_prob": p,
                         "avg_value": avg_value, "upgrade_share": float(r["upgrade_share"]) if "upgrade_share" in r else None,
                         "action": rule["action"], "priority": rule["priority"], "unit_cost": rule["cost"],
                         "expected_retention_uplift": rule["expected_retention_uplift"],
                         "expected_customers_saved": saved, "total_cost": n * rule["cost"], "value_saved": saved * avg_value})
        return sorted(rows, key=lambda x: -x["value_saved"])
