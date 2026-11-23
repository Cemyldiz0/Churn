"""ThresholdOptimizer – FP/FN maliyetiyle toplam maliyeti en küçükleyen karar eşiği."""
from __future__ import annotations

import numpy as np


class ThresholdOptimizer:
    def __init__(self, grid_start: float = 0.05, grid_stop: float = 0.95, step: float = 0.01) -> None:
        self.grid = np.round(np.arange(grid_start, grid_stop + 1e-9, step), 2)

    def optimize(self, y: np.ndarray, p: np.ndarray, fp_cost: float, fn_cost: float, current: float = 0.5) -> dict:
        curve = []
        for t in self.grid:
            pred = p >= t
            fp, fn, tp = int((pred & (y == 0)).sum()), int((~pred & (y == 1)).sum()), int((pred & (y == 1)).sum())
            curve.append({"threshold": float(t), "fp": fp, "fn": fn, "tp": tp, "flagged": int(pred.sum()),
                          "cost": fp * fp_cost + fn * fn_cost,
                          "precision": tp / max(1, int(pred.sum())), "recall": tp / max(1, int(y.sum()))})
        best = min(curve, key=lambda c: c["cost"])
        cur = min(curve, key=lambda c: abs(c["threshold"] - current))
        return {"fp_cost": fp_cost, "fn_cost": fn_cost, "n": int(len(y)), "best": best, "current": cur,
                "savings_vs_current": cur["cost"] - best["cost"], "curve": curve[::2]}
