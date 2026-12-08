"""
Tohum veri setleri: imajla birlikte gelen hazır eğitilmiş veri setlerini boş depoya bir kez kopyalar.

Depo (data/datasets) sunucuda kalıcı bir volume'dur ve ilk kurulumda boştur. Tohum klasörü verilmişse ve depoda hiç
veri seti yoksa içerik oraya kopyalanır; böylece Datasets sayfası yükleme ve eğitim beklemeden dolu gelir.
Depoda veri seti varsa ya da daha önce tohumlanmışsa dokunulmaz: kullanıcının yüklediği ya da sildiği şeyler geri gelmez.
"""
from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

REGISTRY = "registry.db"
MARKER = ".seeded"


def _dataset_count(root: Path) -> int:
    db = root / REGISTRY
    if not db.exists():
        return 0
    try:
        with sqlite3.connect(db) as c:
            return c.execute("SELECT COUNT(*) FROM datasets").fetchone()[0]
    except sqlite3.Error:        # tablo henüz yok
        return 0


def seed_datasets(seed_dir: Path | str | None, datasets_dir: Path | str) -> bool:
    """Kopyalama yapıldıysa True döner."""
    if not seed_dir:
        return False
    seed, target = Path(seed_dir), Path(datasets_dir)
    if not (seed / REGISTRY).exists() or (target / MARKER).exists() or _dataset_count(target) > 0:
        return False
    target.mkdir(parents=True, exist_ok=True)
    for item in seed.iterdir():
        if item.name.startswith("."):          # paket işareti gibi yardımcı dosyalar
            continue
        dest = target / item.name
        if item.is_dir():
            shutil.copytree(item, dest, dirs_exist_ok=True)
        else:
            shutil.copy2(item, dest)
    (target / MARKER).write_text("seeded\n", encoding="utf-8")
    return True
