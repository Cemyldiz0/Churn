"""NLP katmanı: golden manifest testi, Türkçe kopya, hiç görülmemiş şema, gizlilik maskesi, LLM katmanı (sahte yanıtla)."""
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from cuvio.core.config import Paths
from cuvio.core.helpers import JsonIO, TableIO, TextHelper
from cuvio.nlp import ColumnAnalyzer, ColumnProfiler
from cuvio.nlp.layers import LLMResolver
from cuvio.schemas import Manifest, Ontology

ROOT = Paths().root
GOLDEN = JsonIO.read(ROOT / "tests" / "golden" / "data_2025_roles.json")


@pytest.fixture(scope="module")
def analyzer():
    return ColumnAnalyzer()


@pytest.fixture(scope="module")
def data_2025(analyzer):
    return analyzer.analyze(TableIO.read(ROOT / "data" / "raw" / "Data_2025.xlsx"), "data_2025", use_llm=False)


def _agreement(manifest: Manifest, rename: dict | None = None) -> tuple[float, dict]:
    got = {(rename or {}).get(c.name, c.name): c.role for c in manifest.columns}
    diff = {k: (v, got.get(k)) for k, v in GOLDEN["roles"].items() if got.get(k) != v}
    return 1 - len(diff) / len(GOLDEN["roles"]), diff


def test_golden_manifest_data_2025(data_2025):
    manifest, _ = data_2025
    score, diff = _agreement(manifest)
    assert score >= 0.90, f"rol örtüşmesi %{score * 100:.0f}; farklar: {diff}"
    assert not [c for c in GOLDEN["must_match"] if c in diff], diff
    assert manifest.target == {"column": "churn", "positive": 1}
    assert manifest.validate(set(Ontology().ids())) == []


def test_data_2025_semantics(data_2025):
    m, _ = data_2025
    assert m.col("clv_emoji").duplicate_of == "clv_segment"
    assert "suspected_leakage" in m.col("monetary").warnings and m.col("monetary").use_in_model
    assert {c.name for c in m.columns if c.derived} == set(GOLDEN["derived"])
    assert not m.col("next_best_offer").use_in_model          # aksiyon kolonu modele girmez
    schema = m.to_schema()
    assert schema.roles["monetary"] == "monetary" and schema.roles["tenure"] == "T" and schema.id_column == "customer_id"
    assert schema.roles["next_best_offer"] == "next_best_offer" and "next_best_offer" not in schema.drop_columns
    assert set(schema.leakage_columns) == {"prob_0", "prob_1"} and schema.suspect_columns == ["monetary"]
    assert "complain_count" in schema.ordinal_recode and schema.auto_detect is False


def test_turkish_copy_gives_same_decisions(analyzer, data_2025):
    path = ROOT / "data" / "test" / "Data_2025_tr.xlsx"
    if not path.exists():
        pytest.skip("python -m cuvio.synth.turkish_copy ile üretin")
    back = JsonIO.read(path.with_suffix(".mapping.json"))
    m, _ = analyzer.analyze(TableIO.read(path), "tr", use_llm=False)
    score, diff = _agreement(m, back)
    assert score >= 0.90 and not [c for c in GOLDEN["must_match"] if c in diff], diff
    assert back[m.target["column"]] == "churn" and m.target["positive"] == "Evet"
    en = {c.name: c for c in data_2025[0].columns}
    role_diff = {back[c.name]: (en[back[c.name]].role, c.role) for c in m.columns if en[back[c.name]].role != c.role}
    assert not role_diff, role_diff
    # kavramlar: YANLIŞ atama olmamalı (kararsız kalıp None dönmesi kabul; o kolonlar LLM'e / kullanıcıya gider)
    wrong = {c.name: (en[back[c.name]].concept, c.concept) for c in m.columns if c.concept and c.concept != en[back[c.name]].concept}
    assert not wrong, wrong


def test_ibm_telco_unseen_schema(analyzer):
    path = ROOT / "data" / "external" / "ibm_telco_churn.csv"
    if not path.exists():
        pytest.skip("IBM Telco dosyası yok")
    m, _ = analyzer.analyze(TableIO.read(path), "telco", use_llm=False)
    assert m.target == {"column": "Churn", "positive": "Yes"}
    assert m.col("customerID").role == "id" and m.col("TotalCharges").role == "numeric" and m.col("TotalCharges").as_number
    assert m.col("MonthlyCharges").concept == "monetary" and m.col("tenure").concept == "tenure"
    assert not m.by_role("leakage") and m.validate() == []


