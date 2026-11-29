"""FeatureNamer – kolon adlarını iş kullanıcısına okunur etikete çevirir; one-hot sütunlarını kaynağına bağlar."""
from __future__ import annotations

from ..core.constants import Labels
from ..core.helpers import TextHelper
from ..schemas import DatasetSchema


class FeatureNamer:
    def __init__(self, schema: DatasetSchema, categorical: list[str] | None = None) -> None:
        self.schema = schema
        self.categorical = sorted(categorical or [], key=len, reverse=True)

    def display(self, column: str) -> str:
        """Öncelik: manifest etiketi → kavramın adı → türev özelliğin adı → kolon adından üretilen etiket."""
        if column in self.schema.labels:
            return self.schema.labels[column]
        role = self.schema.role_of(column)
        if role in Labels.ROLE:
            return Labels.ROLE[role]
        return Labels.DERIVED.get(column) or TextHelper.display_name(column)

    def owner(self, transformed_col: str) -> str:
        """one-hot sütun adı -> kaynak kolon ('package_Basic 5GB' -> 'package')."""
        for c in self.categorical:
            if transformed_col.startswith(c + "_"):
                return c
        return transformed_col

    def groups(self, transformed_cols: list[str]) -> dict[str, str]:
        return {c: self.owner(c) for c in transformed_cols}
