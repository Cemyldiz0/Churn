"""API testleri – gömülü Data_2025 veri seti üzerinde. Çalıştırma: python -m pytest tests -q"""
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
    cfg = ApiConfig(datasets_dir=tmp_path_factory.mktemp("datasets"), auth_password=None)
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


def test_modules_and_value_tiers_for_dataset_with_its_own_clv(client):
    mods = client.get("/api/health").json()["modules"]
    assert mods["value"] and not mods["value_estimated"] and mods["clusters"] and mods["next_best_offer"]
    ret = client.get("/api/retention/strategies").json()
    assert ret["value_column"] == "clv_score" and ret["segment_column"] == "clv_segment"
    tiers = {r["segment"]: r["tier"] for r in ret["matrix"]}
    assert tiers["VIP"] == "top" and tiers["Costly Customer"] == "unprofitable" and len(set(tiers.values())) == len(tiers)


def test_overview_shows_only_current_customers(client):
    """Customers who already left are history: they must not be counted as 'at risk'."""
    st = client.app.state.cuvio
    stayers = int((st.reference[st.schema.target] == 0).sum())
    d = client.get("/api/dashboard/summary").json()
    assert d["population"]["source"] == "training" and d["kpis"]["total_customers"] == stayers < len(st.reference)
    assert d["kpis"]["high_risk"] + d["kpis"]["medium_risk"] + d["kpis"]["low_risk"] == stayers
    top = d["top_risk"]
    assert not top[0]["id"].startswith("Row ")          # the dataset's own customer id, read back from the raw file
    assert len(top) == 10 and all(r["risk_level"] == "High" and r["action"] for r in top) and top[0]["expected_loss"] >= top[-1]["expected_loss"]
    assert d["track_record"]["hits"] <= d["track_record"]["top_n"]
    assert sum(r["customers"] for r in client.get("/api/retention/strategies").json()["matrix"]) == stayers
    # out-of-fold scores: the model was told these customers stayed, in-sample scores would hide the risky ones
    assert d["kpis"]["high_risk"] > int((st.reference_scores(d["model"])[st._stayers()] >= st.bander.high).sum())


def test_uploaded_list_becomes_the_current_population(client, tmp_path, monkeypatch):
    st = client.app.state.cuvio
    monkeypatch.setattr(st.population_store, "dir", tmp_path / "population")       # keep the developer's own list untouched
    df = pd.read_excel(Paths().data_raw / "Data_2025.xlsx").head(40)
    buf = io.BytesIO(); df.to_excel(buf, index=False)
    try:
        job = client.post("/api/predict/batch?use_as_current=true", files={"file": ("current.xlsx", buf.getvalue())}).json()
        assert job["is_current"]
        d = client.get("/api/dashboard/summary").json()
        assert d["population"]["source"] == "uploaded" and d["population"]["filename"] == "current.xlsx" and d["kpis"]["total_customers"] == 40
        assert sum(r["customers"] for r in client.get("/api/retention/strategies").json()["matrix"]) == 40
        assert client.get("/api/segments").status_code == 200
    finally:
        assert client.delete("/api/population").json()["source"] == "training"
    assert client.get("/api/dashboard/summary").json()["kpis"]["total_customers"] > 40


def test_customer_lookup_and_group_summary(client):
    from cuvio.api.services import ScoringService
    df = pd.read_excel(Paths().data_raw / "Data_2025.xlsx").head(30)
    df["customer_id"] = [f"T{i}" for i in range(30)]                       # ids that exist only in this upload
    buf = io.BytesIO(); df.to_excel(buf, index=False)
    job = client.post("/api/predict/batch", files={"file": ("list.xlsx", buf.getvalue())}).json()
    assert job["id_column"] == "customer_id" and job["preview"][0]["churn_prob"] >= job["preview"][-1]["churn_prob"]
    top = job["preview"][0]
    c = client.get(f"/api/customers/{top['customer_id']}?job_id={job['job_id']}").json()
    assert c["source"] == "scored list" and abs(c["prediction"]["churn_prob"] - top["churn_prob"]) < 1e-3
    fields = {f["name"] for f in client.get("/api/schema/input").json()["fields"]}
    assert set(c["customer"]) == fields and c["prediction"]["shap_top"]
    known = str(pd.read_excel(Paths().data_raw / "Data_2025.xlsx")["customer_id"].iloc[0])
    assert client.get(f"/api/customers/{known}").json()["source"].startswith("training data")
    assert client.get("/api/customers/no-such-id").status_code == 404
    g = ScoringService(client.app.state.cuvio).group(job_id=job["job_id"], ids=[r["customer_id"] for r in job["preview"][:5]])
    assert "suggested_action" in job["columns"] and job["preview"][0]["suggested_action"]
    assert g["customers"] == 5 and g["list_size"] == 30 and sum(s["customers"] for s in g["segments"]) == 5 and g["drivers"]
    again = client.get(f"/api/jobs/{job['job_id']}").json()
    assert again["n_rows"] == 30 and not again["is_current"] and [r["customer_id"] for r in again["preview"]] == [r["customer_id"] for r in job["preview"]]
    monkey = client.app.state.cuvio.population_store; keep = monkey.dir; monkey.dir = keep.parent / "population_test"
    try:
        assert client.put(f"/api/jobs/{job['job_id']}/current?on=true").json()["population"]["customers"] == 30
        assert client.get("/api/segments").status_code == 200
        assert client.put(f"/api/jobs/{job['job_id']}/current?on=false").json()["population"]["source"] == "training"
    finally:
        client.app.state.cuvio.clear_population(); monkey.dir = keep
    assert client.delete(f"/api/jobs/{job['job_id']}").json()["deleted"] == job["job_id"]
    assert client.get(f"/api/jobs/{job['job_id']}/download").status_code == 404


def test_backtest_gain_curve(client):
    b = client.get("/api/backtest").json()
    assert len(b["gain"]) == 100 and b["gain"][-1]["recall"] == 1.0 and b["gain"][-1]["contacted"] == b["n_test"]
    assert b["gain"][19]["precision"] > b["leavers"] / b["n_test"]          # the top 20% is much better than picking at random


def test_upload_size_limit(client, monkeypatch):
    s = client.app.state.cuvio.settings
    monkeypatch.setattr(client.app.state.cuvio, "settings", s.with_overrides({"max_upload_mb": 0}))
    assert client.post("/api/predict/batch", files={"file": ("big.csv", b"a,b\n1,2\n")}).status_code == 413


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
