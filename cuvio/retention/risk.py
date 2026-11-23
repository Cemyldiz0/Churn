"""RiskBander – olasılığı High / Medium / Low bandına çevirir."""
from __future__ import annotations

import numpy as np

from ..core.config import Settings


class RiskBander:
    LEVELS = ("High", "Medium", "Low")

    def __init__(self, settings: Settings | None = None) -> None:
        s = settings or Settings()
        self.high, self.medium = s.risk_high, s.risk_medium

    def level(self, p: float) -> str:
        return "High" if p >= self.high else "Medium" if p >= self.medium else "Low"

    def levels(self, p: np.ndarray) -> list[str]:
        return [self.level(float(x)) for x in p]
