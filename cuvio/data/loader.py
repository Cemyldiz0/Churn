"""Veri yükleme: dosya yolu veya yüklenen bayt dizisinden DataFrame."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..core.helpers import TableIO


class DataLoader:
    def __init__(self, required_columns: list[str] | None = None) -> None:
        self.required_columns = required_columns or []

    def load(self, source: Path | str) -> pd.DataFrame:
        df = TableIO.read(source)
        self._validate(df)
        return df

    def load_bytes(self, data: bytes, filename: str) -> pd.DataFrame:
        df = TableIO.read_bytes(data, filename)
        self._validate(df)
        return df

    def _validate(self, df: pd.DataFrame) -> None:
        if df.empty:
            raise ValueError("boş tablo")
        missing = [c for c in self.required_columns if c not in df.columns]
        if missing:
            raise ValueError(f"zorunlu kolon(lar) eksik: {missing}")
