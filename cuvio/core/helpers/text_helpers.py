"""Metin yardımcıları: kolon adı normalizasyonu, metin kısaltma, okunabilir etiket."""
from __future__ import annotations

import re

import pandas as pd


class TextHelper:
    @staticmethod
    def normalize_name(name: str) -> str:
        return re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")

    @staticmethod
    def shorten(series: pd.Series, separator: str) -> pd.Series:
        """'Youth 15GB – 15GB – 1000 SMS' -> 'Youth 15GB' (ayırıcıdan önceki ilk parça)."""
        return series.astype(str).str.split(separator, regex=False).str[0].str.strip()

    @staticmethod
    def strip_parenthetical(series: pd.Series) -> pd.Series:
        """'Gold (C) (Active Profitable Customer)' -> 'Gold'"""
        return series.astype(str).str.split(" (", regex=False).str[0].str.strip()

    @staticmethod
    def display_name(column: str) -> str:
        """snake_case -> 'Snake case' (arayüz etiketi)."""
        s = column.replace("_", " ").strip()
        return s[:1].upper() + s[1:]
