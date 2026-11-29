"""
ManifestEditor – Kolon İnceleme ekranındaki kullanıcı düzeltmelerini manifest'e işler ve manifest'in
arayüze giden özetini üretir. Geçersiz düzeltmede ValueError atar (API bunu 422'ye çevirir).
"""
from __future__ import annotations

from ..core.config import Settings
from ..core.constants import ColumnRoles, ColumnWarnings, Concepts, Sources
from ..schemas import ColumnSpec, Manifest, Ontology
from ..schemas.api import ColumnEdit, ManifestEdit


class ManifestEditor:
    def __init__(self, ontology: Ontology, settings: Settings | None = None) -> None:
        self.ontology = ontology
        self.settings = settings or Settings()

    # ── görünüm ────────────────────────────────────────────────────────────
    def view(self, m: Manifest, analysis: dict | None) -> dict:
        return {"manifest": m.to_dict(), "errors": m.validate(set(self.ontology.ids())), "analysis": analysis,
                "summary": {"roles": {r: len(m.by_role(r)) for r in ColumnRoles.ALL if m.by_role(r)},
                            "in_model": len([c for c in m.columns if c.use_in_model]),
                            "low_confidence": [c.name for c in m.columns if c.confidence < self.settings.low_confidence],
                            "warnings": {c.name: c.warnings for c in m.columns if c.warnings},
                            "concepts": m.concepts()}}

    # ── düzeltme ───────────────────────────────────────────────────────────
    def apply(self, m: Manifest, body: ManifestEdit, profile: dict | None) -> list[str]:
        """Düzeltmeleri işler; değişen kolonlar kaynak='user', güven=1 olur. Dönen: değişen kolon adları."""
        profiles = {p["name"]: p for p in (profile or {}).get("column_profiles", [])}
        changed = []
        for e in body.columns:
            try:
                c = m.col(e.name)
            except KeyError:
                raise ValueError(f"manifest'te böyle bir kolon yok: {e.name}")
            before = self._snapshot(c)
            if e.role is not None:
                self._set_role(m, c, e, profiles)
            if e.concept is not None:
                if e.concept and e.concept not in self.ontology.concepts:
                    raise ValueError(f"bilinmeyen kavram: {e.concept}")
                c.concept = e.concept or None
                cd = self.ontology.get(c.concept)
                c.derived = bool(cd and cd.derived) if e.derived is None else c.derived
            if e.use_in_model is not None:
                c.use_in_model = e.use_in_model and c.role in ColumnRoles.MODEL
            if e.label is not None and e.label.strip():
                c.label = e.label.strip()
            if e.derived is not None:
                c.derived = e.derived
            if e.positive_value is not None:
                c.positive_value = e.positive_value
            if before != self._snapshot(c):
                c.source, c.confidence = Sources.USER, 1.0
                c.reason = "kullanıcı tarafından düzeltildi" + (f" (önceki: {before[0]}" + (f"/{before[1]}" if before[1] else "") + ")")
                changed.append(c.name)
        if body.target_positive is not None:
            m.target["positive"] = body.target_positive
            changed.append(m.target["column"])
        m.normalize()
        return changed

    @staticmethod
    def _snapshot(c: ColumnSpec) -> tuple:
        return (c.role, c.concept, c.use_in_model, c.label, c.derived, c.positive_value)

    @staticmethod
    def _positive_hint(profiles: dict, column: str, default=None):
        return profiles.get(column, {}).get("hints", {}).get("positive_value", default)

    def _set_role(self, m: Manifest, c: ColumnSpec, e: ColumnEdit, profiles: dict) -> None:
        R = ColumnRoles
        if e.role not in R.ALL:
            raise ValueError(f"geçersiz rol: {e.role}")
        if e.role == R.TARGET and c.role != R.TARGET:
            n_unique = profiles.get(c.name, {}).get("n_unique")
            if n_unique != 2:
                raise ValueError(f"'{c.name}' hedef olamaz: ikili değil ({n_unique} farklı değer)")
            for old in m.by_role(R.TARGET):                      # eski hedef sıradan bir ikili kolona döner
                old.role, old.use_in_model, old.concept, old.source = R.BINARY, True, None, Sources.USER
                if old.dtype == "object":
                    old.positive_value = str(self._positive_hint(profiles, old.name))
            m.target = {"column": c.name, "positive": self._positive_hint(profiles, c.name)}
            c.concept = Concepts.CHURN_LABEL
        c.role = e.role
        if e.use_in_model is None:
            c.use_in_model = e.role in R.MODEL and ColumnWarnings.REDUNDANT not in c.warnings
        else:
            c.use_in_model = e.use_in_model
        if e.role == R.BINARY and c.dtype == "object" and not c.positive_value:
            c.positive_value = str(self._positive_hint(profiles, c.name, ""))
