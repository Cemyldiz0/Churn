"""RiskBander – olasılığı High / Medium / Low bandına çevirir (sınırlar Settings'ten)."""
from __future__ import annotations

import numpy as np

from ..core.config import Settings
from ..core.constants import RiskLevels


class RiskBander:
    def __init__(self, settings: Settings | None = None) -> None:
        s = settings or Settings()
        self.high, self.medium = s.risk_high, s.risk_medium

    def level(self, p: float) -> str:
        return RiskLevels.HIGH if p >= self.high else RiskLevels.MEDIUM if p >= self.medium else RiskLevels.LOW

    def levels(self, p: np.ndarray) -> list[str]:
        return [self.level(float(x)) for x in p]
