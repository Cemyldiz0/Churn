"""
Runtime – hangi veri seti aktif? AppState onu yükler.

  aktif yüklenmiş veri seti varsa  -> data/datasets/<id>/{processed,models,runtime}
  yoksa                            -> gömülü veri seti: data/processed/v2 + artifacts/models/<ad>
  o da yoksa                       -> state None; analitik uçlar 503 döner, Datasets uçları çalışır
"""
from __future__ import annotations

from dataclasses import replace

from fastapi import FastAPI

from ..datasets import DatasetStore
from .config import ApiConfig
from .state import AppState


class Runtime:
    @staticmethod
    def config_for(base: ApiConfig, store: DatasetStore, ds_id: str) -> ApiConfig:
        return replace(base, dataset=ds_id, dataset_id=ds_id, dataset_dir=store.dir(ds_id), processed_dir=store.processed_dir(ds_id),
                       models_dir=store.models_dir(ds_id), runtime_dir=store.runtime_dir(ds_id))

    @classmethod
    def load(cls, app: FastAPI, ds_id: str | None = None, remember: bool = True) -> AppState | None:
        """ds_id verilirse o veri setini, verilmezse kayıtlı aktif olanı (yoksa gömülü olanı) yükler."""
        base: ApiConfig = app.state.base_cfg
        store: DatasetStore = app.state.datasets
        app.state.load_error = None
        target = ds_id or (store.active() or {}).get("id")
        try:
            app.state.cuvio = AppState(cls.config_for(base, store, target) if target else base)
            if remember and ds_id:
                store.set_active(ds_id)
        except Exception as e:
            if ds_id:                      # açıkça istenen veri seti yüklenemedi: mevcut durumu bozma
                raise
            app.state.cuvio = None
            app.state.load_error = str(e)[:300]
            if target:                     # kayıtlı aktif veri seti bozuksa gömülü olana düş
                store.set_active(None)
                return cls.load(app)
        return app.state.cuvio

    @classmethod
    def use_builtin(cls, app: FastAPI) -> AppState | None:
        app.state.datasets.set_active(None)
        return cls.load(app)
