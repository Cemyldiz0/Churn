"""Metin yardımcıları: kolon adı normalizasyonu, Türkçe/ASCII indirgeme, etiket kısaltma, maskeleme."""
from __future__ import annotations

import re
import unicodedata

import pandas as pd

from ..constants import Words


class TextHelper:
    _TR = str.maketrans(*Words.TURKISH_FOLD)
    _EMAIL = re.compile(Words.EMAIL)

    # ── kolon adı ──────────────────────────────────────────────────────────
    @classmethod
    def fold(cls, text: str) -> str:
        """Türkçe karakterleri ve aksanları ASCII'ye indirger ('Şikayet' -> 'Sikayet')."""
        t = str(text).translate(cls._TR)
        return "".join(ch for ch in unicodedata.normalize("NFKD", t) if not unicodedata.combining(ch))

    @staticmethod
    def words(name: str) -> str:
        """Kolon adını okunur kelimelere çevirir: 'MonthlyCharges' / 'gecen_ay_kota_asimi' -> 'monthly charges' / 'gecen ay kota asimi'."""
        s = re.sub(r"(?<=[a-zçğıöşü])(?=[A-ZÇĞİÖŞÜ])", " ", str(name))
        s = re.sub(r"[^0-9A-Za-zçğıöşüÇĞİÖŞÜ]+", " ", s)
        return re.sub(r"\s+", " ", s).strip().lower().replace("i̇", "i")

    @classmethod
    def key(cls, name: str) -> str:
        """Karşılaştırma anahtarı: kelimelere ayır, ASCII'ye indir, boşlukları at."""
        return cls.fold(cls.words(name)).replace(" ", "")

    @classmethod
    def slug(cls, text: str, max_len: int = 40) -> str:
        """Dosya/kimlik adı: küçük harf, ASCII, alt çizgi ('Müşteri Verisi 2025' -> 'musteri_verisi_2025')."""
        return re.sub(r"[^a-z0-9]+", "_", cls.fold(text).lower()).strip("_")[:max_len]

    @staticmethod
    def display_name(column: str) -> str:
        """snake_case -> 'Snake case' (arayüz etiketi)."""
        s = column.replace("_", " ").strip()
        return s[:1].upper() + s[1:]

    # ── değerler ───────────────────────────────────────────────────────────
    @classmethod
    def positive_value(cls, values: list) -> object:
        """İki değerli bir kolonda 'olumlu/1' sayılacak değer."""
        for v in values:
            if cls.fold(str(v)).strip().lower() in Words.POSITIVE:
                return v
        return sorted(values, key=str)[-1]

    @staticmethod
    def shorten(series: pd.Series, separator: str) -> pd.Series:
        """'Youth 15GB – 15GB – 1000 SMS' -> 'Youth 15GB' (ayırıcıdan önceki ilk parça)."""
        return series.astype(str).str.split(separator, regex=False).str[0].str.strip()

    @staticmethod
    def to_number(series: pd.Series) -> pd.Series:
        """Metin olarak saklanmış sayıları çevirir ('29,85' / ' 12 ' -> 29.85 / 12); çevrilemeyen NaN olur."""
        return pd.to_numeric(series.astype(str).str.replace(",", ".", regex=False).str.strip(), errors="coerce")

    # ── gizlilik ───────────────────────────────────────────────────────────
    @classmethod
    def mask(cls, value, max_len: int = 40) -> str:
        """Örnek değeri LLM'e göndermeden önce maskeler: e-posta ve uzun rakam dizileri gizlenir, uzun metin kesilir."""
        s = cls._EMAIL.sub("<email>", str(value))
        s = re.sub(r"\d{5,}", lambda m: "#" * len(m.group()), s)      # telefon / kimlik / kart benzeri uzun sayılar
        return s[:max_len]
