"""
AppState – uygulama başlarken bir kez yüklenen her şey:
veri temizleyici + özellik üretici durumu, model paketleri, açıklama JSON'ları,
segment kümeleyici, retention kuralları, ayarlar, LLM motoru, referans veri ve skor önbelleği.
Ayrıca formu şemadan üreten input_spec() burada.
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from ..core.config import Settings
from ..core.helpers import JsonIO, TextHelper
from ..core.schema import DatasetSchema, Roles
from ..data.service import DataService
from ..explain.naming import FeatureNamer
from ..explain.shap_explainer import ShapExplainer
from ..features.service import FeatureService
from ..insights.llm_engine import InsightEngine
from ..modeling.registry import ModelBundle, ModelRegistry
from ..retention import RetentionRules, RiskBander
from ..segmentation.service import SegmentationService
from .config import ApiConfig
from .jobs import BatchJobStore
from .settings_store import SettingsStore


class AppState:
    def __init__(self, cfg: ApiConfig | None = None, settings: Settings | None = None) -> None:
        self.cfg = cfg or ApiConfig()
        self.settings = settings or Settings()
        pd_dir = self.cfg.processed_dir

        self.data = DataService.load_state(pd_dir, self.settings)
        self.features = FeatureService.load_state(pd_dir)
        self.schema: DatasetSchema = self.data.schema
        self.reference: pd.DataFrame = pd.read_parquet(pd_dir / FeatureService.FEATURES_FILE)
        self.clean_reference: pd.DataFrame = pd.read_parquet(pd_dir / DataService.CLEAN_FILE)

        self.dataset_id = self.cfg.dataset_id
        self.registry = (ModelRegistry.at(self.cfg.models_dir) if self.cfg.models_dir
                         else ModelRegistry(self.cfg.paths.models, self.cfg.dataset))
        self.models: dict[str, ModelBundle] = {k: b for k in self.registry.keys()
                                               if isinstance((b := self.registry.load(k)), ModelBundle)}
        if not self.models:
            raise RuntimeError(f"model yok: {self.registry.dir}  (önce python -m cuvio.modeling)")
        self.metrics = self.registry.read_metrics() if (self.registry.dir / ModelRegistry.METRICS_FILE).exists() else {}
        self.explain = {k: JsonIO.read(p) for k in self.models if (p := self.registry.path(f"explain_{k}.json")).exists()}
        seg_json = self.registry.path(SegmentationService.JSON_FILE)
        self.segments_json = JsonIO.read(seg_json) if seg_json.exists() else None
        self.clusterer = None
        if self.registry.path(SegmentationService.CLUSTERER_FILE).exists():
            import joblib
            self.clusterer = joblib.load(self.registry.path(SegmentationService.CLUSTERER_FILE))

        self.rules = RetentionRules(self.cfg.rules_path)
        self.bander = RiskBander(self.settings)
        default_model = "production" if "production" in self.models else next(iter(self.models))
        self.store = SettingsStore(self.cfg.settings_file, default_model)
        self.jobs = BatchJobStore(self.cfg.jobs_dir)
        self.insights = InsightEngine()

        self._scores: dict[str, np.ndarray] = {}
        self._explainers: dict[str, ShapExplainer] = {}
        self._defaults = self._learn_defaults()

    def modules(self) -> dict:
        """Opsiyonel ekranlar: yalnızca gerekli kavramlar veri setinde varsa anlamlıdır."""
        s = self.schema
        return {"value": bool(s.col(Roles.CLV_SCORE) or s.col(Roles.SEGMENT)),          # CLV / değer segmenti
                "rfm": s.has(Roles.FREQUENCY, Roles.RECENCY) or bool(s.col(Roles.MONETARY)),
                "next_best_offer": bool(s.col(Roles.NEXT_BEST_OFFER)),
                "clusters": self.clusterer is not None,
                "trend": bool(s.col(Roles.SIGNUP_DATE))}

    # ── modeller ───────────────────────────────────────────────────────────
    def resolve_model(self, key: str | None) -> str:
        key = key or self.store.active_model
        if key not in self.models:
            raise KeyError(f"model yok: {key}")
        return key

    def reference_scores(self, key: str) -> np.ndarray:
        if key not in self._scores:
            self._scores[key] = self.models[key].predict_proba(self.reference)
        return self._scores[key]

    def explainer(self, key: str) -> ShapExplainer:
        if key not in self._explainers:
            b = self.models[key]
            bg = self.reference.sample(n=min(100, len(self.reference)), random_state=self.settings.random_state)
            self._explainers[key] = ShapExplainer(b, FeatureNamer(self.schema, b.categorical), bg, self.settings.random_state)
        return self._explainers[key]

    def namer(self, key: str) -> FeatureNamer:
        return FeatureNamer(self.schema, self.models[key].categorical)

    # ── girdi şeması (form bunu okur) ──────────────────────────────────────
    def input_columns(self) -> list[str]:
        s = self.schema
        return [c for c in self.clean_reference.columns if c != s.target and c not in s.date_columns and c != s.id_column]

    def _learn_defaults(self) -> dict:
        d = {}
        for c in self.clean_reference.columns:
            col = self.clean_reference[c]
            if pd.api.types.is_datetime64_any_dtype(col):
                d[c] = str(col.max().date())
            elif pd.api.types.is_numeric_dtype(col):
                d[c] = float(col.median()) if not pd.api.types.is_integer_dtype(col) else int(col.median())
            else:
                d[c] = str(col.mode().iloc[0])
        return d

    def input_spec(self) -> list[dict]:
        """Her girdi kolonu için: tip, seçenekler/aralık, varsayılan, rol, grup, etiket."""
        s, out = self.schema, []
        ordinal = self.data.cleaner.report.ordinal_maps
        namer = FeatureNamer(s, [])
        for c in self.input_columns():
            col = self.clean_reference[c]
            role = s.role_of(c)
            spec = {"name": c, "display": namer.display(c), "role": role, "default": self._defaults[c],
                    "group": self._group(role, c), "derived": c in s.derived_columns, "action": c == s.col(Roles.NEXT_BEST_OFFER)}
            if c in ordinal:
                spec.update(kind="ordinal", min=0, max=len(ordinal[c]) - 1, step=1)
            elif col.dtype == object or str(col.dtype) == "category":
                opts = sorted(col.dropna().unique().astype(str).tolist())
                spec.update(kind="categorical", options=opts)
            elif col.nunique() == 2 and set(col.dropna().unique()) <= {0, 1}:
                lm = s.label_maps.get(c, {})
                yes_no = role in (Roles.QUOTA_EXCEEDED, Roles.DEVICE_HEALTH, Roles.CALL_CENTER) or c in s.binary_text
                d0, d1 = ("No", "Yes") if yes_no else ("0", "1")
                spec.update(kind="binary", options=[{"value": 0, "label": lm.get("0", d0)}, {"value": 1, "label": lm.get("1", d1)}])
            elif pd.api.types.is_integer_dtype(col) and col.nunique() <= 12:
                spec.update(kind="ordinal", min=int(col.min()), max=int(col.max()), step=1)
            else:
                q1, q99 = float(col.quantile(0.01)), float(col.quantile(0.99))
                spec.update(kind="numeric", min=round(float(col.min()), 3), max=round(float(col.max()), 3),
                            step=round((q99 - q1) / 50, 3) or 0.1, zscore=bool(abs(col.mean()) < 0.1 and abs(col.std() - 1) < 0.1))
            out.append(spec)
        return out

    @staticmethod
    def _group(role: str | None, col: str) -> str:
        if role in (Roles.AGE, Roles.OCCUPATION, Roles.REGION, Roles.CUSTOMER_TYPE): return "Profile"
        if role in (Roles.PACKAGE, Roles.NEXT_BEST_OFFER, Roles.CONTRACT, Roles.ADD_ON): return "Package & contract"
        if role in (Roles.DATA_USAGE, Roles.ROAMING, Roles.QUOTA_EXCEEDED, Roles.DEVICE_HEALTH): return "Usage"
        if role in (Roles.SATISFACTION, Roles.COMPLAINTS, Roles.CS_CALLS, Roles.CALL_CENTER): return "Service experience"
        if role in (Roles.MONETARY, Roles.FREQUENCY, Roles.RECENCY, Roles.TENURE, Roles.SEGMENT, Roles.CLV_SCORE): return "Value (RFM)"
        return "Other"

    # ── satır hazırlama ────────────────────────────────────────────────────
    def frame_from_input(self, customer: dict) -> pd.DataFrame:
        """Form sözlüğü (temiz uzay, kısmi olabilir) -> özellikli tek satır."""
        row = {**self._defaults, **{k: v for k, v in customer.items() if v is not None and k in self._defaults}}
        for c in self.schema.date_columns:
            row.setdefault(c, str(date.today()))
        df = pd.DataFrame([row])
        clean = self.data.cleaner.transform(df, already_clean=True)
        return self.features.build_new(clean)

    def frame_from_raw(self, df_raw: pd.DataFrame) -> pd.DataFrame:
        clean = self.data.cleaner.transform(df_raw)
        return self.features.build_new(clean)
