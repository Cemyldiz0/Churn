"""ApiConfig – ortam değişkenlerinden okunan servis yapılandırması (hangi veri seti, hangi klasörler)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from ..core.config import Paths
from ..core.constants import Env
from ..core.helpers import EnvHelper

EnvHelper.load_dotenv()          # .env buradaki varsayılanlardan önce okunmalı (oturum parolası, klasörler)


@dataclass(frozen=True)
class ApiConfig:
    paths: Paths = field(default_factory=Paths)
    dataset: str = EnvHelper.get(Env.DATASET)                                   # gömülü veri setinin adı
    processed_dir: Path = Path(EnvHelper.get(Env.PROCESSED))
    rules_path: Path | None = Path(os.environ[Env.RULES]) if os.getenv(Env.RULES) else None    # None = schemas/retention_rules.json
    runtime_dir: Path = Path(EnvHelper.get(Env.RUNTIME))
    datasets_dir: Path = Path(EnvHelper.get(Env.DATASETS))                      # yüklenen veri setleri (registry.db + <id>/)
    datasets_seed_dir: Path | None = Path(os.environ[Env.DATASETS_SEED]) if os.getenv(Env.DATASETS_SEED) else None    # None = tohumlama yok
    models_dir: Path | None = None            # verilirse modeller buradan okunur (yüklenen veri setleri için)
    dataset_id: str | None = None             # aktif yüklenmiş veri seti; None = gömülü veri seti
    dataset_dir: Path | None = None           # yüklenen veri setinin klasörü (ona özel settings.json burada aranır)
    auth_user: str = EnvHelper.get(Env.AUTH_USER)
    auth_password: str | None = os.getenv(Env.AUTH_PASSWORD) or None             # None = oturum kapalı
    cors_origins: tuple[str, ...] = tuple(EnvHelper.get(Env.CORS).split(","))

    @property
    def settings_file(self) -> Path: return self.runtime_dir / "settings.json"
    @property
    def jobs_dir(self) -> Path: return self.runtime_dir / "jobs"
