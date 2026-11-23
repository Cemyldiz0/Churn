"""
Özellik grubu altyapısı.

Her grup bir FeatureGroup alt sınıfıdır ve FeatureSpec listesi tanımlar:
  FeatureSpec(name, requires=[roller], fn, kind)
Grup çalışırken her spec için gerekli roller şemada var mı diye bakar;
yoksa o özellik ÜRETİLMEZ ve atlananlar raporlanır. Böylece kolonları eksik
bir veri setinde pipeline bozulmaz, elindekiyle en iyisini yapar.

fit(df) ile grup, canlı tahminde de kullanılacak sabitleri (ortalama, std,
tier sıralaması...) öğrenir ve state sözlüğünde saklar.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Callable

import pandas as pd

from ..core.schema import DatasetSchema


@dataclass
class FeatureSpec:
    name: str
    requires: list[str]                       # anlamsal roller (Roles.*)
    fn: Callable[[pd.DataFrame, "FeatureGroup"], pd.Series]
    kind: str = "numeric"                     # numeric | categorical | binary | action
    description: str = ""


class FeatureGroup(ABC):
    name: str = "group"

    def __init__(self, schema: DatasetSchema) -> None:
        self.schema = schema
        self.state: dict = {}
        self.produced: list[str] = []
        self.skipped: dict[str, list[str]] = {}

    @abstractmethod
    def specs(self) -> list[FeatureSpec]: ...

    def fit(self, df: pd.DataFrame) -> "FeatureGroup":
        """Varsayılan: öğrenecek bir şey yok. Alt sınıflar sabitleri burada çıkarır."""
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        out = df.copy()
        self.produced, self.skipped = [], {}
        for spec in self.specs():
            missing = [r for r in spec.requires if not self.schema.col(r) or self.schema.col(r) not in out.columns]
            if missing:
                self.skipped[spec.name] = missing
                continue
            out[spec.name] = spec.fn(out, self)
            self.produced.append(spec.name)
        return out

    def kinds(self) -> dict[str, str]:
        return {s.name: s.kind for s in self.specs()}

    # kısayollar
    def col(self, role: str) -> str:
        return self.schema.col(role)

    def series(self, df: pd.DataFrame, role: str) -> pd.Series:
        return df[self.col(role)]
