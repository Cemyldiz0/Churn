"""Dosya okuma/yazma yardımcıları. Uzantıya göre doğru okuyucuyu seçer."""
from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pandas as pd


class TableIO:
    """csv / xlsx / parquet tablolarını tek arayüzle okur ve yazar."""
    READERS = {".csv": pd.read_csv, ".tsv": lambda p, **k: pd.read_csv(p, sep="\t", **k),
               ".xlsx": pd.read_excel, ".xls": pd.read_excel, ".parquet": pd.read_parquet}

    @classmethod
    def read(cls, path: Path | str, **kwargs) -> pd.DataFrame:
        path = Path(path)
        reader = cls.READERS.get(path.suffix.lower())
        if reader is None:
            raise ValueError(f"desteklenmeyen dosya tipi: {path.suffix}")
        return reader(path, **kwargs)

    @classmethod
    def read_bytes(cls, data: bytes, filename: str) -> pd.DataFrame:
        """Yüklenen dosya (API) için: içerik + ad."""
        suffix = Path(filename).suffix.lower()
        buf = io.BytesIO(data)
        if suffix in (".xlsx", ".xls"):
            return pd.read_excel(buf)
        if suffix == ".parquet":
            return pd.read_parquet(buf)
        return pd.read_csv(buf)

    @classmethod
    def write(cls, df: pd.DataFrame, path: Path | str) -> Path:
        path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix.lower() == ".parquet":
            df.to_parquet(path, index=False)
        elif path.suffix.lower() in (".xlsx", ".xls"):
            df.to_excel(path, index=False)
        else:
            df.to_csv(path, index=False)
        return path


class JsonIO:
    @staticmethod
    def write(obj: Any, path: Path | str) -> Path:
        path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        return path

    @staticmethod
    def read(path: Path | str) -> Any:
        return json.loads(Path(path).read_text(encoding="utf-8"))
