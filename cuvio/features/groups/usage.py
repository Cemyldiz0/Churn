"""
Kullanım: ortalama üstü kullanım bayrağı, yoğun kullanıcı, paket boyutuna göre kullanım.
Eşikler eğitimde öğrenilir (ortalama, std) -> canlı tahminde aynı eşik.
"""
from __future__ import annotations

import pandas as pd

from ...core.constants import Derived, FeatureKinds, Roles
from ..base import FeatureGroup, FeatureSpec


class UsageFeatures(FeatureGroup):
    name = "usage"

    def specs(self) -> list[FeatureSpec]:
        return [
            FeatureSpec(Derived.DATA_USAGE_POS, [Roles.DATA_USAGE], self._pos, FeatureKinds.BINARY, "Kullanım ortalamanın üstünde"),
            FeatureSpec(Derived.HEAVY_USER, [Roles.DATA_USAGE], self._heavy, FeatureKinds.BINARY, "Kullanım > ortalama + 1 std"),
            FeatureSpec(Derived.USAGE_VS_PACKAGE, [Roles.DATA_USAGE, Roles.PACKAGE], self._vs_package, FeatureKinds.NUMERIC, "Kullanım z − paket tier z"),
        ]

    def fit(self, df: pd.DataFrame) -> "UsageFeatures":
        col = self.col(Roles.DATA_USAGE)
        if col and col in df:
            s = df[col].astype(float)
            self.state.update({"mean": float(s.mean()), "std": float(s.std() or 1.0)})
        pkg = self.col(Roles.PACKAGE)
        if pkg and pkg in df:
            order = self.schema.ordered_values.get(pkg) or df[pkg].value_counts(ascending=True).index.astype(str).tolist()
            self.state["tier"] = {str(v): i for i, v in enumerate(order)}
            ranks = pd.Series(list(self.state["tier"].values()), dtype=float)
            self.state["tier_mean"], self.state["tier_std"] = float(ranks.mean()), float(ranks.std() or 1.0)
        return self

    def _z(self, df, g):
        return (g.series(df, Roles.DATA_USAGE).astype(float) - self.state["mean"]) / self.state["std"]

    def _pos(self, df, g): return (self._z(df, g) > 0).astype(int)
    def _heavy(self, df, g): return (self._z(df, g) > 1).astype(int)

    def _vs_package(self, df, g):
        tier = g.series(df, Roles.PACKAGE).astype(str).map(self.state.get("tier", {})).fillna(self.state.get("tier_mean", 0)).astype(float)
        tier_z = (tier - self.state.get("tier_mean", 0)) / self.state.get("tier_std", 1.0)
        return self._z(df, g) - tier_z
