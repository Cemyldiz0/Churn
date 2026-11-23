"""
ColumnProfiler – yüklenen tablonun kolon bazlı profili (profile.json).

Her kolon için: tip, eksik oranı, benzersiz sayısı, dağılım, örnek değerler ve YAPISAL İPUÇLARI:
  zscore_like · equally_spaced (z-score'lanmış sayım/ordinal) · yes_no · date_like · id_candidate ·
  probability_like · numeric_text · long_text · small_int · shorten_sep · constant
İpuçları NLP katmanının kural adımını besler; hedef kolon verilirse kolon başına sinyal (AUC) de eklenir.
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd

_TR = str.maketrans("ığüşöçİĞÜŞÖÇ", "igusocIGUSOC")
POSITIVE_WORDS = {"yes", "true", "y", "1", "evet", "e", "var", "churn", "churned", "positive", "exited", "left", "ayrildi", "iptal"}
_DATE_RE = re.compile(r"^\s*\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}")
_SEPARATORS = (" – ", " - ", " (", " | ", ": ")


def fold(text: str) -> str:
    """Türkçe karakterleri ve aksanları ASCII'ye indirger ('Şikayet' -> 'Sikayet')."""
    t = str(text).translate(_TR)
    return "".join(ch for ch in unicodedata.normalize("NFKD", t) if not unicodedata.combining(ch))


