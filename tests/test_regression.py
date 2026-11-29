"""Regresyon testi: gömülü Data_2025 modellerinin kilitli test setindeki başarısı sabit referans aralığında kalmalı."""
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import train_test_split

from cuvio.api.config import ApiConfig
from cuvio.core.config import Paths, Settings
from cuvio.core.constants import Files
from cuvio.core.helpers import JsonIO
from cuvio.modeling.registry import ModelRegistry

GOLDEN = JsonIO.read(Paths().root / "tests" / "golden" / "data_2025_metrics.json")
CFG = ApiConfig()
PROCESSED = Paths().root / CFG.processed_dir
REGISTRY_DIR = Paths().models / CFG.dataset

pytestmark = pytest.mark.skipif(not (PROCESSED / Files.FEATURES).exists() or not REGISTRY_DIR.exists(),
                                reason="model paketi yok: python scripts/model_bundle.py fetch")


@pytest.fixture(scope="module")
def holdout() -> pd.DataFrame:
    """Eğitimdekiyle aynı ayrım: varsayılan Settings (ortam/dosya ezmeleri bilerek yok sayılır)."""
    s = Settings()
    df = pd.read_parquet(PROCESSED / Files.FEATURES)
    schema = JsonIO.read(PROCESSED / Files.SCHEMA)
    _, te = train_test_split(df, test_size=s.test_size, stratify=df[schema["target"]], random_state=s.random_state)
    return te.rename(columns={schema["target"]: "_y"})


@pytest.mark.parametrize("key", sorted(GOLDEN["models"]))
def test_bundled_model_metrics_within_reference(holdout, key):
    ref, tol = GOLDEN["models"][key], GOLDEN["tolerance"]
    bundle = ModelRegistry(Paths().models, CFG.dataset).load(key)
    assert len(bundle.features) == ref["n_features"]
    p = bundle.predict_proba(holdout)
    assert abs(roc_auc_score(holdout["_y"], p) - ref["roc_auc"]) <= tol
    assert abs(average_precision_score(holdout["_y"], p) - ref["pr_auc"]) <= tol


def test_production_beats_behavioral():
    m = GOLDEN["models"]
    assert m["production"]["roc_auc"] > m["behavioral"]["roc_auc"]       # parasal sinyal çıkınca başarı düşmeli; tersi sızıntı işareti
