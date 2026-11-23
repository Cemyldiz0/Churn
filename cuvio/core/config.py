"""
Proje genelinde geçerli yollar ve ayarlar.

Veri setine özgü HİÇBİR karar burada yok; onlar DatasetSchema'da (schema.py).
Burası sadece: dosya yolları, rastgelelik tohumu, eşikler gibi genel ayarlar.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Paths:
    """Standart klasör düzeni. root verilmezse paket konumundan türetilir."""
    root: Path = field(default_factory=lambda: Path(__file__).resolve().parents[2])

    @property
    def data_raw(self) -> Path: return self.root / "data" / "raw"
    @property
    def data_processed(self) -> Path: return self.root / "data" / "processed"
    @property
    def models(self) -> Path: return self.root / "artifacts" / "models"
    @property
    def reports(self) -> Path: return self.root / "artifacts" / "reports"
    @property
    def figures(self) -> Path: return self.reports / "figures"
    @property
    def schemas(self) -> Path: return self.root / "schemas"
    @property
    def docs(self) -> Path: return self.root / "docs"

    def ensure(self) -> "Paths":
        for p in (self.data_processed, self.models, self.figures, self.schemas):
            p.mkdir(parents=True, exist_ok=True)
        return self


@dataclass(frozen=True)
class Settings:
    """Veri setinden bağımsız sayısal ayarlar."""
    random_state: int = 42
    test_size: float = 0.20
    cv_folds: int = 5

    # Sızıntı tespiti: hedefle bu kadar örtüşen kolon "leakage" sayılır
    leakage_corr_threshold: float = 0.95
    leakage_agreement_threshold: float = 0.95

    # Standardize-ayrık kolon tespiti (eşit aralıklı z-score -> ordinal)
    ordinal_min_levels: int = 2
    ordinal_max_levels: int = 30
    ordinal_spacing_tolerance: float = 0.05

    # Kategorik sayılacak maksimum benzersiz değer (metin kolonlar için)
    categorical_max_unique: int = 60

    # Risk bantları
    risk_high: float = 0.60
    risk_medium: float = 0.30
