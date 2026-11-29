"""İstatistik yardımcıları: etki büyüklükleri, bağımsızlık testleri, sızıntı ölçüleri."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


class StatsHelper:
    # ── Kategorik ↔ ikili hedef ────────────────────────────────────────────
    @staticmethod
    def chi_square(x: pd.Series, y: pd.Series) -> tuple[float, float]:
        """(ki-kare istatistiği, p-değeri)"""
        ct = pd.crosstab(x, y)
        if ct.shape[0] < 2 or ct.shape[1] < 2:
            return 0.0, 1.0
        chi2, p, _, _ = stats.chi2_contingency(ct)
        return float(chi2), float(p)

    @staticmethod
    def cramers_v(x: pd.Series, y: pd.Series) -> float:
        ct = pd.crosstab(x, y)
        if ct.shape[0] < 2 or ct.shape[1] < 2:
            return 0.0
        chi2, _, _, _ = stats.chi2_contingency(ct)
        n, k = ct.to_numpy().sum(), min(ct.shape) - 1
        return float(np.sqrt(chi2 / (n * k))) if k > 0 else 0.0

    # ── Sayısal ↔ ikili hedef ──────────────────────────────────────────────
    @staticmethod
    def mann_whitney(x: pd.Series, y: pd.Series) -> tuple[float, float, float]:
        """(U, p-değeri, rank-biserial |r|)"""
        a, b = x[y == 1].astype(float), x[y == 0].astype(float)
        if len(a) == 0 or len(b) == 0:
            return 0.0, 1.0, 0.0
        u, p = stats.mannwhitneyu(a, b, alternative="two-sided")
        rb = 1 - (2 * u) / (len(a) * len(b))
        return float(u), float(p), float(abs(rb))

    @staticmethod
    def point_biserial(x: pd.Series, y: pd.Series) -> float:
        if x.nunique() < 2:
            return 0.0
        r, _ = stats.pointbiserialr(y, x.astype(float))
        return float(0.0 if np.isnan(r) else r)

    # ── Sızıntı ölçüleri ───────────────────────────────────────────────────
    @staticmethod
    def agreement_with_target(x: pd.Series, y: pd.Series, threshold: float = 0.5) -> float:
        """Olasılık benzeri kolon için: (x > eşik) hedefle ne oranda aynı?"""
        return float(((x.astype(float) > threshold).astype(int) == y).mean())

    @staticmethod
    def is_probability_like(x: pd.Series) -> bool:
        v = x.dropna().astype(float)
        return bool(len(v) and v.min() >= 0 and v.max() <= 1 and v.nunique() > 2)

    # ── Standardize-ayrık tespiti ─────────────────────────────────────────
    @staticmethod
    def equally_spaced_levels(x: pd.Series, min_levels: int, max_levels: int, tol: float) -> list[float] | None:
        """Float kolon eşit aralıklı az sayıda seviyeden oluşuyorsa seviyeleri döndür, yoksa None."""
        if not pd.api.types.is_float_dtype(x):
            return None
        vals = np.sort(x.dropna().unique())
        if not (min_levels <= len(vals) <= max_levels):
            return None
        if np.allclose(vals, np.round(vals)):            # zaten tamsayı -> ordinal değil, sayım
            return None
        d = np.diff(vals)
        if d.mean() <= 0 or (np.abs(d - d.mean()).max() / d.mean()) > tol:
            return None
        return [float(v) for v in vals]

    # ── Fonksiyonel bağımlılık (kopya / türev kolonlar) ────────────────────
    @staticmethod
    def functional_dependencies(df: pd.DataFrame, max_unique: int = 60, min_rows_per_value: int = 5) -> dict[str, list[str]]:
        """b = f(a) ilişkileri (ikisi de az değerli kolonlar arasında). Dönen: bağımlı -> [belirleyiciler]."""
        n = len(df)
        nun = df.nunique()
        cols = [c for c in df.columns if 2 <= nun[c] <= max_unique and n / nun[c] >= min_rows_per_value
                and not (pd.api.types.is_float_dtype(df[c]) and nun[c] > max_unique // 2)]
        out: dict[str, list[str]] = {}
        for a in cols:
            g = df.groupby(a, observed=True, dropna=False)
            for b in cols:
                if b != a and nun[b] <= nun[a] and g[b].nunique(dropna=False).max() == 1:
                    out.setdefault(b, []).append(a)
        return out

    # ── Çoklu bağlantı ─────────────────────────────────────────────────────
    @staticmethod
    def high_correlation_pairs(df: pd.DataFrame, threshold: float = 0.8) -> list[tuple[str, str, float]]:
        num = df.select_dtypes("number")
        corr = num.corr().abs()
        cols = list(corr.columns)
        out = [(a, b, float(corr.loc[a, b])) for i, a in enumerate(cols) for b in cols[i + 1:] if corr.loc[a, b] > threshold]
        return sorted(out, key=lambda t: -t[2])
