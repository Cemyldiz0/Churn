"""
RetentionRules – segment × risk → aksiyon tablosu (JSON). Varsayım olduğu açıkça belirtilir.
Veri setindeki segment adı tabloda yoksa 'Unknown' satırları kullanılır → jenerik.
"""
from __future__ import annotations

from pathlib import Path

from ..core.helpers import JsonIO

DEFAULT_RULES_PATH = Path(__file__).with_name("default_rules.json")


class RetentionRules:
    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path else DEFAULT_RULES_PATH
        blob = JsonIO.read(self.path)
        self.note: str = blob.get("_note", "")
        self.rules: list[dict] = blob["rules"]
        self._index = {(r["segment"], r["risk_level"]): r for r in self.rules}

    def segments(self) -> list[str]:
        return sorted({r["segment"] for r in self.rules})

    def recommend(self, segment: str | None, level: str) -> dict:
        seg = segment if (segment, level) in self._index else "Unknown"
        r = self._index.get((seg, level)) or self._index[("Unknown", "Low")]
        return {**r, "matched_segment": seg, "note": self.note}
