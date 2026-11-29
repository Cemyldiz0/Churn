"""
DataProfiler – jenerik EDA. Her kolon tipine uygun test + etki büyüklüğü +
mutual information; Bonferroni düzeltmesi; çoklu bağlantı listesi.
Çıktı: ProfileResult (dict'ler + DataFrame) ve Markdown rapor.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_selection import mutual_info_classif

from ..core.config import Settings
from ..core.helpers import StatsHelper
from ..schemas import DatasetSchema


@dataclass
class ProfileResult:
    overview: dict = field(default_factory=dict)
    feature_tests: pd.DataFrame = field(default_factory=pd.DataFrame)
    multicollinearity: list[tuple[str, str, float]] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"overview": self.overview, "feature_tests": self.feature_tests.to_dict(orient="records"),
                "multicollinearity": self.multicollinearity}

    def strong_features(self, min_effect: float = 0.1) -> list[str]:
        if self.feature_tests.empty:
            return []
        return self.feature_tests.loc[self.feature_tests["effect"] >= min_effect, "feature"].tolist()


class DataProfiler:
    NUMERIC_MIN_UNIQUE = 11

    def __init__(self, schema: DatasetSchema, settings: Settings | None = None, exclude: list[str] | None = None) -> None:
        self.schema = schema
        self.settings = settings or Settings()
        self.exclude = set(exclude or []) | set(schema.date_columns)

    def run(self, df: pd.DataFrame) -> ProfileResult:
        y = df[self.schema.target].astype(int)
        feats = [c for c in df.columns if c != self.schema.target and c not in self.exclude]
        res = ProfileResult(overview=self._overview(df, y))
        if not feats:
            return res
        mi = self._mutual_info(df[feats], y)
        rows = []
        for c in feats:
            is_cat = self._is_categorical(df[c])
            r = self._test_categorical(df[c], y) if is_cat else self._test_numeric(df[c], y)
            rows.append({"feature": c, "type": "categorical" if is_cat else "numeric",
                         "n_unique": int(df[c].nunique()), "mutual_info": float(mi[c]),
                         "role": self.schema.role_of(c), **r})
        ft = pd.DataFrame(rows)
        ft["significant_bonferroni"] = ft["p_value"] < (0.05 / len(ft))
        res.feature_tests = ft.sort_values("mutual_info", ascending=False).reset_index(drop=True)
        res.multicollinearity = StatsHelper.high_correlation_pairs(df.drop(columns=[self.schema.target]), 0.8)
        return res

    # ── parçalar ───────────────────────────────────────────────────────────
    def _overview(self, df: pd.DataFrame, y: pd.Series) -> dict:
        ov = {"rows": int(len(df)), "columns": int(df.shape[1]), "missing_cells": int(df.isna().sum().sum()),
              "positive_rate": float(y.mean()), "balanced": bool(0.35 <= y.mean() <= 0.65)}
        for c in self.schema.date_columns:
            if c in df and pd.api.types.is_datetime64_any_dtype(df[c]):
                ov[f"{c}_range"] = [str(df[c].min().date()), str(df[c].max().date())]
        return ov

    def _is_categorical(self, x: pd.Series) -> bool:
        return x.dtype == object or str(x.dtype) == "category" or x.nunique() < self.NUMERIC_MIN_UNIQUE

    def _mutual_info(self, X: pd.DataFrame, y: pd.Series) -> pd.Series:
        enc = X.copy(); discrete = []
        for c in enc.columns:
            if self._is_categorical(enc[c]):
                enc[c] = enc[c].astype("category").cat.codes; discrete.append(True)
            else:
                enc[c] = enc[c].astype(float).fillna(enc[c].astype(float).median()); discrete.append(False)
        mi = mutual_info_classif(enc, y, discrete_features=np.array(discrete), random_state=self.settings.random_state)
        return pd.Series(mi, index=X.columns)

    @staticmethod
    def _test_numeric(x: pd.Series, y: pd.Series) -> dict:
        _, p, rb = StatsHelper.mann_whitney(x, y)
        return {"test": "Mann-Whitney U", "p_value": p, "effect": rb, "effect_name": "rank-biserial |r|",
                "corr": StatsHelper.point_biserial(x, y),
                "mean_pos": float(x[y == 1].mean()), "mean_neg": float(x[y == 0].mean())}

    @staticmethod
    def _test_categorical(x: pd.Series, y: pd.Series) -> dict:
        _, p = StatsHelper.chi_square(x, y)
        rates = y.groupby(x, observed=True).mean()
        return {"test": "Chi-square", "p_value": p, "effect": StatsHelper.cramers_v(x, y), "effect_name": "Cramér's V",
                "corr": None, "rate_min": float(rates.min()), "rate_max": float(rates.max()),
                "n_categories": int(len(rates))}

    # ── rapor ──────────────────────────────────────────────────────────────
    def to_markdown(self, res: ProfileResult, path: Path | str) -> Path:
        ov, ft = res.overview, res.feature_tests
        lines = [f"# EDA Raporu – {self.schema.name}", "",
                 f"- Satır: {ov['rows']} · Kolon: {ov['columns']} · Eksik hücre: {ov['missing_cells']}",
                 f"- Pozitif oran ({self.schema.target}): {ov['positive_rate']:.1%} · Dengeli: {ov['balanced']}", ""]
        for k, v in ov.items():
            if k.endswith("_range"): lines.append(f"- {k}: {v[0]} → {v[1]}")
        strong = res.strong_features()
        lines += ["", f"## Etki ≥ 0.1 olan özellikler ({len(strong)})", "", ", ".join(f"`{c}`" for c in strong) or "yok", "",
                  "## Özellik testleri (mutual information'a göre)", "",
                  "| # | Özellik | Rol | Tip | Test | p | Bonf. | Etki | MI |", "|---|---|---|---|---|---|---|---|---|"]
        for i, r in ft.iterrows():
            lines.append(f"| {i+1} | `{r['feature']}` | {r['role'] or ''} | {r['type']} | {r['test']} | {r['p_value']:.1e} | "
                         f"{'✓' if r['significant_bonferroni'] else '–'} | {r['effect']:.3f} | {r['mutual_info']:.4f} |")
        lines += ["", "## Çoklu bağlantı (|r| > 0.8)", ""] + [f"- `{a}` ~ `{b}`: {v:.2f}" for a, b, v in res.multicollinearity] or ["- yok"]
        path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines), encoding="utf-8")
        return path
