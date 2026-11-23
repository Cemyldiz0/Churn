"""API istek/yanıt şemaları. Müşteri girdisi jenerik sözlük; alanlar /api/schema/input'tan gelir."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    customer: dict[str, Any] = Field(default_factory=dict, description="kolon -> değer (temiz uzay); eksikler varsayılanla dolar")
    model: Optional[str] = None


class WhatIfRequest(BaseModel):
    customer: dict[str, Any] = Field(default_factory=dict)
    overrides: dict[str, Any] = Field(default_factory=dict)
    model: Optional[str] = None


class SettingsIn(BaseModel):
    threshold: Optional[float] = Field(None, ge=0.05, le=0.95)
    active_model: Optional[str] = None


class ThresholdOptRequest(BaseModel):
    fp_cost: float = Field(20, ge=0)
    fn_cost: float = Field(150, ge=0)
    model: Optional[str] = None


class InsightRequest(BaseModel):
    scope: Literal["executive", "customer", "segment"]
    payload: dict[str, Any] = Field(default_factory=dict)
    model: Optional[str] = None
    language: Literal["en", "tr"] = "en"
