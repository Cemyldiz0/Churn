"""Ortam değişkeni yardımcıları: (ad, varsayılan) çiftini okuma ve .env dosyasını yükleme."""
from __future__ import annotations

import os
from pathlib import Path


class EnvHelper:
    @staticmethod
    def get(spec: tuple[str, str]) -> str:
        """Env sabitlerindeki (ad, varsayılan) çiftini okur."""
        name, default = spec
        return os.getenv(name, default)

    @staticmethod
    def load_dotenv(env_file: Path | str | None = None) -> None:
        """Çalışma dizinindeki (ya da verilen) .env dosyasını ortam değişkenlerine ekler; var olanı ezmez."""
        p = Path(env_file) if env_file else Path.cwd() / ".env"
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())
