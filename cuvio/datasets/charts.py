"""
ChartBuilder – manifest'teki HER kolon için bir grafik tanımı üretir. Grafik tipi kolonun rolünden seçilir:

  binary / categorical (≤ 20 kategori) : kategori başına churn oranı + müşteri sayısı        -> "category"
  categorical (çok kategorili)         : en sık 15 kategori + "Diğer"                         -> "category"
  numeric                              : churn/kalan histogramı + 10'luk dilimlerde churn     -> "numeric"
  ordinal                              : seviye başına churn oranı                            -> "ordinal"
  date                                 : aylık kohort churn trendi                            -> "cohort"
  target                               : sınıf dağılımı                                       -> "target"
  id / leakage / ignore / text         : grafik yok; kartta uyarı ve gerekçe                  -> "none"

Arayüz bu listeyi olduğu gibi çizer: 39 kolon varsa 39 kart.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..core.constants import ColumnRoles
from ..core.helpers import TextHelper
from ..schemas import ColumnSpec, Manifest, Ontology

R = ColumnRoles


class ChartBuilder:
    TOP_K, MANY = 15, 20             # çok kategorili kolonda gösterilen kategori sayısı / "çok" sayılma sınırı
    OTHER, EMPTY = "Diğer", "(boş)"
    HISTOGRAM_BINS, HISTOGRAM_CLIP = 24, (0.005, 0.995)
    NO_BREAKDOWN = (R.ID, R.TEXT, R.TARGET)

    def __init__(self, manifest: Manifest, ontology: Ontology | None = None) -> None:
        self.m = manifest
        self.ontology = ontology or Ontology()

    def build(self, df: pd.DataFrame, profile: dict | None = None) -> dict:
        t = self.m.target
        y = (df[t["column"]] == t["positive"]).astype(int)
        signal = {p["name"]: p.get("signal", {}) for p in (profile or {}).get("column_profiles", [])}
        charts = [self._chart(c, df, y, signal.get(c.name, {})) for c in self.m.columns]
        return {"dataset_id": self.m.dataset_id, "rows": int(len(df)), "base_rate": float(y.mean()),
                "target": t, "manifest_status": self.m.status, "charts": charts,
                "families": self.ontology.families,
                "role_counts": pd.Series([c.role for c in self.m.columns]).value_counts().to_dict()}

    # ── tek kolon ──────────────────────────────────────────────────────────
    def _chart(self, c: ColumnSpec, df: pd.DataFrame, y: pd.Series, sig: dict) -> dict:
        cd = self.ontology.get(c.concept)
        auc = sig.get("auc")
        card = {"column": c.name, "label": c.label, "role": c.role, "concept": c.concept,
                "family": cd.family if cd else None, "confidence": c.confidence, "source": c.source, "reason": c.reason,
                "use_in_model": c.use_in_model, "warnings": c.warnings, "duplicate_of": c.duplicate_of,
                "standardized": c.standardized, "n_unique": c.n_unique,
                # sinyal gücü 0-1: tek başına AUC'nin şanstan (0.5) uzaklığı
                "signal": {"auc": auc, "strength": round(abs(auc - 0.5) * 2, 4) if auc is not None else None},
                "chart": "none", "data": None}
        s = df[c.name]
        try:
            if c.role == R.TARGET:
                card.update(chart="target", data=self._category(s, y, with_rate=False))
            elif c.role in (R.BINARY, R.CATEGORICAL):
                card.update(chart="category", data=self._category(self._shorten(s, c), y))
            elif c.role == R.ORDINAL:
                card.update(chart="ordinal", data=self._ordinal(s, y, c))
            elif c.role == R.NUMERIC:
                card.update(chart="numeric", data=self._numeric(s, y))
            elif c.role == R.DATE:
                card.update(chart="cohort", data=self._cohort(s, y))
        except Exception as e:                        # tek bir kolon tüm sayfayı düşürmesin
            card.update(chart="none", error=str(e)[:160])
        return card

    @staticmethod
    def _shorten(s: pd.Series, c: ColumnSpec) -> pd.Series:
        return TextHelper.shorten(s, c.shorten_sep) if c.shorten_sep and s.dtype == object else s

    @classmethod
    def _category(cls, s: pd.Series, y: pd.Series, with_rate: bool = True) -> dict:
        v = s.where(s.notna(), cls.EMPTY).astype(str)
        counts = v.value_counts()
        truncated = len(counts) > cls.MANY
        if truncated:
            v = v.where(v.isin(counts.index[: cls.TOP_K]), cls.OTHER)
        g = pd.DataFrame({"v": v, "y": y}).groupby("v", observed=True)["y"].agg(["size", "mean"]).reset_index()
        g = g.sort_values("size", ascending=False)
        if truncated:                                 # "Diğer" her zaman sonda
            g = pd.concat([g[g["v"] != cls.OTHER], g[g["v"] == cls.OTHER]])
        return {"truncated": truncated, "n_categories": int(len(counts)),
                "bars": [{"label": r.v, "count": int(r.size), **({"rate": round(float(r.mean), 4)} if with_rate else {})}
                         for r in g.itertuples()]}

    @staticmethod
    def _ordinal(s: pd.Series, y: pd.Series, c: ColumnSpec) -> dict:
        x = pd.to_numeric(s, errors="coerce")
        levels = np.sort(x.dropna().unique())
        idx = {lv: i for i, lv in enumerate(levels)}
        g = pd.DataFrame({"v": x, "y": y}).dropna().groupby("v")["y"].agg(["size", "mean"]).reset_index()
        # z-score'lanmış seviyeler okunmaz (-1.48); seviye numarasıyla gösterilir
        return {"bars": [{"label": f"Seviye {idx[r.v]}" if c.standardized else (str(int(r.v)) if float(r.v).is_integer() else f"{r.v:g}"),
                          "count": int(r.size), "rate": round(float(r.mean), 4)} for r in g.itertuples()]}

    @classmethod
    def _numeric(cls, s: pd.Series, y: pd.Series) -> dict:
        x = TextHelper.to_number(s) if s.dtype == object else s.astype(float)
        m = x.notna()
        x, yy = x[m], y[m]
        lo, hi = (x.quantile(q) for q in cls.HISTOGRAM_CLIP)
        edges = np.histogram_bin_edges(x.clip(lo, hi), bins=min(cls.HISTOGRAM_BINS, max(4, x.nunique())))
        pos, _ = np.histogram(x[yy == 1].clip(lo, hi), bins=edges)
        neg, _ = np.histogram(x[yy == 0].clip(lo, hi), bins=edges)
        hist = [{"x0": float(edges[i]), "x1": float(edges[i + 1]), "churned": int(pos[i]), "retained": int(neg[i])} for i in range(len(pos))]
        q = pd.qcut(x, 10, duplicates="drop")
        g = pd.DataFrame({"q": q, "y": yy}).groupby("q", observed=True)["y"].agg(["size", "mean"]).reset_index()
        deciles = [{"label": f"{r.q.left:.3g} – {r.q.right:.3g}", "count": int(r.size), "rate": round(float(r.mean), 4)} for r in g.itertuples()]
        return {"histogram": hist, "deciles": deciles, "missing": int((~m).sum()),
                "mean_churned": float(x[yy == 1].mean()), "mean_retained": float(x[yy == 0].mean())}

    @staticmethod
    def _cohort(s: pd.Series, y: pd.Series) -> dict:
        d = pd.to_datetime(s, errors="coerce")
        g = pd.DataFrame({"m": d.dt.to_period("M").astype(str), "y": y})[d.notna()].groupby("m")["y"].agg(["size", "mean"]).reset_index()
        return {"points": [{"month": r.m, "count": int(r.size), "rate": round(float(r.mean), 4)} for r in g.itertuples()],
                "range": [str(d.min().date()), str(d.max().date())]}


    # ── serbest kırılım ────────────────────────────────────────────────────
    def breakdown(self, df: pd.DataFrame, by: str, proba: np.ndarray | None = None) -> dict:
        """Kullanıcının seçtiği kolona göre segment kırılımı: müşteri sayısı, churn oranı, taban orana göre lift."""
        c = self.m.col(by)
        if c.role in self.NO_BREAKDOWN:
            raise ValueError(f"'{by}' ({c.role}) kırılım için uygun değil")
        t = self.m.target
        y = (df[t["column"]] == t["positive"]).astype(int)
        s = self._shorten(df[by], c)
        if c.role == R.DATE:
            key = pd.to_datetime(s, errors="coerce").dt.to_period("Q").astype(str)
        elif c.role == R.NUMERIC or (pd.api.types.is_numeric_dtype(s) and s.nunique() > self.MANY):
            key = pd.qcut(TextHelper.to_number(s) if s.dtype == object else s, 5, duplicates="drop").astype(str)
        else:
            key = s.where(s.notna(), self.EMPTY).astype(str)
            key = key.where(key.isin(key.value_counts().index[: self.TOP_K]), self.OTHER)
        d = pd.DataFrame({"k": key, "y": y})
        if proba is not None:
            d["p"] = proba
        base = float(y.mean())
        rows = []
        for k, g in d.groupby("k", observed=True, sort=False):
            r = {"segment": k, "customers": int(len(g)), "share": round(len(g) / len(d), 4), "churn_rate": round(float(g["y"].mean()), 4),
                 "lift": round(float(g["y"].mean()) / base, 3) if base else None}
            if proba is not None:
                r["avg_prob"] = round(float(g["p"].mean()), 4)
            rows.append(r)
        return {"by": by, "label": c.label, "role": c.role, "base_rate": base,
                "segments": sorted(rows, key=lambda r: -r["churn_rate"])}
