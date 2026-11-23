"""RFM / zaman: tek seferlik müşteri, son alımdan geçen süre, alım hızı, kıdem, kayıt ayı."""
from __future__ import annotations

import pandas as pd

from ...core.schema import Roles
from ..base import FeatureGroup, FeatureSpec


class RFMFeatures(FeatureGroup):
    name = "rfm"

    def specs(self) -> list[FeatureSpec]:
        return [
            FeatureSpec("is_one_time", [Roles.FREQUENCY], lambda df, g: (g.series(df, Roles.FREQUENCY) == 0).astype(int), "binary", "Tekrar alım yok"),
            FeatureSpec("days_since_last", [Roles.TENURE, Roles.RECENCY], lambda df, g: g.series(df, Roles.TENURE) - g.series(df, Roles.RECENCY), "numeric", "T − recency"),
            FeatureSpec("purchase_rate", [Roles.FREQUENCY, Roles.TENURE], lambda df, g: g.series(df, Roles.FREQUENCY) / (g.series(df, Roles.TENURE) + 1), "numeric", "Birim zamanda alım"),
            FeatureSpec("signup_month", [Roles.SIGNUP_DATE], lambda df, g: pd.to_datetime(g.series(df, Roles.SIGNUP_DATE)).dt.month.fillna(0).astype(int), "numeric", "Kayıt ayı"),
        ] + ([] if self.col(Roles.TENURE) else [
            # jenerik türev: veri setinde hazır kıdem kolonu yoksa kayıt tarihinden hesaplanır
            FeatureSpec("tenure_days", [Roles.SIGNUP_DATE], self._tenure_days, "numeric", "Kayıt tarihinden bu yana gün"),
        ])

    def fit(self, df: pd.DataFrame) -> "RFMFeatures":
        col = self.col(Roles.SIGNUP_DATE)
        if col and col in df:
            self.state["ref_date"] = str(pd.to_datetime(df[col], errors="coerce").max().date())
        return self

    def _tenure_days(self, df, g):
        ref = pd.Timestamp(self.state.get("ref_date") or pd.Timestamp.today().date())
        return (ref - pd.to_datetime(g.series(df, Roles.SIGNUP_DATE), errors="coerce")).dt.days.clip(lower=0).fillna(0).astype(int)
