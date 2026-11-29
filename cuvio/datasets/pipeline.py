"""
DatasetPipeline – bir veri setinin uçtan uca yaşam döngüsü.

  analyze(id)  : ham tablo → profil + NLP → TASLAK manifest (profile.json, manifest.json, analysis.json)
  train(id)    : ONAYLI manifest → şema → temizlik → özellik → eğitim → SHAP → segmentasyon
                 çıktılar data/datasets/<id>/processed ve /models altına; ilerleme yüzde olarak bildirilir
  start_training(id) : train()'i arka plan iş parçacığında çalıştırır; durum DatasetStore'da izlenir

Kolon kararlarının TEK kaynağı manifest'tir; bu dosyada hiçbir kolon adı geçmez.
"""
from __future__ import annotations

import threading
import traceback
from collections.abc import Callable
from datetime import datetime

from ..core.config import Paths, Settings
from ..core.constants import DatasetStatus, Experiments, Files
from ..core.helpers import JsonIO
from ..data.cleaner import DataCleaner
from ..data.profiler import DataProfiler
from ..features.builder import FeatureBuilder
from ..nlp.analyzer import ColumnAnalyzer
from ..schemas import Manifest
from .store import DatasetStore

Progress = Callable[[int, str], None]


class DatasetPipeline:
    _analyzer: ColumnAnalyzer | None = None          # embedding modeli bir kez yüklensin
    _analyzer_lock = threading.Lock()

    def __init__(self, store: DatasetStore, settings: Settings | None = None) -> None:
        self.store = store
        self.settings = settings or Settings.load()
        self._threads: dict[str, threading.Thread] = {}

    def settings_for(self, ds_id: str) -> Settings:
        """Genel ayarlar + (varsa) veri setine özel data/datasets/<id>/settings.json."""
        return self.settings.with_file(self.store.dir(ds_id) / Files.DATASET_SETTINGS)

    def analyzer(self, settings: Settings | None = None) -> ColumnAnalyzer:
        """Genel ayarlarla çalışan analizör paylaşılır (embedding bir kez hesaplanır); özel ayarlı veri seti kendininkini kurar."""
        if settings is not None and settings != self.settings:
            return ColumnAnalyzer(settings=settings)
        cls = type(self)
        with cls._analyzer_lock:
            if cls._analyzer is None or cls._analyzer.settings != self.settings:
                cls._analyzer = ColumnAnalyzer(settings=self.settings)
            return cls._analyzer

    def layer_status(self) -> dict | None:
        """NLP katmanlarının durumu; analizör henüz yüklenmediyse None (yüklemek embedding modelini indirir/açar)."""
        return type(self)._analyzer.layer_status() if type(self)._analyzer else None

    # ── Faz 1-2: profil + NLP ──────────────────────────────────────────────
    def analyze(self, ds_id: str, target: str | None = None, use_llm: bool = True) -> Manifest:
        df = self.store.load_raw(ds_id)
        manifest, report = self.analyzer(self.settings_for(ds_id)).analyze(df, ds_id, target=target, use_llm=use_llm)
        self.store.write_json(ds_id, Files.PROFILE, report.pop("profile"))
        self.store.write_json(ds_id, Files.ANALYSIS, report)
        self.store.save_manifest(ds_id, manifest)
        self.store.update(ds_id, status=DatasetStatus.ANALYZED, target=manifest.target["column"], error=None)
        return manifest

    # ── Faz 3: eğitim ──────────────────────────────────────────────────────
    def train(self, ds_id: str, compare: bool = False, quick: bool = False, explain: bool = True,
              progress: Progress | None = None) -> dict:
        say = progress or (lambda pct, step: None)
        manifest = self.store.manifest(ds_id)
        if not manifest.approved:
            raise ValueError("manifest onaylanmamış; önce Kolon İnceleme ekranında onaylayın")
        settings = self.settings_for(ds_id)
        processed, models = self.store.processed_dir(ds_id), self.store.models_dir(ds_id)
        processed.mkdir(parents=True, exist_ok=True); models.mkdir(parents=True, exist_ok=True)
        log: list[str] = []
        keep = lambda msg: log.append(str(msg))

        say(3, "Veri okunuyor")
        df = self.store.load_raw(ds_id)
        schema = manifest.to_schema()

        say(10, "Temizlik (manifest kurallarıyla)")
        cleaner = DataCleaner(schema, settings)
        clean = cleaner.fit_transform(df)
        clean.to_parquet(processed / Files.CLEAN, index=False)
        cleaner.save(processed / Files.CLEANER_STATE)
        schema.to_json(processed / Files.SCHEMA)

        say(18, "İstatistiksel sinyal testleri")
        try:
            JsonIO.write(DataProfiler(schema, settings).run(clean).to_dict(), processed / Files.PROFILE)
        except Exception as e:                       # testler raporlama içindir; eğitimi durdurmaz
            keep(f"[uyarı] sinyal testleri atlandı: {e}")

        say(25, "Özellik üretimi")
        builder = FeatureBuilder(schema, settings=settings)
        feats = builder.fit_transform(clean)
        feats.to_parquet(processed / Files.FEATURES, index=False)
        builder.save(processed / Files.BUILDER_STATE)
        JsonIO.write({"produced": builder.produced(), "skipped": builder.skipped(),
                      "experiments": {e: len(builder.feature_columns(feats, e)) for e in Experiments.ALL}},
                     processed / Files.FEATURE_SUMMARY)

        say(32, "Model eğitimi")
        from ..modeling.service import ModelingService
        state = {"pct": 32}
        def model_log(msg):
            keep(msg)
            if str(msg).startswith("  "):            # her eğitilen model için ilerlet
                state["pct"] = min(72, state["pct"] + (4 if compare else 13)); say(state["pct"], "Model eğitimi")
        paths = Paths()
        metrics = ModelingService(paths, settings).run(processed, compare=compare, quick=quick, mlflow=False,
                                                            log=model_log, models_dir=models)

        if explain:
            say(75, "Açıklanabilirlik (SHAP)")
            try:
                from ..explain.service import ExplainService
                ExplainService(paths, settings).run(processed, log=keep, models_dir=models)
            except Exception as e:
                keep(f"[uyarı] SHAP atlandı: {e}")
            say(92, "Segmentasyon")
            try:
                from ..segmentation.service import SegmentationService
                SegmentationService(paths, settings).run(processed, log=keep, models_dir=models)
            except Exception as e:                   # kümeleme için yeterli sayısal kavram yoksa atlanır
                keep(f"[bilgi] segmentasyon atlandı: {e}")

        summary = {"dataset": ds_id, "trained_at": datetime.now().isoformat(timespec="seconds"),
                   "rows": int(len(feats)), "features_produced": builder.produced(), "features_skipped": builder.skipped(),
                   "clean_report": cleaner.report.to_dict(),
                   "registry": {k: {"algorithm": v["algorithm"], "experiment": v["experiment"], "test": v["test"]} for k, v in metrics["registry"].items()},
                   "log": log[-80:]}
        self.store.write_json(ds_id, Files.TRAINING, summary)
        say(100, "Tamamlandı")
        return summary

    # ── arka plan işi ──────────────────────────────────────────────────────
    def start_training(self, ds_id: str, on_done: Callable[[str], None] | None = None, **opts) -> dict:
        t = self._threads.get(ds_id)
        if t and t.is_alive():
            raise RuntimeError("bu veri seti için eğitim zaten sürüyor")
        if not self.store.manifest(ds_id).approved:
            raise ValueError("manifest onaylanmamış")
        job = {"state": "running", "percent": 0, "step": "Sırada", "started_at": datetime.now().isoformat(timespec="seconds")}
        self.store.update(ds_id, status=DatasetStatus.TRAINING, job=job, error=None)

        def progress(pct: int, step: str) -> None:
            job.update(percent=int(pct), step=step)
            self.store.update(ds_id, job=job)

        def run() -> None:
            try:
                summary = self.train(ds_id, progress=progress, **opts)
                job.update(state="done", percent=100, step="Tamamlandı", finished_at=datetime.now().isoformat(timespec="seconds"),
                           registry=summary["registry"])
                self.store.update(ds_id, status=DatasetStatus.TRAINED, job=job)
                if on_done:
                    on_done(ds_id)
            except Exception as e:
                job.update(state="failed", step="Hata", error=str(e)[:500], finished_at=datetime.now().isoformat(timespec="seconds"))
                self.store.update(ds_id, status=DatasetStatus.FAILED, job=job, error=str(e)[:500])
                self.store.write_json(ds_id, Files.TRAINING_ERROR, {"error": str(e), "traceback": traceback.format_exc()})

        t = threading.Thread(target=run, name=f"train-{ds_id}", daemon=True)
        self._threads[ds_id] = t
        t.start()
        return job
