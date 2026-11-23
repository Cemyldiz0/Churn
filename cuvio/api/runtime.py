"""
Çalışma zamanı: hangi veri seti aktif? AppState onu yükler.

  aktif yüklenmiş veri seti varsa  -> data/datasets/<id>/{processed,models,runtime}
  yoksa                            -> gömülü (legacy) veri seti: data/processed/v2 + artifacts/models/<ad>
  o da yoksa                       -> state None; analitik uçlar 503 döner, Datasets uçları çalışır
"""
from __future__ import annotations

from dataclasses import replace

from fastapi import FastAPI

from ..datasets import DatasetStore
from .config import ApiConfig
from .state import AppState


def config_for(base: ApiConfig, store: DatasetStore, ds_id: str) -> ApiConfig:
    return replace(base, dataset=ds_id, dataset_id=ds_id, processed_dir=store.processed_dir(ds_id),
                   models_dir=store.models_dir(ds_id), runtime_dir=store.runtime_dir(ds_id))


def load_state(app: FastAPI, ds_id: str | None = None, remember: bool = True) -> AppState | None:
    """ds_id verilirse o veri setini, verilmezse kayıtlı aktif olanı (yoksa gömülü olanı) yükler."""
    base: ApiConfig = app.state.base_cfg
    store: DatasetStore = app.state.datasets
    app.state.load_error = None
    target = ds_id or ((store.active() or {}).get("id") if ds_id is None else None)
    try:
        app.state.cuvio = AppState(config_for(base, store, target) if target else base)
        if remember and ds_id:
            store.set_active(ds_id)
    except Exception as e:
        if ds_id:                      # açıkça istenen veri seti yüklenemedi: mevcut durumu bozma
            raise
        app.state.cuvio = None
        app.state.load_error = str(e)[:300]
        if target:                     # kayıtlı aktif veri seti bozuksa gömülü olana düş
            store.set_active(None)
            return load_state(app)
    return app.state.cuvio


def use_builtin(app: FastAPI) -> AppState | None:
    app.state.datasets.set_active(None)
    return load_state(app)
