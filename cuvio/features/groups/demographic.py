"""Demografi: yaş grubu, müşteri tipi etiketi, meslek × tip."""
from __future__ import annotations

import pandas as pd

from ...core.constants import Derived, FeatureKinds, Labels, Roles
from ..base import FeatureGroup, FeatureSpec


class DemographicFeatures(FeatureGroup):
    name = "demographic"

    def specs(self) -> list[FeatureSpec]:
        return [
            FeatureSpec(Derived.AGE_GROUP, [Roles.AGE], self._age_group, FeatureKinds.CATEGORICAL, "Yaş aralığı", dimension=True),
            FeatureSpec(Derived.CUSTOMER_TYPE_LABEL, [Roles.CUSTOMER_TYPE], self._type_label, FeatureKinds.ACTION,
                        "Müşteri tipi etiketi (raporlama)", dimension=True),
            FeatureSpec(Derived.OCC_X_TYPE, [Roles.OCCUPATION, Roles.CUSTOMER_TYPE], self._occ_x_type, FeatureKinds.CATEGORICAL, "Meslek × müşteri tipi"),
        ]

    def fit(self, df: pd.DataFrame) -> "DemographicFeatures":
        self.state["age_bins"] = list(self.settings.age_bins)       # canlı tahminde de eğitimdeki aralıklar kullanılsın
        return self

    def _age_group(self, df: pd.DataFrame, g: FeatureGroup) -> pd.Series:
        bins = self.state.get("age_bins") or list(self.settings.age_bins)
        return pd.cut(g.series(df, Roles.AGE), bins=bins, labels=list(Labels.AGE_GROUPS)).astype(str)

    @staticmethod
    def _type_label(df: pd.DataFrame, g: FeatureGroup) -> pd.Series:
        col = g.col(Roles.CUSTOMER_TYPE)
        lm = g.schema.label_maps.get(col)
        s = g.series(df, Roles.CUSTOMER_TYPE)
        return s.astype(str).map(lm).fillna(s.astype(str)) if lm else s.astype(str)

    @staticmethod
    def _occ_x_type(df: pd.DataFrame, g: FeatureGroup) -> pd.Series:
        return g.series(df, Roles.OCCUPATION).astype(str) + "_" + DemographicFeatures._type_label(df, g)