def test_leakage_id_constant_and_target_on_made_up_frame(analyzer):
    rng = np.random.default_rng(0)
    n = 600
    y = rng.integers(0, 2, n)
    df = pd.DataFrame({"kayit_no": np.arange(n) + 1000, "sabit": "x", "aylik_fatura_tutari": rng.normal(100, 20, n),
                       "risk_skoru": np.clip(y * 0.8 + rng.normal(0.1, 0.05, n), 0.001, 0.999),
                       "iptal_etti": np.where(y == 1, "Evet", "Hayır")})
    m, _ = analyzer.analyze(df, "t", use_llm=False)
    assert m.target == {"column": "iptal_etti", "positive": "Evet"}
    assert m.col("risk_skoru").role == "leakage" and m.col("kayit_no").role == "id" and m.col("sabit").role == "ignore"
    assert m.col("aylik_fatura_tutari").concept == "monetary"


def test_no_target_raises_helpful_error(analyzer):
    df = pd.DataFrame({"a": range(50), "b": ["x", "y"] * 25})
    with pytest.raises(ValueError, match="target"):
        analyzer.analyze(df, "t", use_llm=False)


def test_privacy_mask_and_cards():
    assert TextHelper.mask("ali.veli@example.com") == "<email>"
    assert TextHelper.mask("TR 05321234567") == "TR ###########"
    assert TextHelper.key("Müşteri No") == "musterino" and TextHelper.key("MonthlyCharges") == "monthlycharges"
    prof = ColumnProfiler().run(pd.DataFrame({"tc_kimlik": [f"1234567890{i}" for i in range(60)], "sehir": ["Ankara", "İzmir"] * 30}))
    cards = {p["name"]: p for p in prof["column_profiles"]}
    assert "examples" not in LLMResolver.card(cards["tc_kimlik"], id_like=True)          # kimlik kolonundan örnek gitmez
    assert LLMResolver.card(cards["sehir"])["examples"] == ["Ankara", "İzmir"]


def test_llm_layer_with_stubbed_client(analyzer, monkeypatch):
    """Belirsiz kolonun rolü ve kavramı LLM'den alınır; emin olunan kolonlara ve uydurma kolon adlarına dokunulmaz."""
    df = pd.DataFrame({"churn": [0, 1] * 100, "xq7": [0, 1, 2, 3] * 50, "monetary": [float(i % 37) for i in range(200)]})
    sent = {}

    def create(**kw):
        sent.update(kw)
        body = {"columns": [{"name": "xq7", "role": "categorical", "concept": "device_type", "confidence": 0.8, "reason": "cihaz kodu"},
                            {"name": "monetary", "role": "categorical", "concept": "age", "confidence": 0.9, "reason": "yanlış öneri"},
                            {"name": "yok_boyle_kolon", "role": "numeric", "concept": None, "confidence": 0.9, "reason": "-"}]}
        return SimpleNamespace(stop_reason="end_turn", model="stub", content=[SimpleNamespace(type="text", text=json.dumps(body))],
                               usage=SimpleNamespace(input_tokens=1, output_tokens=1))

    fake = SimpleNamespace(messages=SimpleNamespace(create=create), beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    monkeypatch.setattr(analyzer.llm, "client", fake)
    m, rep = analyzer.analyze(df, "t", target="churn", use_llm=True)
    assert rep["llm"]["called"] and rep["llm"]["changed"] == ["xq7"]
    assert (m.col("xq7").role, m.col("xq7").concept, m.col("xq7").source) == ("categorical", "device_type", "llm")
    assert (m.col("monetary").role, m.col("monetary").concept) == ("numeric", "monetary")
    assert "xq7" in sent["messages"][0]["content"] and sent["output_config"]["format"]["type"] == "json_schema"
    assert "tool_choice" not in sent        # claude-opus-5-5 zorunlu araç seçimini kabul etmez; JSON şema çıktısı kullanılır
