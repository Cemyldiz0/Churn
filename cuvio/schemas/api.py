"""API istek gövdeleri. Müşteri girdisi jenerik sözlüktür; alanlar /api/schema/input'tan gelir."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


# ── tahmin ─────────────────────────────────────────────────────────────────
class PredictRequest(BaseModel):
    customer: dict[str, Any] = Field(default_factory=dict, description="kolon -> değer (temiz uzay); eksikler varsayılanla dolar")
    model: Optional[str] = None


class WhatIfRequest(BaseModel):
    customer: dict[str, Any] = Field(default_factory=dict)
    overrides: dict[str, Any] = Field(default_factory=dict)
    model: Optional[str] = None


# ── ayarlar / analitik ─────────────────────────────────────────────────────
class SettingsIn(BaseModel):
    threshold: Optional[float] = Field(None, ge=0.05, le=0.95)
    active_model: Optional[str] = None


class ThresholdOptRequest(BaseModel):
    fp_cost: float = Field(20, ge=0)
    fn_cost: float = Field(150, ge=0)
    model: Optional[str] = None


class InsightRequest(BaseModel):
    scope: Literal["executive", "customer", "segment", "group"]
    payload: dict[str, Any] = Field(default_factory=dict)
    model: Optional[str] = None
    language: Literal["en", "tr"] = "en"


# ── veri setleri ───────────────────────────────────────────────────────────
class ColumnEdit(BaseModel):
    name: str
    role: Optional[str] = None
    concept: Optional[str] = Field(None, description="ontoloji kimliği; kavramı kaldırmak için boş metin gönderin")
    use_in_model: Optional[bool] = None
    label: Optional[str] = None
    derived: Optional[bool] = None
    positive_value: Optional[str] = None


class ManifestEdit(BaseModel):
    columns: list[ColumnEdit] = Field(default_factory=list)
    target_positive: Optional[Any] = None


class TrainRequest(BaseModel):
    compare: bool = Field(False, description="tüm algoritmaları karşılaştır (LR, RF, XGBoost, LightGBM, CatBoost)")
    quick: bool = Field(False, description="daha az ağaç: hızlı deneme")
    explain: bool = Field(True, description="SHAP ve segmentasyon da üretilsin")
    activate: bool = Field(True, description="bitince bu veri setini aktif yap")
