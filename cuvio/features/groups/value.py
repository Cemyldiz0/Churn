"""
Tahmini müşteri değeri – veri setinde hazır bir CLV skoru / değer segmenti YOKSA devreye girer.

Böylece CLV kolonu olmayan veri setlerinde de (ör. IBM Telco) değer ekranları, segment kırılımları ve
retention matrisi çalışır:
  est_value       : harcama düzeyi (toplam harcama varsa o, yoksa dönemlik harcama)
  est_value_tier  : est_value'nun çeyrek dilimi ("Low value" … "Top value"); sınırlar eğitim verisinden öğrenilir

Bu bir CLV MODELİ değildir (gelecek değeri tahmin etmez); geçmiş harcamaya dayalı bir sıralamadır ve
arayüzde "estimated" olarak etiketlenir. İkisi de aksiyon kolonudur: modele girmez (zaten modeldeki
harcama kolonlarının fonksiyonudur), yalnızca raporlama ve retention ekranları kullanır.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ...core.constants import Derived, FeatureKinds, Roles, ValueTiers
from ...schemas import DatasetSchema
from ..base import FeatureGroup, FeatureSpec


class ValueFeatures(FeatureGroup):
    name = "value"
    SOURCES = (Roles.TOTAL_SPEND, Roles.MONETARY)        # öncelik sırası
    QUANTILES = (0.25, 0.50, 0.75)

    def _source(self) -> str | None:
        if self.col(Roles.CLV_SCORE) or self.col(Roles.SEGMENT):
            return None                                   # veri seti kendi değer bilgisini getirmiş
        return next((r for r in self.SOURCES if self.col(r)), None)

    def specs(self) -> list[FeatureSpec]:
        role = self._source()
        if role is None:
            return []
        return [
            FeatureSpec(Derived.EST_VALUE, [role], self._value, FeatureKinds.ACTION, "Harcamaya dayalı tahmini müşteri değeri"),
            FeatureSpec(Derived.EST_VALUE_TIER, [role], self._tier, FeatureKinds.ACTION, "Tahmini değerin çeyrek dilimi", dimension=True),
        ]

    def fit(self, df: pd.DataFrame) -> "ValueFeatures":
        role = self._source()
        if role and self.col(role) in df:
            v = pd.to_numeric(df[self.col(role)], errors="coerce").dropna()
            self.state["source_role"] = role
            self.state["edges"] = sorted({float(q) for q in np.quantile(v, self.QUANTILES)}) if len(v) else []
        return self

    def _value(self, df, g) -> pd.Series:
        return pd.to_numeric(g.series(df, self._source()), errors="coerce").fillna(0.0).astype(float)

    def _tier(self, df, g) -> pd.Series:
        edges = self.state.get("edges", [])
        labels = np.array(self.tier_labels(len(edges) + 1))
        idx = np.searchsorted(np.asarray(edges, dtype=float), self._value(df, g).to_numpy(), side="right")
        return pd.Series(labels[idx], index=df.index)

    @staticmethod
    def tier_labels(n: int) -> list[str]:
        """n dilim için etiketler; çeyrek sınırları çakışırsa (az farklı değer) aradakiler atlanır."""
        full = ValueTiers.EST_LABELS
        if n >= len(full):
            return list(full)
        pick = np.linspace(0, len(full) - 1, n).round().astype(int) if n > 1 else [len(full) - 1]
        return [full[i] for i in pick]

    # ── çözümleme: "değer" ve "segment" kolonu hangisi? ────────────────────
    @staticmethod
    def value_column(schema: DatasetSchema, df: pd.DataFrame) -> str | None:
        """Veri setinin kendi CLV skoru, yoksa tahmini değer; ikisi de yoksa None."""
        for c in (schema.col(Roles.CLV_SCORE), Derived.EST_VALUE):
            if c and c in df:
                return c
        return None

    @staticmethod
    def segment_column(schema: DatasetSchema, df: pd.DataFrame) -> str | None:
        """Veri setinin kendi değer segmenti, yoksa tahmini değer dilimi; ikisi de yoksa None."""
        for c in (schema.col(Roles.SEGMENT), Derived.EST_VALUE_TIER):
            if c and c in df:
                return c
        return None

    @classmethod
    def segment_order(cls, schema: DatasetSchema, df: pd.DataFrame) -> list[str] | None:
        """Segmentlerin küçükten büyüğe sırası: şemada verilmişse o, tahmini dilimse etiket sırası, yoksa ortalama değere göre."""
        seg = cls.segment_column(schema, df)
        if seg is None:
            return None
        if schema.ordered_values.get(seg):
            return [str(v) for v in schema.ordered_values[seg]]
        if seg == Derived.EST_VALUE_TIER:
            return list(ValueTiers.EST_LABELS)
        val = cls.value_column(schema, df)
        if val is None:
            return None
        return df.groupby(df[seg].astype(str), observed=True)[val].mean().sort_values().index.tolist()
