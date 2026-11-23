"""
DataCleaner – şemaya göre jenerik temizlik. fit/transform ayrımı:
  fit(df)        : eğitim verisinden öğrenir (sızıntı tespiti, ordinal eşlemeler, ID kontrolü)
  transform(df)  : öğrenilenleri uygular (canlı tahminde de aynı yol)
  save/load      : öğrenilen durumu JSON olarak saklar; servis tarafı yükler
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from ..core.config import Settings
from ..core.helpers import JsonIO, StatsHelper, TextHelper
from ..core.schema import DatasetSchema


@dataclass
class CleanReport:
    rows_in: int = 0
    rows_out: int = 0
    dropped_columns: dict[str, str] = field(default_factory=dict)      # kolon -> neden
    leakage_detected: dict[str, float] = field(default_factory=dict)   # kolon -> ölçü
    ordinal_maps: dict[str, list[float]] = field(default_factory=dict)  # kolon -> seviyeler
    id_check: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return self.__dict__


class DataCleaner:
    def __init__(self, schema: DatasetSchema, settings: Settings | None = None) -> None:
        self.schema = schema
        self.settings = settings or Settings()
        self.report = CleanReport()
        self._fitted = False

    # ── fit ────────────────────────────────────────────────────────────────
    def fit(self, df: pd.DataFrame) -> "DataCleaner":
        s, y = self.schema, self._target(df)
        self.report = CleanReport(rows_in=len(df))

        # 1) bilinen sızıntı ve kullanıcı kararı kolonları
        for c in s.leakage_columns:
            if c in df: self.report.dropped_columns[c] = "schema: leakage"
        for c in s.drop_columns:
            if c in df: self.report.dropped_columns[c] = "schema: drop"

        # 2) otomatik sızıntı tespiti (hedefle neredeyse birebir örtüşen kolonlar)
        if s.auto_detect and y is not None:
            for c in df.columns:
                if c == s.target or c in self.report.dropped_columns:
                    continue
                measure = self._leakage_measure(df[c], y)
                if measure is not None and measure >= self.settings.leakage_agreement_threshold:
                    self.report.leakage_detected[c] = round(measure, 4)
                    self.report.dropped_columns[c] = f"auto: leakage ({measure:.3f})"

        # 3) ID kolonu: anahtar olarak güvenilir mi?
        if s.id_column and s.id_column in df:
            self.report.id_check = self._check_id(df, s.id_column)
            if not self.report.id_check["keep"]:
                self.report.dropped_columns[s.id_column] = "id not usable as key"

        # 4) ordinal eşlemeler: elle belirtilen + otomatik tespit (eşit aralıklı z-score seviyeleri)
        candidates = set(s.ordinal_recode)
        if s.auto_detect:
            for c in df.select_dtypes("float").columns:
                # monetary ve data_usage sürekli ölçülerdir; az seviyeli görünseler bile ordinal yapılmaz
                if c == s.target or c in self.report.dropped_columns or c in (s.col("monetary"), s.col("data_usage")):
                    continue
                lv = StatsHelper.equally_spaced_levels(df[c], self.settings.ordinal_min_levels,
                                                       self.settings.ordinal_max_levels, self.settings.ordinal_spacing_tolerance)
                if lv: candidates.add(c)
        for c in sorted(candidates):
            if c in df:
                self.report.ordinal_maps[c] = [float(v) for v in np.sort(df[c].dropna().unique())]

        self._fitted = True
        return self

    # ── transform ──────────────────────────────────────────────────────────
    def transform(self, df: pd.DataFrame, already_clean: bool = False) -> pd.DataFrame:
        """
        already_clean=False : ham veri (toplu yükleme) -> tam temizlik
        already_clean=True  : API formundan gelen, zaten temiz uzaydaki satır
                              (ordinal seviyeler tamsayı, ikili alanlar 0/1) -> sadece kolon atma + tarih
        """
        self._require_fit()
        s, out = self.schema, df.copy()

        out = out.drop(columns=[c for c in self.report.dropped_columns if c in out])

        for c in s.date_columns:
            if c in out: out[c] = pd.to_datetime(out[c], errors="coerce")

        for c in s.numeric_text:
            if c in out:
                out[c] = pd.to_numeric(out[c].astype(str).str.replace(",", ".", regex=False).str.strip(), errors="coerce")                     if out[c].dtype == object else out[c]

        if not already_clean:
            for c, pos in s.binary_text.items():
                if c in out and out[c].dtype == object:
                    out[c] = (out[c].astype(str).str.strip() == pos).astype(int)
            for c, sep in s.text_shorten.items():
                if c in out and out[c].dtype == object:
                    out[c] = TextHelper.shorten(out[c], sep)
            for c, levels in self.report.ordinal_maps.items():
                if c in out:
                    out[c] = self._to_level(out[c], levels)
        else:
            for c in self.report.ordinal_maps:
                if c in out: out[c] = out[c].astype(int)

        if s.target in out:
            out[s.target] = (out[s.target] == s.positive_label).astype(int)

        self.report.rows_out = len(out)
        return out

    def fit_transform(self, df: pd.DataFrame) -> pd.DataFrame:
        return self.fit(df).transform(df)

    # ── kalıcılık ──────────────────────────────────────────────────────────
    def save(self, path: Path | str) -> Path:
        return JsonIO.write({"schema": self.schema.__dict__, "report": self.report.to_dict()}, path)

    @classmethod
    def load(cls, path: Path | str, settings: Settings | None = None) -> "DataCleaner":
        blob = JsonIO.read(path)
        obj = cls(DatasetSchema(**blob["schema"]), settings)
        obj.report = CleanReport(**blob["report"])
        obj._fitted = True
        return obj

    # ── yardımcılar ────────────────────────────────────────────────────────
    def _target(self, df: pd.DataFrame) -> pd.Series | None:
        if self.schema.target not in df:
            return None
        return (df[self.schema.target] == self.schema.positive_label).astype(int)

    def _leakage_measure(self, x: pd.Series, y: pd.Series) -> float | None:
        if pd.api.types.is_numeric_dtype(x):
            if x.nunique() < 2:
                return None
            if StatsHelper.is_probability_like(x):
                a = StatsHelper.agreement_with_target(x, y)
                return max(a, 1 - a)          # ters yönde örtüşen (1 - p) kolonları da yakala
            return abs(StatsHelper.point_biserial(x, y))
        if x.dtype == object and x.nunique() <= self.settings.categorical_max_unique:
            return StatsHelper.cramers_v(x, y)
        return None

    def _check_id(self, df: pd.DataFrame, id_col: str) -> dict:
        n_unique = int(df[id_col].nunique())
        unique_ratio = n_unique / len(df)
        info = {"column": id_col, "n_unique": n_unique, "unique_ratio": round(unique_ratio, 4), "keep": True}
        if unique_ratio < 0.999:
            # mükerrer ID'ler aynı müşteri mi? statik görünen kolonlar tutarlı mı?
            static = [c for c in df.columns if c != id_col and df[c].dtype == object][:5]
            dup = df[df[id_col].duplicated(keep=False)]
            if static and len(dup):
                consistency = float((dup.groupby(id_col)[static].nunique() == 1).mean().mean())
                info["duplicate_consistency"] = round(consistency, 3)
                info["keep"] = False          # anahtar olarak kullanılamaz; satırlar bağımsız kabul edilir
                self.report.warnings.append(
                    f"{id_col} tekil değil ({n_unique}/{len(df)}); mükerrer satırların statik alan tutarlılığı {consistency:.0%} -> ID atıldı")
            else:
                info["keep"] = False
        return info

    @staticmethod
    def _to_level(x: pd.Series, levels: list[float]) -> pd.Series:
        lv = np.asarray(levels, dtype=float)
        vals = pd.to_numeric(x, errors="coerce").to_numpy(dtype=float)
        idx = np.abs(np.nan_to_num(vals, nan=float(np.median(lv)))[:, None] - lv[None, :]).argmin(axis=1)
        return pd.Series(idx, index=x.index).astype(int)

    def _require_fit(self) -> None:
        if not self._fitted:
            raise RuntimeError("DataCleaner.fit() çağrılmadı")
