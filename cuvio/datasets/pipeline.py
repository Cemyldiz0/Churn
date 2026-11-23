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
from datetime import datetime
from typing import Callable

from ..core.config import Paths, Settings
from ..core.helpers import JsonIO
from ..core.manifest import Manifest
from ..data.cleaner import DataCleaner
from ..data.profiler import DataProfiler
from ..data.service import DataService
from ..features.builder import FeatureBuilder
from ..features.service import FeatureService
from ..nlp.analyzer import ColumnAnalyzer
from .store import DatasetStore

Progress = Callable[[int, str], None]


class DatasetPipeline:
    _analyzer: ColumnAnalyzer | None = None          # embedding modeli bir kez yüklensin
    _analyzer_lock = threading.Lock()

    def __init__(self, store: DatasetStore, settings: Settings | None = None) -> None:
        self.store = store
        self.settings = settings or Settings()
        self._threads: dict[str, threading.Thread] = {}

    @classmethod
    def analyzer(cls) -> ColumnAnalyzer:
        with cls._analyzer_lock:
            if cls._analyzer is None:
                cls._analyzer = ColumnAnalyzer()
            return cls._analyzer

    # ── Faz 1-2: profil + NLP ──────────────────────────────────────────────
    def analyze(self, ds_id: str, target: str | None = None, use_llm: bool = True) -> Manifest:
        df = self.store.load_raw(ds_id)
        manifest, report = self.analyzer().analyze(df, ds_id, target=target, use_llm=use_llm)
        self.store.write_json(ds_id, "profile.json", report.pop("profile"))
        self.store.write_json(ds_id, "analysis.json", report)
        self.store.save_manifest(ds_id, manifest)
        self.store.update(ds_id, status="analyzed", target=manifest.target["column"], error=None)
        return manifest

    # ── Faz 3: eğitim ──────────────────────────────────────────────────────
    def train(self, ds_id: str, compare: bool = False, quick: bool = False, explain: bool = True,
              progress: Progress | None = None) -> dict:
        say = progress or (lambda pct, step: None)
        manifest = self.store.manifest(ds_id)
        if manifest.status != "approved":
            raise ValueError("manifest onaylanmamış; önce Kolon İnceleme ekranında onaylayın")
        processed, models = self.store.processed_dir(ds_id), self.store.models_dir(ds_id)
        processed.mkdir(parents=True, exist_ok=True); models.mkdir(parents=True, exist_ok=True)
        log: list[str] = []
        keep = lambda msg: log.append(str(msg))

        say(3, "Veri okunuyor")
        df = self.store.load_raw(ds_id)
        schema = manifest.to_schema()

        say(10, "Temizlik (manifest kurallarıyla)")
        cleaner = DataCleaner(schema, self.settings)
        clean = cleaner.fit_transform(df)
        clean.to_parquet(processed / DataService.CLEAN_FILE, index=False)
        cleaner.save(processed / DataService.CLEANER_FILE)
        schema.to_json(processed / DataService.SCHEMA_FILE)

        say(18, "İstatistiksel sinyal testleri")
        try:
            prof = DataProfiler(schema, self.settings).run(clean)
            JsonIO.write({"overview": prof.overview, "feature_tests": prof.feature_tests.to_dict(orient="records"),
                          "multicollinearity": prof.multicollinearity}, processed / DataService.PROFILE_FILE)
        except Exception as e:                       # testler raporlama içindir; eğitimi durdurmaz
            keep(f"[uyarı] sinyal testleri atlandı: {e}")

        say(25, "Özellik üretimi")
        builder = FeatureBuilder(schema)
        feats = builder.fit_transform(clean)
        feats.to_parquet(processed / FeatureService.FEATURES_FILE, index=False)
        builder.save(processed / FeatureService.BUILDER_FILE)
        JsonIO.write({"produced": builder.produced(), "skipped": builder.skipped(),
                      "experiments": {e: len(builder.feature_columns(feats, e)) for e in FeatureBuilder.EXPERIMENTS}},
                     processed / FeatureService.SUMMARY_FILE)

        say(32, "Model eğitimi")
        from ..modeling.service import ModelingService
        state = {"pct": 32}
        def model_log(msg):
            keep(msg)
            if str(msg).startswith("  "):            # her eğitilen model için ilerlet
                state["pct"] = min(72, state["pct"] + (4 if compare else 13)); say(state["pct"], "Model eğitimi")
        paths = Paths()
        metrics = ModelingService(paths, self.settings).run(processed, compare=compare, quick=quick, mlflow=False,
                                                            log=model_log, models_dir=models)

        if explain:
            say(75, "Açıklanabilirlik (SHAP)")
            try:
                from ..explain.service import ExplainService
                ExplainService(paths, self.settings).run(processed, log=keep, models_dir=models)
            except Exception as e:
                keep(f"[uyarı] SHAP atlandı: {e}")
            say(92, "Segmentasyon")
            try:
                from ..segmentation.service import SegmentationService
                SegmentationService(paths, self.settings).run(processed, log=keep, models_dir=models)
            except Exception as e:                   # kümeleme için yeterli sayısal kavram yoksa atlanır
                keep(f"[bilgi] segmentasyon atlandı: {e}")

        summary = {"dataset": ds_id, "trained_at": datetime.now().isoformat(timespec="seconds"),
                   "rows": int(len(feats)), "features_produced": builder.produced(), "features_skipped": builder.skipped(),
                   "clean_report": cleaner.report.to_dict(),
                   "registry": {k: {"algorithm": v["algorithm"], "experiment": v["experiment"], "test": v["test"]} for k, v in metrics["registry"].items()},
                   "log": log[-80:]}
        self.store.write_json(ds_id, "training.json", summary)
        say(100, "Tamamlandı")
        return summary

    # ── arka plan işi ──────────────────────────────────────────────────────
    def start_training(self, ds_id: str, on_done: Callable[[str], None] | None = None, **opts) -> dict:
        t = self._threads.get(ds_id)
        if t and t.is_alive():
            raise RuntimeError("bu veri seti için eğitim zaten sürüyor")
        if self.store.manifest(ds_id).status != "approved":
            raise ValueError("manifest onaylanmamış")
        job = {"state": "running", "percent": 0, "step": "Sırada", "started_at": datetime.now().isoformat(timespec="seconds")}
        self.store.update(ds_id, status="training", job=job, error=None)

        def progress(pct: int, step: str) -> None:
            job.update(percent=int(pct), step=step)
            self.store.update(ds_id, job=job)

        def run() -> None:
            try:
                summary = self.train(ds_id, progress=progress, **opts)
                job.update(state="done", percent=100, step="Tamamlandı", finished_at=datetime.now().isoformat(timespec="seconds"),
                           registry=summary["registry"])
                self.store.update(ds_id, status="trained", job=job)
                if on_done:
                    on_done(ds_id)
            except Exception as e:
                job.update(state="failed", step="Hata", error=str(e)[:500], finished_at=datetime.now().isoformat(timespec="seconds"))
                self.store.update(ds_id, status="failed", job=job, error=str(e)[:500])
                self.store.write_json(ds_id, "training_error.json", {"error": str(e), "traceback": traceback.format_exc()})

        t = threading.Thread(target=run, name=f"train-{ds_id}", daemon=True)
        self._threads[ds_id] = t
        t.start()
        return job

    def wait(self, ds_id: str, timeout: float | None = None) -> None:
        t = self._threads.get(ds_id)
        if t:
            t.join(timeout)
