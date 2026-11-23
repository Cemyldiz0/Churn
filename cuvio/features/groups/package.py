"""
Paket: paket tier sırası ve öneri motoru (next best offer) türevleri.
Tier sırası şemadaki ordered_values'tan gelir; yoksa kategori frekans
sırasına göre öğrenilir (fit) ve state'e yazılır.
"""
from __future__ import annotations

import pandas as pd

from ...core.schema import Roles
from ..base import FeatureGroup, FeatureSpec


class PackageFeatures(FeatureGroup):
    name = "package"

    def specs(self) -> list[FeatureSpec]:
        return [
            FeatureSpec("pkg_tier", [Roles.PACKAGE], self._pkg_tier, "numeric", "Paket büyüklük sırası"),
            FeatureSpec("nbo_tier", [Roles.NEXT_BEST_OFFER], self._nbo_tier, "action", "Önerilen paketin sırası"),
            FeatureSpec("nbo_tier_delta", [Roles.NEXT_BEST_OFFER, Roles.PACKAGE], self._nbo_delta, "action", "Öneri − mevcut"),
            FeatureSpec("nbo_is_upgrade", [Roles.NEXT_BEST_OFFER, Roles.PACKAGE], self._nbo_upgrade, "action", "Öneri yükseltme mi"),
        ]

    def fit(self, df: pd.DataFrame) -> "PackageFeatures":
        col = self.col(Roles.PACKAGE)
        if col and col in df:
            order = self.schema.ordered_values.get(col) or df[col].value_counts(ascending=True).index.astype(str).tolist()
            self.state["tier"] = {str(v): i for i, v in enumerate(order)}
            ranks = pd.Series(list(self.state["tier"].values()), dtype=float)
            self.state["tier_mean"], self.state["tier_std"] = float(ranks.mean()), float(ranks.std() or 1.0)
        return self

    def _rank(self, s: pd.Series) -> pd.Series:
        tier = self.state.get("tier", {})
        return s.astype(str).map(tier).fillna(-1).astype(int)

    def _pkg_tier(self, df, g): return self._rank(g.series(df, Roles.PACKAGE))
    def _nbo_tier(self, df, g): return self._rank(g.series(df, Roles.NEXT_BEST_OFFER))
    def _nbo_delta(self, df, g): return self._nbo_tier(df, g) - self._pkg_tier(df, g)
    def _nbo_upgrade(self, df, g): return (self._nbo_delta(df, g) > 0).astype(int)
