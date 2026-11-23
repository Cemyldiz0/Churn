"""
DatasetStore – yüklenen veri setlerinin kaydı (SQLite) ve dosya düzeni.

  data/datasets/registry.db          kayıtlar: kimlik, ad, durum, aktiflik, iş ilerlemesi
  data/datasets/<id>/raw.<uzantı>    yüklenen dosya (dokunulmaz)
  data/datasets/<id>/profile.json    kolon profili
  data/datasets/<id>/manifest.json   NLP taslağı → kullanıcı onayı
  data/datasets/<id>/analysis.json   NLP raporu (katman durumu, düşük güvenli kolonlar)
  data/datasets/<id>/processed/      temiz + özellikli parquet, temizleyici/özellik durumu
  data/datasets/<id>/models/         eğitilmiş modeller, metrics.json, explain_*.json

Durumlar: uploaded → analyzed (taslak manifest) → approved → training → trained | failed
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pandas as pd

from ..core.helpers import JsonIO, TableIO
from ..core.manifest import Manifest
from ..nlp.profile import fold

_SCHEMA = """CREATE TABLE IF NOT EXISTS datasets (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, filename TEXT NOT NULL, rows INTEGER, columns INTEGER,
    status TEXT NOT NULL, target TEXT, active INTEGER NOT NULL DEFAULT 0, job TEXT, error TEXT,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"""
ALLOWED = (".xlsx", ".xls", ".csv", ".tsv", ".parquet")


class DatasetStore:
    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._db = self.root / "registry.db"
        self._lock = threading.Lock()
        with self._conn() as c:
            c.execute(_SCHEMA)

    @contextmanager
    def _conn(self):
        # sqlite3'ün kendi 'with'i yalnızca commit eder, bağlantıyı kapatmaz; burada ikisi de yapılır
        c = sqlite3.connect(self._db, timeout=10)
        c.row_factory = sqlite3.Row
        try:
            yield c
            c.commit()
        finally:
            c.close()

    # ── yollar ─────────────────────────────────────────────────────────────
    def dir(self, ds_id: str) -> Path: return self.root / ds_id
    def processed_dir(self, ds_id: str) -> Path: return self.dir(ds_id) / "processed"
    def models_dir(self, ds_id: str) -> Path: return self.dir(ds_id) / "models"
    def runtime_dir(self, ds_id: str) -> Path: return self.dir(ds_id) / "runtime"
    def manifest_path(self, ds_id: str) -> Path: return self.dir(ds_id) / "manifest.json"

    def raw_path(self, ds_id: str) -> Path:
        hits = sorted(self.dir(ds_id).glob("raw.*"))
        if not hits:
            raise FileNotFoundError(f"ham dosya yok: {ds_id}")
        return hits[0]

    # ── kayıt ──────────────────────────────────────────────────────────────
    def create(self, data: bytes, filename: str, name: str | None = None) -> dict:
        suffix = Path(filename).suffix.lower()
        if suffix not in ALLOWED:
            raise ValueError(f"desteklenmeyen dosya tipi: {suffix or '(yok)'} — izin verilenler: {', '.join(ALLOWED)}")
        df = TableIO.read_bytes(data, filename)            # okunamıyorsa burada patlar, kayıt oluşmaz
        if df.empty or df.shape[1] < 2:
            raise ValueError("tablo boş ya da tek kolonlu")
        stem = re.sub(r"[^a-z0-9]+", "_", fold(Path(filename).stem).lower()).strip("_")[:40] or "dataset"
        ds_id = f"{stem}_{uuid.uuid4().hex[:6]}"
        d = self.dir(ds_id); d.mkdir(parents=True)
        (d / f"raw{suffix}").write_bytes(data)
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock, self._conn() as c:
            c.execute("INSERT INTO datasets (id,name,filename,rows,columns,status,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?)",
                      (ds_id, name or Path(filename).stem, filename, len(df), df.shape[1], "uploaded", now, now))
        return self.get(ds_id)

    def get(self, ds_id: str) -> dict:
        with self._conn() as c:
            r = c.execute("SELECT * FROM datasets WHERE id=?", (ds_id,)).fetchone()
        if r is None:
            raise KeyError(ds_id)
        return self._row(r)

    def list(self) -> list[dict]:
        with self._conn() as c:
            return [self._row(r) for r in c.execute("SELECT * FROM datasets ORDER BY created_at DESC").fetchall()]

    def update(self, ds_id: str, **fields) -> dict:
        if "job" in fields and fields["job"] is not None:
            fields["job"] = json.dumps(fields["job"], ensure_ascii=False)
        fields["updated_at"] = datetime.now().isoformat(timespec="seconds")
        with self._lock, self._conn() as c:
            c.execute(f"UPDATE datasets SET {', '.join(f'{k}=?' for k in fields)} WHERE id=?", (*fields.values(), ds_id))
        return self.get(ds_id)

    def set_active(self, ds_id: str | None) -> None:
        with self._lock, self._conn() as c:
            c.execute("UPDATE datasets SET active=0")
            if ds_id:
                c.execute("UPDATE datasets SET active=1 WHERE id=?", (ds_id,))

    def active(self) -> dict | None:
        with self._conn() as c:
            r = c.execute("SELECT * FROM datasets WHERE active=1").fetchone()
        return self._row(r) if r else None

    def delete(self, ds_id: str) -> None:
        import shutil
        self.get(ds_id)
        with self._lock, self._conn() as c:
            c.execute("DELETE FROM datasets WHERE id=?", (ds_id,))
        shutil.rmtree(self.dir(ds_id), ignore_errors=True)

    @staticmethod
    def _row(r: sqlite3.Row) -> dict:
        d = dict(r)
        d["active"] = bool(d["active"])
        d["job"] = json.loads(d["job"]) if d["job"] else None
        return d

    # ── içerik ─────────────────────────────────────────────────────────────
    def load_raw(self, ds_id: str) -> pd.DataFrame:
        df = TableIO.read(self.raw_path(ds_id))
        return df.set_axis([str(c) for c in df.columns], axis=1)

    def manifest(self, ds_id: str) -> Manifest:
        p = self.manifest_path(ds_id)
        if not p.exists():
            raise FileNotFoundError("manifest yok; önce analiz çalıştırın")
        return Manifest.from_json(p)

    def save_manifest(self, ds_id: str, manifest: Manifest) -> None:
        manifest.to_json(self.manifest_path(ds_id))
        for stale in ("charts.json",):                 # manifest değişince türetilmiş önbellekler geçersiz
            (self.dir(ds_id) / stale).unlink(missing_ok=True)

    def read_json(self, ds_id: str, name: str) -> dict | None:
        p = self.dir(ds_id) / name
        return JsonIO.read(p) if p.exists() else None

    def write_json(self, ds_id: str, name: str, obj) -> None:
        JsonIO.write(obj, self.dir(ds_id) / name)
