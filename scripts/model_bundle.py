"""
Model paketi: eğitilmiş modeller ve işlenmiş referans veri repo'da tutulmaz, GitHub Release'e asset olarak yüklenir.

  python scripts/model_bundle.py pack     # yerel dosyalardan dist/<asset> üretir, model_bundle.json içindeki sha256'yı günceller
  python scripts/model_bundle.py fetch    # Release'ten indirir, sha256 doğrular, proje köküne açar (Docker build ve yeni klon için)

Hangi sürümün indirileceği model_bundle.json dosyasında yazar (tag, asset adı, sha256).
Repo gizliyse (private) indirme için bir GitHub token'ı gerekir: GH_TOKEN ya da GITHUB_TOKEN ortam değişkeni
(ör. GH_TOKEN=$(gh auth token)). Repo herkese açıksa token gerekmez.
İkinci bir paket de aynı araçla yönetilir: hazır eğitilmiş örnek veri setleri (dataset_seed.json). Sunucu ilk açılışta
bunları boş veri seti deposuna kopyalar, böylece Datasets sayfası dolu gelir:
  python scripts/model_bundle.py --lock dataset_seed.json pack | fetch
Yalnızca standart kütüphane kullanır: bağımlılıklar kurulmadan önce de çalışır.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
from pathlib import Path


class ModelBundle:
    LOCK_FILE = "model_bundle.json"
    MARKER = ".bundle_sha256"          # açılan paketin özeti; aynıysa yeniden indirilmez
    CHUNK = 1 << 20
    API = "https://api.github.com"
    TOKEN_ENV = ("GH_TOKEN", "GITHUB_TOKEN")

    def __init__(self, root: Path | str | None = None, lock_file: str | None = None) -> None:
        self.root = Path(root) if root else Path(__file__).resolve().parents[1]
        self.lock_path = self.root / (lock_file or self.LOCK_FILE)
        self.lock: dict = json.loads(self.lock_path.read_text(encoding="utf-8"))
        # Paket proje köküne değil bu alt klasöre açılır (ör. tohum veri setleri: çalışan data/datasets'in üzerine yazmasın)
        self.target = self.root / self.lock["extract_to"] if self.lock.get("extract_to") else self.root

    # ── yardımcılar ────────────────────────────────────────────────────────
    @property
    def paths(self) -> list[str]: return self.lock["paths"]

    @property
    def url(self) -> str:
        return f"https://github.com/{self.lock['repo']}/releases/download/{self.lock['tag']}/{self.lock['asset']}"

    @property
    def marker(self) -> Path: return self.target / self.paths[0] / self.MARKER

    @classmethod
    def sha256(cls, path: Path) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while chunk := f.read(cls.CHUNK):
                h.update(chunk)
        return h.hexdigest()

    # ── pack ───────────────────────────────────────────────────────────────
    def pack(self, out_dir: Path | str = "dist") -> Path:
        """Aynı girdiden hep aynı bayt dizisini üretir (sıralı dosyalar, sabit zaman damgası) → sha256 kararlıdır."""
        files: list[Path] = []
        for rel in self.paths:
            base = self.root / rel
            if not base.is_dir():
                raise SystemExit(f"paketlenecek klasör yok: {rel} (önce modelleri eğitin, bkz. README)")
            files += [p for p in base.rglob("*") if p.is_file() and p.name != self.MARKER and "__pycache__" not in p.parts]
        out = self.root / out_dir / self.lock["asset"]
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as gz, \
                tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tar:
            for p in sorted(files, key=lambda q: q.relative_to(self.root).as_posix()):
                info = tarfile.TarInfo(p.relative_to(self.root).as_posix())
                info.size, info.mtime, info.mode = p.stat().st_size, 0, 0o644
                with open(p, "rb") as f:
                    tar.addfile(info, f)
        self.lock["sha256"], self.lock["size"] = self.sha256(out), out.stat().st_size
        self.lock_path.write_text(json.dumps(self.lock, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{out}  ({out.stat().st_size / 1e6:.1f} MB, {len(files)} dosya)\nsha256 {self.lock['sha256']}")
        return out

    # ── fetch ──────────────────────────────────────────────────────────────
    def fetch(self, source: str | None = None, force: bool = False) -> bool:
        """source verilirse (yerel dosya ya da URL) oradan, verilmezse Release'ten alır. Güncelse False döner."""
        want = self.lock["sha256"]
        if not force and self.marker.exists() and self.marker.read_text().strip() == want:
            print(f"model paketi güncel ({self.lock['tag']})")
            return False
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / self.lock["asset"]
            src = source or self.url
            if Path(src).is_file():
                shutil.copyfile(src, archive)
            else:
                self._download(src, archive, use_release_api=source is None)
            got = self.sha256(archive)
            if got != want:
                raise SystemExit(f"sha256 uyuşmuyor: beklenen {want}, gelen {got}")
            self._extract(archive)
        self.marker.write_text(want + "\n")
        print(f"model paketi açıldı ({self.lock['tag']}): {', '.join(self.paths)}")
        return True

    def _download(self, url: str, target: Path, use_release_api: bool) -> None:
        """Token varsa Release asset'i GitHub API üzerinden (gizli repoda da çalışır), yoksa doğrudan indirme adresinden alır."""
        token = next((os.environ[k] for k in self.TOKEN_ENV if os.environ.get(k)), None)
        headers = {}
        if token and use_release_api:
            auth = {"Authorization": f"Bearer {token}", "X-GitHub-Api-Version": "2022-11-28"}
            meta_url = f"{self.API}/repos/{self.lock['repo']}/releases/tags/{self.lock['tag']}"
            with urllib.request.urlopen(urllib.request.Request(meta_url, headers={**auth, "Accept": "application/vnd.github+json"})) as r:
                assets = {a["name"]: a["url"] for a in json.load(r)["assets"]}
            if self.lock["asset"] not in assets:
                raise SystemExit(f"Release '{self.lock['tag']}' içinde '{self.lock['asset']}' yok")
            url, headers = assets[self.lock["asset"]], {**auth, "Accept": "application/octet-stream"}
        print(f"indiriliyor: {self.lock['asset']} ({self.lock['tag']})")
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers)) as r, open(target, "wb") as f:
                shutil.copyfileobj(r, f, self.CHUNK)
        except urllib.error.HTTPError as e:
            hint = "" if token else f" – repo gizliyse {' ya da '.join(self.TOKEN_ENV)} ortam değişkenine bir GitHub token'ı verin"
            raise SystemExit(f"indirilemedi (HTTP {e.code}){hint}") from None

    def _extract(self, archive: Path) -> None:
        allowed = tuple(p.rstrip("/") + "/" for p in self.paths)
        with tarfile.open(archive, "r:gz") as tar:
            members = tar.getmembers()
            bad = [m.name for m in members if not m.isfile() or not m.name.startswith(allowed)]
            if bad:
                raise SystemExit(f"pakette beklenmeyen girdi: {bad[:3]}")
            for rel in self.paths:                       # eski sürümden dosya kalmasın
                shutil.rmtree(self.target / rel, ignore_errors=True)
            self.target.mkdir(parents=True, exist_ok=True)
            tar.extractall(self.target, members=members, filter="data")


def main(argv: list[str] | None = None) -> None:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lock", default=None, help="model_bundle.json yerine başka bir paket tanımı (ör. dataset_seed.json)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pack", help="yerel dosyalardan paket üret")
    p.add_argument("--out", default="dist")
    f = sub.add_parser("fetch", help="paketi indir, doğrula, aç")
    f.add_argument("--source", default=None, help="Release yerine yerel dosya ya da başka bir URL")
    f.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    bundle = ModelBundle(lock_file=a.lock)
    bundle.pack(a.out) if a.cmd == "pack" else bundle.fetch(a.source, a.force)


if __name__ == "__main__":
    main()
