"""Çekirdek testleri: sabitler ↔ ontoloji tutarlılığı, ayarların ezilmesi, retention kademeleri, tahmini değer, model paketi."""
import json
import sys

import numpy as np
import pandas as pd
import pytest

from cuvio.core.config import Paths, Settings
from cuvio.core.constants import ColumnRoles, Derived, Files, RiskLevels, Roles, ValueTiers
from cuvio.features.builder import FeatureBuilder
from cuvio.features.groups import ValueFeatures
from cuvio.retention import RetentionRules
from cuvio.schemas import DatasetSchema, Ontology

sys.path.insert(0, str(Paths().root / "scripts"))
from model_bundle import ModelBundle  # noqa: E402


# ── sabitler: kavramların tek kaynağı ontoloji ─────────────────────────────
def test_roles_are_exactly_the_pipeline_concepts_of_the_ontology():
    onto = Ontology()
    assert set(Roles.ALL) == {c.id for c in onto.concepts.values() if c.pipeline}
    assert set(ColumnRoles.MODEL) < set(ColumnRoles.ALL)


# ── ayarlar ────────────────────────────────────────────────────────────────
def test_settings_can_be_overridden_globally_and_per_dataset(tmp_path, monkeypatch):
    base = Settings()
    assert Settings.load() == base
    (tmp_path / "global.json").write_text(json.dumps({"embedding_accept": 0.7, "risk_high": 0.8}))
    monkeypatch.setenv("CUVIO_SETTINGS", str(tmp_path / "global.json"))
    assert Settings.load().embedding_accept == 0.7
    ds = tmp_path / "ds"; ds.mkdir()
    (ds / Files.DATASET_SETTINGS).write_text(json.dumps({"risk_high": 0.5, "age_bins": [0, 30, 60, 200]}))
    s = Settings.load(ds)
    assert (s.embedding_accept, s.risk_high, s.age_bins) == (0.7, 0.5, (0, 30, 60, 200))     # veri seti dosyası geneli ezer
    with pytest.raises(ValueError, match="bilinmeyen ayar"):
        base.with_overrides({"no_such_setting": 1})


# ── retention: segment adı değil değer kademesi ────────────────────────────
def test_retention_rules_map_any_segment_naming_to_value_tiers():
    rules = RetentionRules()
    assert rules.tier_of("VIP") == ValueTiers.TOP and rules.tier_of("costly customer") == ValueTiers.UNPROFITABLE     # bilinen etiketler
    order = ["Bronz", "Gümüş", "Altın"]                                                                             # bilinmeyen adlar: sıraya göre
    assert [rules.tier_of(s, order) for s in order] == [ValueTiers.LOW, ValueTiers.UPPER_MID, ValueTiers.TOP]
    assert rules.tier_of("Altın") == ValueTiers.ANY and rules.tier_of(None) == ValueTiers.ANY                       # sıra da yoksa genel kural
    for level in RiskLevels.ALL:
        assert rules.recommend(None, level)["matched_tier"] == ValueTiers.ANY
    top, low = rules.recommend("Altın", RiskLevels.HIGH, order), rules.recommend("Bronz", RiskLevels.HIGH, order)
    assert top["cost"] > low["cost"] and top["action"] != low["action"]


# ── tahmini değer: CLV kolonu olmayan veri seti ────────────────────────────
def _frame(n=400):
    rng = np.random.default_rng(0)
    return pd.DataFrame({"churn": rng.integers(0, 2, n), "monthly": rng.uniform(20, 120, n), "tenure": rng.integers(1, 72, n)})


def test_value_is_estimated_only_when_dataset_has_no_clv():
    df = _frame()
    plain = DatasetSchema(name="t", target="churn", roles={Roles.MONETARY: "monthly", Roles.TENURE: "tenure"}, auto_detect=False)
    builder = FeatureBuilder(plain)
    out = builder.fit_transform(df)
    assert {Derived.EST_VALUE, Derived.EST_VALUE_TIER} <= set(out.columns)
    assert list(out[Derived.EST_VALUE_TIER].value_counts().sort_index().index) == sorted(ValueTiers.EST_LABELS)
    assert Derived.EST_VALUE not in builder.feature_columns(out) and Derived.EST_VALUE_TIER not in builder.feature_columns(out)   # modele girmez
    assert ValueFeatures.value_column(plain, out) == Derived.EST_VALUE
    assert ValueFeatures.segment_order(plain, out) == list(ValueTiers.EST_LABELS)
    assert Derived.EST_VALUE_TIER in builder.dimension_columns(out)

    with_clv = DatasetSchema(name="t", target="churn", roles={Roles.MONETARY: "monthly", Roles.CLV_SCORE: "tenure"}, auto_detect=False)
    out2 = FeatureBuilder(with_clv).fit_transform(df)
    assert Derived.EST_VALUE not in out2.columns and ValueFeatures.value_column(with_clv, out2) == "tenure"


def test_value_tiers_are_learned_once_and_reused_for_new_rows(tmp_path):
    df = _frame()
    schema = DatasetSchema(name="t", target="churn", roles={Roles.MONETARY: "monthly"}, auto_detect=False)
    builder = FeatureBuilder(schema).fit(df)
    builder.save(tmp_path / Files.BUILDER_STATE)
    loaded = FeatureBuilder.load(tmp_path / Files.BUILDER_STATE)
    row = pd.DataFrame({"churn": [0], "monthly": [10_000.0], "tenure": [3]})
    assert loaded.transform(row)[Derived.EST_VALUE_TIER].iloc[0] == ValueTiers.EST_LABELS[-1]


# ── model paketi (GitHub Release asset'i) ──────────────────────────────────
def test_model_bundle_pack_fetch_roundtrip_and_checksum(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    (src / "artifacts" / "models" / "x").mkdir(parents=True); dst.mkdir()
    (src / "artifacts" / "models" / "x" / "m.bin").write_bytes(b"model-bytes")
    lock = {"repo": "o/r", "tag": "t1", "asset": "b.tar.gz", "paths": ["artifacts/models/x"], "sha256": "", "size": 0}
    (src / ModelBundle.LOCK_FILE).write_text(json.dumps(lock))
    archive = ModelBundle(src).pack()
    packed = json.loads((src / ModelBundle.LOCK_FILE).read_text())
    assert len(packed["sha256"]) == 64 and ModelBundle(src).pack().read_bytes() == archive.read_bytes()          # deterministik

    (dst / ModelBundle.LOCK_FILE).write_text(json.dumps(packed))
    assert ModelBundle(dst).fetch(str(archive)) is True
    assert (dst / "artifacts" / "models" / "x" / "m.bin").read_bytes() == b"model-bytes"
    assert ModelBundle(dst).fetch(str(archive)) is False                                                         # güncel: yeniden açılmaz
    (dst / ModelBundle.LOCK_FILE).write_text(json.dumps({**packed, "sha256": "0" * 64}))
    with pytest.raises(SystemExit, match="sha256"):
        ModelBundle(dst).fetch(str(archive))
