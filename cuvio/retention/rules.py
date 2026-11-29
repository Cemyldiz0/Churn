"""
RetentionRules – değer kademesi × risk → aksiyon tablosu (schemas/retention_rules.json). Varsayım olduğu açıkça belirtilir.

Kurallar segment ADIYLA değil değer KADEMESİYLE (ValueTiers) yazılır; böylece her veri setinde çalışır.
Bir veri setindeki segment şu sırayla kademeye eşlenir:
  1. "aliases" tablosu          : bilinen etiketler (vip, gold, basic ...) – büyük/küçük harf duyarsız
  2. sıra                       : segmentlerin küçükten büyüğe sırası biliniyorsa kademelere orantılı yayılır
  3. hiçbiri                    : "*" (segment bilgisi yok) kuralları
"""
from __future__ import annotations

from pathlib import Path

from ..core.config import Paths
from ..core.constants import RiskLevels, ValueTiers
from ..core.helpers import JsonIO


class RetentionRules:
    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path else Paths().retention_rules
        blob = JsonIO.read(self.path)
        self.note: str = blob.get("_note", "")
        self.aliases: dict[str, str] = {k.strip().lower(): v for k, v in blob.get("aliases", {}).items()}
        self.rules: list[dict] = blob["rules"]
        self._index = {(r["tier"], r["risk_level"]): r for r in self.rules}

    def tier_of(self, segment: str | None, order: list[str] | None = None) -> str:
        if segment is None:
            return ValueTiers.ANY
        name = str(segment)
        if name.strip().lower() in self.aliases:
            return self.aliases[name.strip().lower()]
        if order and name in order:
            ranked = ValueTiers.RANKED
            pos = order.index(name) / max(len(order) - 1, 1)             # 0 = en düşük değerli segment, 1 = en yüksek
            return ranked[round(pos * (len(ranked) - 1))]
        return ValueTiers.ANY

    def recommend(self, segment: str | None, level: str, order: list[str] | None = None) -> dict:
        tier = self.tier_of(segment, order)
        rule = self._index.get((tier, level)) or self._index.get((ValueTiers.ANY, level)) or self._index[(ValueTiers.ANY, RiskLevels.LOW)]
        return {**rule, "segment": segment, "matched_tier": rule["tier"], "note": self.note}
