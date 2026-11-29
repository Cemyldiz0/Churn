"""
Jenerik oranlar: kavramları mevcut olan HER veri setine uygulanır (telco'ya özgü değil).
  spend_per_tenure : toplam harcama / kıdem  -> dönem başına ortalama harcama
  spend_trend      : güncel dönem harcaması − geçmiş ortalama  -> harcama artıyor mu, düşüyor mu
"""
from __future__ import annotations

from ...core.constants import Derived, FeatureKinds, Roles
from ..base import FeatureGroup, FeatureSpec


class RatioFeatures(FeatureGroup):
    name = "ratios"

    def specs(self) -> list[FeatureSpec]:
        return [
            FeatureSpec(Derived.SPEND_PER_TENURE, [Roles.TOTAL_SPEND, Roles.TENURE], self._per_tenure, FeatureKinds.NUMERIC, "Toplam harcama / kıdem"),
            FeatureSpec(Derived.SPEND_TREND, [Roles.MONETARY, Roles.TOTAL_SPEND, Roles.TENURE], self._trend, FeatureKinds.NUMERIC, "Güncel harcama − geçmiş ortalama"),
        ]

    @staticmethod
    def _per_tenure(df, g):
        return (g.series(df, Roles.TOTAL_SPEND).astype(float) / (g.series(df, Roles.TENURE).astype(float) + 1)).fillna(0.0)

    @staticmethod
    def _trend(df, g):
        return (g.series(df, Roles.MONETARY).astype(float) - RatioFeatures._per_tenure(df, g)).fillna(0.0)
