"""
FeatureBuilder – grupları sırayla çalıştırır, kolon türlerini ve deney setlerini bilir.

fit(df) → her grubun sabitleri öğrenilir; transform(df) → türevler eklenir.
save/load ile durum JSON'a yazılır; servis tarafı aynı builder'ı yükler.

Deney setleri (jenerik):
  core          : hedef, tarih, aksiyon ve TÜREV (derived_columns) kolonlar hariç her şey
  with_derived  : core + derived_columns (ör. CLV bloğu)
  behavioral    : core − monetary rolü (parasal sinyal olmadan davranış)
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..core.config import Settings
from ..core.constants import Experiments, FeatureKinds, Roles
from ..core.helpers import JsonIO
from ..schemas import DatasetSchema
from .base import FeatureGroup
from .groups import DEFAULT_GROUPS


class FeatureBuilder:
    def __init__(self, schema: DatasetSchema, groups: list[type[FeatureGroup]] | None = None, settings: Settings | None = None) -> None:
        self.schema = schema
        self.groups: list[FeatureGroup] = [g(schema, settings) for g in (groups or DEFAULT_GROUPS)]
        self._fitted = False

    # ── fit / transform ────────────────────────────────────────────────────
    def fit(self, df: pd.DataFrame) -> "FeatureBuilder":
        cur = df
        for g in self.groups:
            g.fit(cur)
            cur = g.transform(cur)      # sonraki grup öncekinin ürettiklerini görebilsin
        self._fitted = True
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        if not self._fitted:
            raise RuntimeError("FeatureBuilder.fit() çağrılmadı")
        out = df
        for g in self.groups:
            out = g.transform(out)
        for c in self.categorical_columns(out):
            out[c] = out[c].astype("category")
        return out

    def fit_transform(self, df: pd.DataFrame) -> pd.DataFrame:
        return self.fit(df).transform(df)

    # ── kolon sınıfları ────────────────────────────────────────────────────
    def kinds(self) -> dict[str, str]:
        k = {}
        for g in self.groups:
            k.update(g.kinds())
        return k

    def produced(self) -> list[str]:
        return [c for g in self.groups for c in g.produced]

    def skipped(self) -> dict[str, list[str]]:
        return {f"{g.name}.{n}": req for g in self.groups for n, req in g.skipped.items()}

    def action_columns(self) -> list[str]:
        cols = [n for n, k in self.kinds().items() if k == FeatureKinds.ACTION]
        nbo = self.schema.col(Roles.NEXT_BEST_OFFER)
        return cols + ([nbo] if nbo else [])

    def dictionary(self) -> list[dict]:
        """Özellik sözlüğü: her türev için grup, ad, tür, gereken kavramlar, açıklama ve bu veri setinde üretilip üretilmediği."""
        produced = set(self.produced())
        return [{"group": g.name, "feature": s.name, "kind": s.kind, "requires": list(s.requires), "description": s.description,
                 "produced": s.name in produced} for g in self.groups for s in g.specs()]

    def dimension_columns(self, df: pd.DataFrame) -> list[str]:
        """Raporlarda kırılım boyutu olabilecek türev kolonlar (yaş grubu, müşteri tipi, tahmini değer dilimi ...)."""
        return [c for g in self.groups for c in g.dimensions() if c in df]

    def non_feature_columns(self) -> list[str]:
        return [self.schema.target] + self.schema.date_columns + ([self.schema.id_column] if self.schema.id_column else [])

    def categorical_columns(self, df: pd.DataFrame) -> list[str]:
        produced_cat = [n for n, k in self.kinds().items() if k == FeatureKinds.CATEGORICAL and n in df]
        raw_cat = [c for c in self.schema.categorical if c in df]
        obj = [c for c in df.columns if df[c].dtype == object and c not in self.non_feature_columns() and c not in self.action_columns()]
        return sorted(set(produced_cat + raw_cat + obj))

    def feature_columns(self, df: pd.DataFrame, experiment: str = Experiments.CORE) -> list[str]:
        excluded = set(self.non_feature_columns()) | set(self.action_columns())
        if experiment in (Experiments.CORE, Experiments.BEHAVIORAL):
            excluded |= set(self.schema.derived_columns)
        if experiment == Experiments.BEHAVIORAL:
            excluded |= set(self.schema.suspect_columns)
            if self.schema.col(Roles.MONETARY):
                excluded.add(self.schema.col(Roles.MONETARY))
        return [c for c in df.columns if c not in excluded]

    # ── kalıcılık ──────────────────────────────────────────────────────────
    def save(self, path: Path | str) -> Path:
        return JsonIO.write({"schema": self.schema.__dict__,
                             "groups": {g.name: g.state for g in self.groups}}, path)

    @classmethod
    def load(cls, path: Path | str, groups: list[type[FeatureGroup]] | None = None, settings: Settings | None = None) -> "FeatureBuilder":
        blob = JsonIO.read(path)
        obj = cls(DatasetSchema(**blob["schema"]), groups, settings)
        for g in obj.groups:
            g.state = blob["groups"].get(g.name, {})
        obj._fitted = True
        return obj
