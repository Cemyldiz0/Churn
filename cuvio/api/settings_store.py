"""SettingsStore – eşik ve aktif model gibi çalışma zamanı ayarlarının JSON kalıcılığı."""
from __future__ import annotations

from pathlib import Path

from ..core.helpers import JsonIO


class SettingsStore:
    def __init__(self, path: Path, default_model: str, threshold: float = 0.5) -> None:
        self.path = path
        self.data = {"threshold": threshold, "active_model": default_model}
        if path.exists():
            self.data.update(JsonIO.read(path))

    @property
    def threshold(self) -> float: return float(self.data["threshold"])
    @property
    def active_model(self) -> str: return self.data["active_model"]

    def update(self, **kw) -> dict:
        self.data.update({k: v for k, v in kw.items() if v is not None})
        JsonIO.write(self.data, self.path)
        return self.data
