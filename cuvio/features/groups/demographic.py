"""Demografi: yaş grubu, müşteri tipi etiketi, meslek × tip."""
from __future__ import annotations

import pandas as pd

from ...core.schema import Roles
from ..base import FeatureGroup, FeatureSpec

AGE_BINS = [0, 25, 35, 45, 55, 200]
AGE_LABELS = ["<=25", "26-35", "36-45", "46-55", "56+"]


class DemographicFeatures(FeatureGroup):
    name = "demographic"

    def specs(self) -> list[FeatureSpec]:
        return [
            FeatureSpec("age_group", [Roles.AGE], self._age_group, "categorical", "Yaş aralığı"),
            FeatureSpec("customer_type_label", [Roles.CUSTOMER_TYPE], self._type_label, "action", "Bireysel/Kurumsal etiketi (raporlama)"),
            FeatureSpec("occ_x_type", [Roles.OCCUPATION, Roles.CUSTOMER_TYPE], self._occ_x_type, "categorical", "Meslek × müşteri tipi"),
        ]

    @staticmethod
    def _age_group(df: pd.DataFrame, g: FeatureGroup) -> pd.Series:
        return pd.cut(g.series(df, Roles.AGE), bins=AGE_BINS, labels=AGE_LABELS).astype(str)

    @staticmethod
    def _type_label(df: pd.DataFrame, g: FeatureGroup) -> pd.Series:
        col = g.col(Roles.CUSTOMER_TYPE)
        lm = g.schema.label_maps.get(col)
        s = g.series(df, Roles.CUSTOMER_TYPE)
        return s.astype(str).map(lm).fillna(s.astype(str)) if lm else s.astype(str)

    @staticmethod
    def _occ_x_type(df: pd.DataFrame, g: FeatureGroup) -> pd.Series:
        return g.series(df, Roles.OCCUPATION).astype(str) + "_" + DemographicFeatures._type_label(df, g)
