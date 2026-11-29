"""
Hizmet sürtünmesi: şikayet + çağrı merkezi − memnuniyet.
Üç rolün hepsi şart değil: mevcut olanlar z-score'lanıp toplanır (eksik olan 0 sayılır).
"""
from __future__ import annotations

import pandas as pd

from ...core.constants import Derived, FeatureKinds, Roles
from ..base import FeatureGroup, FeatureSpec


class FrictionFeatures(FeatureGroup):
    name = "friction"
    SIGNS = {Roles.COMPLAINTS: +1, Roles.CS_CALLS: +1, Roles.SATISFACTION: -1}

    def specs(self) -> list[FeatureSpec]:
        # friction_score için "requires" boş: en az bir bileşen varsa üretilir (transform içinde kontrol)
        return [
            FeatureSpec(Derived.FRICTION_SCORE, [], self._friction, FeatureKinds.NUMERIC, "z(şikayet) + z(çağrı) − z(memnuniyet)"),
            FeatureSpec(Derived.LOW_SATISFACTION, [Roles.SATISFACTION], self._low_sat, FeatureKinds.BINARY, "Memnuniyet alt %25'te"),
        ]

    def fit(self, df: pd.DataFrame) -> "FrictionFeatures":
        comps = {}
        for role in self.SIGNS:
            col = self.col(role)
            if col and col in df:
                s = df[col].astype(float)
                comps[role] = {"mean": float(s.mean()), "std": float(s.std() or 1.0)}
        self.state["components"] = comps
        sat = self.col(Roles.SATISFACTION)
        if sat and sat in df:
            self.state["sat_q25"] = float(df[sat].astype(float).quantile(0.25))
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        if not self.state.get("components"):
            self.produced, self.skipped = [], {Derived.FRICTION_SCORE: ["|".join(self.SIGNS)]}
            return df.copy()
        return super().transform(df)

    def _friction(self, df, g):
        total = pd.Series(0.0, index=df.index)
        for role, st in self.state["components"].items():
            total += self.SIGNS[role] * (g.series(df, role).astype(float) - st["mean"]) / st["std"]
        return total

    def _low_sat(self, df, g):
        return (g.series(df, Roles.SATISFACTION).astype(float) <= self.state.get("sat_q25", 0)).astype(int)
