"""
Manifest – bir veri setinin kolon bazlı sözleşmesi. Sistemin geri kalanı (pipeline, API, UI) kolonları
adıyla değil, bu dosyadaki ROL ve KAVRAM bilgisiyle tanır.

  rol     : kolon teknik olarak nedir?  (ColumnRoles)  target · id · leakage · date · binary · categorical · ordinal · numeric · text · ignore
  kavram  : iş anlamı nedir?            ontolojideki bir kimlik (monetary, tenure, complaints ...) veya None

Manifest NLP katmanı tarafından TASLAK olarak üretilir; kullanıcı Kolon İnceleme ekranında düzeltip
onaylayınca kesinleşir. Eğitim yalnızca onaylı manifest ile başlar.

to_schema() manifest'i pipeline'ın okuduğu DatasetSchema'ya çevirir.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from ..core.constants import ColumnRoles, ColumnWarnings, ManifestStatus, Roles, Sources
from ..core.helpers import JsonIO
from .dataset import DatasetSchema


@dataclass
class ColumnSpec:
    name: str
    role: str
    dtype: str = ""
    concept: Optional[str] = None            # ontoloji kimliği
    label: str = ""                          # arayüzde görünen ad
    use_in_model: bool = True
    confidence: float = 1.0                  # rol + kavram kararına güven (0-1)
    source: str = Sources.RULE               # kararı veren katman
    reason: str = ""
    standardized: bool = False               # z-score'lanmış görünüyor (ortalama≈0, std≈1 veya eşit aralıklı z seviyeleri)
    derived: bool = False                    # başka kolonlardan türetilmiş (ör. CLV bloğu) -> "core" deney setine girmez
    positive_value: Optional[str] = None     # metin ikili kolonlarda "1" sayılan değer
    as_number: bool = False                  # metin olarak saklanmış sayı -> sayıya çevrilir
    shorten_sep: Optional[str] = None        # uzun kategori etiketini kısaltan ayırıcı
    order: list[str] = field(default_factory=list)   # sıralı kategoriler (küçükten büyüğe), biliniyorsa
    duplicate_of: Optional[str] = None       # başka bir kolonun kopyası / birebir eşi
    warnings: list[str] = field(default_factory=list)
    n_unique: int = 0

    def __post_init__(self) -> None:
        if not self.label:
            self.label = self.name.replace("_", " ").strip().capitalize()

    @property
    def in_model(self) -> bool:
        return self.role in ColumnRoles.MODEL and self.use_in_model


@dataclass
class Manifest:
    dataset_id: str
    target: dict[str, Any]                   # {"column": ..., "positive": ...}
    columns: list[ColumnSpec] = field(default_factory=list)
    status: str = ManifestStatus.DRAFT
    version: int = ManifestStatus.VERSION
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    approved_at: Optional[str] = None
    notes: list[str] = field(default_factory=list)

    # ── erişim ─────────────────────────────────────────────────────────────
    def col(self, name: str) -> ColumnSpec:
        for c in self.columns:
            if c.name == name:
                return c
        raise KeyError(name)

    def by_role(self, *roles: str) -> list[ColumnSpec]:
        return [c for c in self.columns if c.role in roles]

    @property
    def approved(self) -> bool:
        return self.status == ManifestStatus.APPROVED

    def concepts(self) -> dict[str, str]:
        """kavram -> kolon (aynı kavram birden çok kolonda ise en güvenilir olan)."""
        out: dict[str, ColumnSpec] = {}
        for c in self.columns:
            if c.concept and c.role not in ColumnRoles.NO_CONCEPT_OWNER and \
                    (c.concept not in out or (c.confidence, -len(c.name)) > (out[c.concept].confidence, -len(out[c.concept].name))):
                out[c.concept] = c
        return {k: v.name for k, v in out.items()}

    # ── doğrulama ──────────────────────────────────────────────────────────
    def validate(self, known_concepts: set[str] | None = None) -> list[str]:
        errs = []
        names = [c.name for c in self.columns]
        if len(names) != len(set(names)):
            errs.append("aynı kolon birden fazla kez tanımlı")
        targets = self.by_role(ColumnRoles.TARGET)
        if len(targets) != 1:
            errs.append(f"tam olarak 1 hedef kolon olmalı (şu an {len(targets)})")
        elif targets[0].name != self.target.get("column"):
            errs.append("target.column ile rolü 'target' olan kolon uyuşmuyor")
        for c in self.columns:
            if c.role not in ColumnRoles.ALL:
                errs.append(f"{c.name}: geçersiz rol '{c.role}'")
            if known_concepts is not None and c.concept and c.concept not in known_concepts:
                errs.append(f"{c.name}: bilinmeyen kavram '{c.concept}'")
            if c.role == ColumnRoles.BINARY and c.dtype == "object" and not c.positive_value:
                errs.append(f"{c.name}: metin ikili kolon için positive_value gerekli")
        if not any(c.in_model for c in self.columns):
            errs.append("modele girecek hiç kolon yok")
        return errs

    def normalize(self) -> "Manifest":
        """Rol ile use_in_model tutarlı olsun (kullanıcı rolü değiştirdiğinde çağrılır)."""
        for c in self.columns:
            if c.role not in ColumnRoles.MODEL:
                c.use_in_model = False
        t = self.by_role(ColumnRoles.TARGET)
        if len(t) == 1:
            self.target["column"] = t[0].name
        return self

    def approve(self) -> "Manifest":
        self.normalize()
        errs = self.validate()
        if errs:
            raise ValueError("; ".join(errs))
        self.status, self.approved_at = ManifestStatus.APPROVED, datetime.now().isoformat(timespec="seconds")
        return self

    # ── kalıcılık ──────────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self, path: Path | str) -> Path:
        return JsonIO.write(self.to_dict(), path)

    @classmethod
    def from_dict(cls, d: dict) -> "Manifest":
        d = dict(d)
        known = ColumnSpec.__dataclass_fields__
        d["columns"] = [ColumnSpec(**{k: v for k, v in c.items() if k in known}) for c in d.get("columns", [])]
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})

    @classmethod
    def from_json(cls, path: Path | str) -> "Manifest":
        return cls.from_dict(JsonIO.read(path))

    # ── pipeline köprüsü ───────────────────────────────────────────────────
    def to_schema(self) -> DatasetSchema:
        """Manifest -> DatasetSchema. Tüm kararlar açık olduğu için otomatik tespit kapatılır."""
        R = ColumnRoles
        ids = self.by_role(R.ID)
        extra_ids = {i.name for i in ids[1:]}
        # aksiyon kolonu (öneri motoru çıktısı) modele girmez ama atılmaz: retention ekranı kullanır
        def action(c: ColumnSpec) -> bool:
            return c.concept == Roles.NEXT_BEST_OFFER and c.role == R.CATEGORICAL
        drop = [c.name for c in self.columns if c.role in (R.IGNORE, R.TEXT) or c.name in extra_ids
                or (c.role in R.MODEL and not c.use_in_model and not action(c))]
        roles = {k: v for k, v in self.concepts().items() if k in Roles.ALL and (self.col(v).in_model or action(self.col(v)))}
        notes = {c.name: c.reason for c in self.columns if c.reason and c.role in (R.IGNORE, R.LEAKAGE)}
        return DatasetSchema(
            name=self.dataset_id, target=self.target["column"], positive_label=self.target.get("positive", 1),
            id_column=ids[0].name if ids else None,
            date_columns=[c.name for c in self.by_role(R.DATE)],
            drop_columns=drop,
            leakage_columns=[c.name for c in self.by_role(R.LEAKAGE)],
            ordinal_recode=[c.name for c in self.by_role(R.ORDINAL, R.BINARY) if c.standardized and c.in_model],
            categorical=[c.name for c in self.by_role(R.CATEGORICAL) if c.in_model],
            binary_text={c.name: str(c.positive_value) for c in self.by_role(R.BINARY) if c.positive_value is not None and c.in_model},
            text_shorten={c.name: c.shorten_sep for c in self.columns if c.shorten_sep and c.role == R.CATEGORICAL},
            ordered_values={c.name: c.order for c in self.columns if c.order},
            roles=roles,
            derived_columns=[c.name for c in self.columns if c.derived and c.in_model],
            numeric_text=[c.name for c in self.columns if c.as_number and c.in_model],
            suspect_columns=[c.name for c in self.columns if ColumnWarnings.SUSPECTED_LEAKAGE in c.warnings and c.in_model],
            labels={c.name: c.label for c in self.columns},
            auto_detect=False, notes=notes)

    # ── JSON Schema ────────────────────────────────────────────────────────
    @staticmethod
    def json_schema(concepts: list[str]) -> dict:
        """Manifest dosyasının JSON Schema tanımı (dokümantasyon + dış araçlarla doğrulama için)."""
        col = {"type": "object", "required": ["name", "role"], "additionalProperties": False, "properties": {
            "name": {"type": "string"}, "role": {"enum": list(ColumnRoles.ALL)}, "dtype": {"type": "string"},
            "concept": {"enum": [None, *concepts]}, "label": {"type": "string"}, "use_in_model": {"type": "boolean"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1}, "source": {"enum": list(Sources.ALL)},
            "reason": {"type": "string"}, "standardized": {"type": "boolean"}, "derived": {"type": "boolean"},
            "positive_value": {"type": ["string", "null"]}, "as_number": {"type": "boolean"},
            "shorten_sep": {"type": ["string", "null"]}, "order": {"type": "array", "items": {"type": "string"}},
            "duplicate_of": {"type": ["string", "null"]}, "warnings": {"type": "array", "items": {"type": "string"}},
            "n_unique": {"type": "integer"}}}
        return {"$schema": "https://json-schema.org/draft/2020-12/schema", "title": "Cuvio dataset manifest", "type": "object",
                "required": ["dataset_id", "target", "columns"], "properties": {
                    "dataset_id": {"type": "string"}, "version": {"const": ManifestStatus.VERSION},
                    "status": {"enum": [ManifestStatus.DRAFT, ManifestStatus.APPROVED]},
                    "target": {"type": "object", "required": ["column"], "properties": {"column": {"type": "string"}, "positive": {}}},
                    "columns": {"type": "array", "items": col}, "created_at": {"type": "string"},
                    "approved_at": {"type": ["string", "null"]}, "notes": {"type": "array", "items": {"type": "string"}}}}
