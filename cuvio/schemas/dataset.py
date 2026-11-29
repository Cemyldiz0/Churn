"""
DatasetSchema – bir veri setinin "anlam haritası": pipeline'ın okuduğu, çözülmüş kolon kararları.

Pipeline hiçbir kolonu adıyla bilmez; "monetary rolündeki kolon", "hedef kolon", "tarih kolonları" diye sorar.
Şema iki yoldan gelir:
  1. Onaylı manifest'ten       (Manifest.to_schema)        – yüklenen her veri seti
  2. JSON dosyasından          (schemas/<ad>.json)          – elle yazılmış, tam kontrol
Kolon adından rol TAHMİNİ burada yapılmaz; onun tek yeri NLP katmanıdır (cuvio/nlp).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional


@dataclass
class DatasetSchema:
    name: str
    target: str
    positive_label: Any = 1
    id_column: Optional[str] = None
    date_columns: list[str] = field(default_factory=list)
    drop_columns: list[str] = field(default_factory=list)        # kullanıcı kararıyla atılacaklar
    leakage_columns: list[str] = field(default_factory=list)     # bilinen sızıntı kolonları (otomatik tespit eklenir)
    ordinal_recode: list[str] = field(default_factory=list)      # elle belirtilen; otomatik tespit eklenir
    categorical: list[str] = field(default_factory=list)         # kategorik kolonlar
    binary_text: dict[str, str] = field(default_factory=dict)    # kolon -> pozitif değer ("Yes")
    text_shorten: dict[str, str] = field(default_factory=dict)   # kolon -> ayırıcı; ilk parça tutulur
    ordered_values: dict[str, list[str]] = field(default_factory=dict)  # kolon -> sıralı kategori listesi (ör. paket tier)
    roles: dict[str, str] = field(default_factory=dict)          # iş kavramı (Roles.*) -> kolon
    derived_columns: list[str] = field(default_factory=list)     # başka kolonlardan türetilmiş (ör. CLV skoru); "core" setine girmez
    label_maps: dict[str, dict[str, str]] = field(default_factory=dict)  # kolon -> {değer: etiket} (raporlama)
    numeric_text: list[str] = field(default_factory=list)        # metin olarak saklanmış sayılar ("29.85", " ") -> sayı
    suspect_columns: list[str] = field(default_factory=list)     # hedefi tek başına neredeyse veren kolonlar; "behavioral" setine girmez
    labels: dict[str, str] = field(default_factory=dict)         # kolon -> arayüz etiketi (manifest'ten)
    auto_detect: bool = True                                     # temizlikte sızıntı / ordinal otomatik tespiti açık mı
    notes: dict[str, str] = field(default_factory=dict)

    # ── rol erişimi ────────────────────────────────────────────────────────
    def col(self, role: str) -> Optional[str]:
        return self.roles.get(role)

    def has(self, *roles: str) -> bool:
        return all(self.roles.get(r) for r in roles)

    def role_of(self, column: str) -> Optional[str]:
        for r, c in self.roles.items():
            if c == column:
                return r
        return None

    # ── kalıcılık ──────────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self, path: Path | str) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def from_json(cls, path: Path | str) -> "DatasetSchema":
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))

    def summary(self) -> str:
        lines = [f"Schema '{self.name}': target={self.target}, id={self.id_column}",
                 f"  dates={self.date_columns}", f"  categorical={len(self.categorical)} cols",
                 f"  binary_text={list(self.binary_text)}", f"  leakage={self.leakage_columns}",
                 "  roles: " + ", ".join(f"{r}→{c}" for r, c in self.roles.items())]
        return "\n".join(lines)
