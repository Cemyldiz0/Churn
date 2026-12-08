"""Tohum veri setleri: boş depo bir kez doldurulur; dolu ya da daha önce tohumlanmış depoya dokunulmaz."""
import sqlite3

from cuvio.datasets.seed import MARKER, seed_datasets

SCHEMA = "CREATE TABLE datasets (id TEXT PRIMARY KEY, name TEXT)"


def _store(root, ids):
    root.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(root / "registry.db") as c:
        c.execute(SCHEMA)
        c.executemany("INSERT INTO datasets VALUES (?, ?)", [(i, i) for i in ids])
    for i in ids:
        (root / i).mkdir()
        (root / i / "manifest.json").write_text("{}")


def _ids(root):
    with sqlite3.connect(root / "registry.db") as c:
        return [r[0] for r in c.execute("SELECT id FROM datasets ORDER BY id")]


def test_empty_store_is_filled_once(tmp_path):
    seed, target = tmp_path / "seed", tmp_path / "datasets"
    _store(seed, ["a", "b"])
    _store(target, [])                                   # sunucudaki durum: kayıt dosyası var ama boş
    assert seed_datasets(seed, target) is True
    assert _ids(target) == ["a", "b"] and (target / "a" / "manifest.json").exists() and (target / MARKER).exists()
    with sqlite3.connect(target / "registry.db") as c:   # kullanıcı hepsini silerse yeniden gelmez
        c.execute("DELETE FROM datasets")
    assert seed_datasets(seed, target) is False and _ids(target) == []


def test_existing_datasets_are_left_alone(tmp_path):
    seed, target = tmp_path / "seed", tmp_path / "datasets"
    _store(seed, ["a"])
    _store(target, ["mine"])
    assert seed_datasets(seed, target) is False and _ids(target) == ["mine"]


def test_no_seed_is_a_noop(tmp_path):
    assert seed_datasets(None, tmp_path / "d") is False
    assert seed_datasets(tmp_path / "missing", tmp_path / "d") is False
    assert not (tmp_path / "d").exists()
