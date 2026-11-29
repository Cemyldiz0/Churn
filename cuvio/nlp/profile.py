"""
ColumnProfiler – yüklenen tablonun kolon bazlı profili (profile.json).

Her kolon için: tip, eksik oranı, benzersiz sayısı, dağılım, örnek değerler ve YAPISAL İPUÇLARI:
  zscore_like · equally_spaced (z-score'lanmış sayım/ordinal) · yes_no · date_like · id_candidate ·
  probability_like · numeric_text · long_text · small_int · shorten_sep · constant
İpuçları NLP katmanının kural adımını besler; hedef kolon verilirse kolon başına sinyal (AUC) de eklenir.
Bütün eşikler Settings'ten gelir.
"""
from __future__ import annotations

import re
import warnings

import numpy as np
import pandas as pd

from ..core.config import Settings
from ..core.constants import Words
from ..core.helpers import TextHelper


class ColumnProfiler:
    _DATE = re.compile(Words.DATE_VALUE)
    HISTOGRAM_CLIP = (0.005, 0.995)
    QUANTILES = (1, 5, 25, 50, 75, 95, 99)
    DATE_SAMPLE = 300

    def __init__(self, settings: Settings | None = None, sample_examples: int = 5, top_k: int = 20, bins: int = 20) -> None:
        self.settings = settings or Settings()
        self.sample_examples, self.top_k, self.bins = sample_examples, top_k, bins

    def run(self, df: pd.DataFrame, target: str | None = None, positive=None) -> dict:
        n = len(df)
        y = None
        if target and target in df:
            y = (df[target] == positive).astype(int) if positive is not None else None
        cols = [self._column(df[c], n, y if c != target else None) for c in df.columns]
        return {"rows": int(n), "columns": int(df.shape[1]), "missing_cells": int(df.isna().sum().sum()),
                "duplicate_rows": int(df.duplicated().sum()), "target": target,
                "positive_rate": float(y.mean()) if y is not None else None, "column_profiles": cols}

    # ── tek kolon ──────────────────────────────────────────────────────────
    def _column(self, s: pd.Series, n: int, y: pd.Series | None) -> dict:
        st = self.settings
        nn = s.dropna()
        if s.dtype == object:
            nn = nn[nn.astype(str).str.strip() != ""]
        nun = int(nn.nunique())
        vc = nn.value_counts()
        out = {"name": str(s.name), "dtype": self._dtype(s), "missing": int(n - len(nn)), "missing_ratio": round(1 - len(nn) / max(n, 1), 4),
               "n_unique": nun, "unique_ratio": round(nun / max(len(nn), 1), 4),
               "examples": [self.to_python(v) for v in vc.index[: self.sample_examples]],
               "top_values": [{"value": self.to_python(v), "count": int(c)} for v, c in vc.head(self.top_k).items()]}
        h = {"constant": nun <= 1}
        num = None
        if pd.api.types.is_bool_dtype(s) or pd.api.types.is_numeric_dtype(s):
            num = s.astype(float)
        elif s.dtype == object and len(nn):
            if TextHelper.to_number(nn).notna().mean() >= st.parse_ratio and nun > 2:
                h["numeric_text"] = True
                num = TextHelper.to_number(s)
        h["date_like"] = bool(pd.api.types.is_datetime64_any_dtype(s) or (s.dtype == object and self._is_date(nn)))

        if num is not None and num.notna().any():
            v = num.dropna()
            out["numeric"] = {"min": float(v.min()), "max": float(v.max()), "mean": float(v.mean()), "std": float(v.std() or 0.0),
                              "quantiles": {f"p{q}": float(v.quantile(q / 100)) for q in self.QUANTILES}}
            if nun > 2:
                lo, hi = self.HISTOGRAM_CLIP
                cnt, edges = np.histogram(v.clip(v.quantile(lo), v.quantile(hi)), bins=min(self.bins, max(nun, 2)))
                out["numeric"]["histogram"] = {"edges": [float(e) for e in edges], "counts": [int(c) for c in cnt]}
            integer_like = bool(np.allclose(v, np.round(v)))
            levels = np.sort(v.unique())
            d = np.diff(levels)
            h.update({
                "integer_like": integer_like,
                "zscore_like": bool(abs(v.mean()) < st.zscore_tolerance and abs(v.std() - 1) < st.zscore_tolerance and not integer_like),
                # az sayıda, eşit aralıklı, tamsayı olmayan seviye -> standardize edilmiş sayım/ordinal
                "equally_spaced": bool(st.ordinal_min_levels <= len(levels) <= st.ordinal_max_levels and not integer_like and d.mean() > 0
                                       and np.abs(d - d.mean()).max() / d.mean() <= st.ordinal_spacing_tolerance),
                "probability_like": bool(v.min() >= 0 and v.max() <= 1 and nun > 2 and not integer_like),
                "small_int": bool(integer_like and st.small_int_min <= nun <= st.small_int_max),
            })
        if s.dtype == object and not h.get("numeric_text") and not h["date_like"] and len(nn):
            txt = nn.astype(str)
            h["long_text"] = bool(txt.str.len().mean() > st.long_text_min_chars and txt.str.count(" ").mean() >= 4 and nun / len(nn) > 0.5)
            if nun <= st.categorical_max_unique:
                uniq = pd.Series(txt.unique())
                for sep in Words.LABEL_SEPARATORS:      # uzun etiketler: ilk parça benzersizse kısaltılabilir
                    if uniq.str.contains(sep, regex=False).mean() >= st.label_shorten_share \
                            and uniq.str.split(sep, regex=False).str[0].str.strip().nunique() == len(uniq):
                        h["shorten_sep"] = sep; break
        if nun == 2:
            h["yes_no"] = True
            h["positive_value"] = self.to_python(TextHelper.positive_value(vc.index.tolist()))
        idish = (pd.api.types.is_integer_dtype(s) or (s.dtype == object and not h.get("numeric_text") and not h.get("long_text")))
        h["id_candidate"] = bool(idish and not h["date_like"] and nun / max(len(nn), 1) > st.id_unique_ratio and nun > st.id_min_unique)
        out["hints"] = {k: v for k, v in h.items() if v not in (False, None)}
        if y is not None:
            out["signal"] = self._signal(s, num, y, nun)
        return out

    # ── hedefle ilişki ─────────────────────────────────────────────────────
    def _signal(self, s: pd.Series, num: pd.Series | None, y: pd.Series, nun: int) -> dict:
        """Tek başına ayırt etme gücü (AUC, 0.5 = yok, 1.0 = hedefi birebir veriyor)."""
        from sklearn.metrics import roc_auc_score
        try:
            if num is not None and nun > 1:
                m = num.notna()
                if m.sum() < 10 or y[m].nunique() < 2:
                    return {}
                a = roc_auc_score(y[m], num[m])
                return {"auc": round(float(max(a, 1 - a)), 4), "direction": "positive" if a >= 0.5 else "negative"}
            if 2 <= nun <= self.settings.categorical_max_unique:
                rate = y.groupby(s.astype(str)).transform("mean")
                return {"auc": round(float(roc_auc_score(y, rate)), 4), "direction": "categorical"}
        except ValueError:
            pass
        return {}

    def _is_date(self, nn: pd.Series) -> bool:
        v = nn.astype(str).head(self.DATE_SAMPLE)
        ratio = self.settings.parse_ratio
        if not len(v) or v.map(lambda t: bool(self._DATE.match(t))).mean() < ratio:
            return False
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return bool(pd.to_datetime(v, errors="coerce").notna().mean() >= ratio)

    @staticmethod
    def _dtype(s: pd.Series) -> str:
        if pd.api.types.is_datetime64_any_dtype(s): return "datetime"
        if pd.api.types.is_bool_dtype(s): return "bool"
        if pd.api.types.is_integer_dtype(s): return "int"
        if pd.api.types.is_float_dtype(s): return "float"
        return "object"

    @staticmethod
    def to_python(v):
        """numpy / pandas değerini JSON'a yazılabilir Python değerine çevirir."""
        if isinstance(v, (np.integer,)): return int(v)
        if isinstance(v, (np.floating,)): return round(float(v), 6)
        if isinstance(v, (pd.Timestamp,)): return str(v.date())
        return v if isinstance(v, (int, float, bool)) else str(v)