def words(name: str) -> str:
    """Kolon adını okunur kelimelere çevirir: 'MonthlyCharges' / 'gecen_ay_kota_asimi' -> 'monthly charges' / 'gecen ay kota asimi'."""
    s = re.sub(r"(?<=[a-zçğıöşü])(?=[A-ZÇĞİÖŞÜ])", " ", str(name))
    s = re.sub(r"[^0-9A-Za-zçğıöşüÇĞİÖŞÜ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower().replace("i̇", "i")


def key(name: str) -> str:
    """Karşılaştırma anahtarı: kelimelere ayır, ASCII'ye indir, boşlukları at."""
    return fold(words(name)).replace(" ", "")


def positive_value(values: list) -> object:
    """İki değerli bir kolonda 'olumlu/1' sayılacak değer."""
    for v in values:
        if fold(str(v)).strip().lower() in POSITIVE_WORDS:
            return v
    return sorted(values, key=str)[-1]


class ColumnProfiler:
    def __init__(self, sample_examples: int = 5, top_k: int = 20, bins: int = 20, random_state: int = 42) -> None:
        self.sample_examples, self.top_k, self.bins, self.rs = sample_examples, top_k, bins, random_state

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
        nn = s.dropna()
        if s.dtype == object:
            nn = nn[nn.astype(str).str.strip() != ""]
        nun = int(nn.nunique())
        vc = nn.value_counts()
        out = {"name": str(s.name), "dtype": self._dtype(s), "missing": int(n - len(nn)), "missing_ratio": round(1 - len(nn) / max(n, 1), 4),
               "n_unique": nun, "unique_ratio": round(nun / max(len(nn), 1), 4),
               "examples": [self._py(v) for v in vc.index[: self.sample_examples]],
               "top_values": [{"value": self._py(v), "count": int(c)} for v, c in vc.head(self.top_k).items()]}
        h = {"constant": nun <= 1}
        num = None
        if pd.api.types.is_bool_dtype(s):
            num = s.astype(float)
        elif pd.api.types.is_numeric_dtype(s):
            num = s.astype(float)
        elif s.dtype == object and len(nn):
            coerced = pd.to_numeric(nn.astype(str).str.replace(",", ".", regex=False).str.strip(), errors="coerce")
            if coerced.notna().mean() >= 0.95 and nun > 2:
                h["numeric_text"] = True
                num = pd.to_numeric(s.astype(str).str.replace(",", ".", regex=False).str.strip(), errors="coerce")
        h["date_like"] = bool(pd.api.types.is_datetime64_any_dtype(s) or (s.dtype == object and self._is_date(nn)))

        if num is not None and num.notna().any():
            v = num.dropna()
            out["numeric"] = {"min": float(v.min()), "max": float(v.max()), "mean": float(v.mean()), "std": float(v.std() or 0.0),
                              "quantiles": {f"p{q}": float(v.quantile(q / 100)) for q in (1, 5, 25, 50, 75, 95, 99)}}
            if nun > 2:
                cnt, edges = np.histogram(v.clip(v.quantile(0.005), v.quantile(0.995)), bins=min(self.bins, max(nun, 2)))
                out["numeric"]["histogram"] = {"edges": [float(e) for e in edges], "counts": [int(c) for c in cnt]}
            integer_like = bool(np.allclose(v, np.round(v)))
            levels = np.sort(v.unique())
            d = np.diff(levels)
            h.update({
                "integer_like": integer_like,
                "zscore_like": bool(abs(v.mean()) < 0.15 and abs(v.std() - 1) < 0.15 and not integer_like),
                # az sayıda, eşit aralıklı, tamsayı olmayan seviye -> standardize edilmiş sayım/ordinal
                "equally_spaced": bool(2 <= len(levels) <= 30 and not integer_like and d.mean() > 0 and np.abs(d - d.mean()).max() / d.mean() <= 0.05),
                "probability_like": bool(v.min() >= 0 and v.max() <= 1 and nun > 2 and not integer_like),
                "small_int": bool(integer_like and 3 <= nun <= 12),
            })
        if s.dtype == object and not h.get("numeric_text") and not h["date_like"] and len(nn):
            txt = nn.astype(str)
            h["long_text"] = bool(txt.str.len().mean() > 40 and txt.str.count(" ").mean() >= 4 and nun / len(nn) > 0.5)
            if nun <= 60:
                for sep in _SEPARATORS:      # 'Youth 15GB – 15GB – 1000 SMS' gibi uzun etiketler: ilk parça benzersizse kısaltılabilir
                    uniq = pd.Series(txt.unique())
                    if uniq.str.contains(sep, regex=False).mean() >= 0.8 and uniq.str.split(sep, regex=False).str[0].str.strip().nunique() == len(uniq):
                        h["shorten_sep"] = sep; break
        if nun == 2:
            vals = vc.index.tolist()
            h["yes_no"] = True
            h["positive_value"] = self._py(positive_value(vals))
        idish = (pd.api.types.is_integer_dtype(s) or (s.dtype == object and not h.get("numeric_text") and not h.get("long_text")))
        h["id_candidate"] = bool(idish and not h["date_like"] and nun / max(len(nn), 1) > 0.95 and nun > 50)
        out["hints"] = {k: v for k, v in h.items() if v not in (False, None)}
        if y is not None:
            out["signal"] = self._signal(s, num, y, nun)
        return out

    # ── hedefle ilişki ─────────────────────────────────────────────────────
    @staticmethod
    def _signal(s: pd.Series, num: pd.Series | None, y: pd.Series, nun: int) -> dict:
        """Tek başına ayırt etme gücü (AUC, 0.5 = yok, 1.0 = hedefi birebir veriyor)."""
        from sklearn.metrics import roc_auc_score
        try:
            if num is not None and nun > 1:
                m = num.notna()
                if m.sum() < 10 or y[m].nunique() < 2:
                    return {}
                a = roc_auc_score(y[m], num[m])
                return {"auc": round(float(max(a, 1 - a)), 4), "direction": "positive" if a >= 0.5 else "negative"}
            if 2 <= nun <= 60:
                rate = y.groupby(s.astype(str)).transform("mean")
                return {"auc": round(float(roc_auc_score(y, rate)), 4), "direction": "categorical"}
        except ValueError:
            pass
        return {}

    @staticmethod
    def _is_date(nn: pd.Series) -> bool:
        v = nn.astype(str).head(300)
        if not len(v) or v.map(lambda t: bool(_DATE_RE.match(t))).mean() < 0.95:
            return False
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return bool(pd.to_datetime(v, errors="coerce").notna().mean() >= 0.95)

    @staticmethod
    def _dtype(s: pd.Series) -> str:
        if pd.api.types.is_datetime64_any_dtype(s): return "datetime"
        if pd.api.types.is_bool_dtype(s): return "bool"
        if pd.api.types.is_integer_dtype(s): return "int"
        if pd.api.types.is_float_dtype(s): return "float"
        return "object"

    @staticmethod
    def _py(v):
        if isinstance(v, (np.integer,)): return int(v)
        if isinstance(v, (np.floating,)): return round(float(v), 6)
        if isinstance(v, (pd.Timestamp,)): return str(v.date())
        return v if isinstance(v, (int, float, bool)) else str(v)


def functional_dependencies(df: pd.DataFrame, exclude: list[str], max_unique: int = 60) -> dict[str, list[str]]:
    """b = f(a) ilişkileri (ikisi de az değerli kolonlar arasında). Dönen: bağımlı -> [belirleyiciler]."""
    n = len(df)
    nun = df.nunique()
    cols = [c for c in df.columns if c not in exclude and 2 <= nun[c] <= max_unique and n / nun[c] >= 5
            and not (pd.api.types.is_float_dtype(df[c]) and nun[c] > 30)]
    out: dict[str, list[str]] = {}
    for a in cols:
        g = df.groupby(a, observed=True, dropna=False)
        for b in cols:
            if b != a and nun[b] <= nun[a] and g[b].nunique(dropna=False).max() == 1:
                out.setdefault(b, []).append(a)
    return out
