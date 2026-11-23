"""API testleri (yeni cuvio paketi). Çalıştırma: python -m pytest tests -q"""
import io

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from cuvio.api.app import create_app
from cuvio.api.config import ApiConfig
from cuvio.core.config import Paths


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    # boş bir veri seti deposu: kullanıcının yüklediği/aktif ettiği veri setleri bu testleri etkilemesin (gömülü Data_2025 yüklenir)
    cfg = ApiConfig(datasets_dir=tmp_path_factory.mktemp("datasets"))
    with TestClient(create_app(cfg)) as c:
        yield c


def test_health(client):
    r = client.get("/api/health"); assert r.status_code == 200 and r.json()["status"] == "ok"


def test_input_schema_is_generic(client):
    fields = client.get("/api/schema/input").json()["fields"]
    names = {f["name"] for f in fields}
    assert "churn" not in names and "cdate" not in names and "prob_1" not in names
    kinds = {f["kind"] for f in fields}
    assert {"numeric", "categorical"} <= kinds


def test_predict_with_empty_customer(client):
    body = client.post("/api/predict", json={"customer": {}}).json()
    assert 0 <= body["churn_prob"] <= 1 and body["risk_level"] in ("High", "Medium", "Low") and body["shap_top"]


def test_spending_direction(client):
    lo = client.post("/api/predict", json={"customer": {"monetary": -1.2}, "model": "production"}).json()
    hi = client.post("/api/predict", json={"customer": {"monetary": 1.2}, "model": "production"}).json()
    assert lo["churn_prob"] > hi["churn_prob"]


def test_batch_roundtrip(client):
    df = pd.read_excel(Paths().data_raw / "Data_2025.xlsx").head(25)
    buf = io.BytesIO(); df.to_excel(buf, index=False)
    r = client.post("/api/predict/batch", files={"file": ("sample.xlsx", buf.getvalue())})
    assert r.status_code == 200, r.text
    job = r.json(); assert job["n_rows"] == 25
    assert client.get(f"/api/jobs/{job['job_id']}/download").status_code == 200


@pytest.mark.parametrize("path", ["/api/dashboard/summary", "/api/segments", "/api/retention/strategies", "/api/metrics", "/api/models", "/api/schema/dataset", "/api/explain/global"])
def test_analytics(client, path):
    assert client.get(path).status_code == 200


def test_threshold_optimizer(client):
    a = client.post("/api/optimize/threshold", json={"fp_cost": 1, "fn_cost": 500, "model": "behavioral"}).json()
    b = client.post("/api/optimize/threshold", json={"fp_cost": 500, "fn_cost": 1, "model": "behavioral"}).json()
    assert a["best"]["threshold"] < b["best"]["threshold"]


def test_settings(client):
    r = client.put("/api/settings", json={"threshold": 0.7}); assert r.json()["threshold"] == 0.7
    client.put("/api/settings", json={"threshold": 0.5})


def test_insight_template_fallback(client):
    svc = client.app.state.cuvio.insights
    saved = svc.client; svc.client = None
    try:
        body = client.post("/api/insights", json={"scope": "executive", "language": "tr"}).json()
        assert body["source"] == "template" and "Özet" in body["sections"]
    finally:
        svc.client = saved
