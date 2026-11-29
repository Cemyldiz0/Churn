"""
Ontology – churn veri setlerinde karşılaşılan iş kavramlarının TEK kaynağı (schemas/ontology.json).

Her kavram: kimlik, aile, doğal tip, EN/TR ad, açıklama ve eş anlamlılar. NLP katmanı kolon adlarını bu
kavramlarla eşleştirir; pipeline'ın kullandığı kavramlar (Roles) bu listenin "pipeline: true" olan alt kümesidir.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..core.config import Paths
from ..core.helpers import JsonIO, TextHelper


@dataclass
class Concept:
    id: str
    family: str
    kind: str
    en: str
    tr: str
    description: str
    synonyms: list[str]
    derived: bool = False          # başka kolonlardan hesaplanmış (ör. CLV bloğu)
    pipeline: bool = False         # özellik grupları bu kavramı kullanıyor (Roles içinde)
    action: bool = False           # bir öneri motorunun çıktısı: modele girmez, aksiyon ekranında kullanılır


class Ontology:
    def __init__(self, path: Path | str | None = None) -> None:
        blob = JsonIO.read(path or Paths().ontology)
        self.families: dict[str, str] = blob["families"]
        self.concepts: dict[str, Concept] = {c["id"]: Concept(**c) for c in blob["concepts"]}

    def ids(self) -> list[str]:
        return list(self.concepts)

    def get(self, cid: str | None) -> Concept | None:
        return self.concepts.get(cid) if cid else None

    def phrases(self, c: Concept) -> list[str]:
        """Bir kavramı temsil eden tüm ifadeler (TR ifadelerin ASCII'ye indirgenmiş hali dahil)."""
        base = [c.en, c.tr, *c.synonyms]
        return sorted({p.lower() for p in base} | {TextHelper.fold(p).lower() for p in base})

    def to_public(self) -> dict:
        return {"families": self.families,
                "concepts": [{"id": c.id, "family": c.family, "kind": c.kind, "en": c.en, "tr": c.tr, "description": c.description,
                              "derived": c.derived, "pipeline": c.pipeline} for c in self.concepts.values()]}
