"""
Uçtan uca: yükleme → profil → manifest → düzeltme → onay → eğitim işi → etkinleştirme → grafikler → tahmin.
Hız için IBM Telco'nun 1.500 satırlık örneği ve hızlı eğitim (quick, SHAP'sız) kullanılır.
"""
import io
import time

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from cuvio.api.app import create_app
from cuvio.api.config import ApiConfig
from cuvio.core.config import Paths

TELCO = Paths().root / "data" / "external" / "ibm_telco_churn.csv"
pytestmark = pytest.mark.skipif(not TELCO.exists(), reason="IBM Telco dosyası yok")


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    cfg = ApiConfig(datasets_dir=tmp_path_factory.mktemp("datasets"), auth_password=None)
    with TestClient(create_app(cfg)) as c:
        yield c


@pytest.fixture(scope="module")
def ds(client):
    csv = pd.read_csv(TELCO).sample(1500, random_state=1).to_csv(index=False).encode()
    r = client.post("/api/datasets", files={"file": ("telco_sample.csv", csv)}, data={"llm": "false"})
    assert r.status_code == 200, r.text
    return r.json()


def test_upload_profiles_and_drafts_manifest(client, ds):
    assert ds["status"] == "analyzed" and ds["rows"] == 1500 and ds["columns"] == 21 and ds["target"] == "Churn"
    prof = client.get(f"/api/datasets/{ds['id']}/profile").json()
    by = {p["name"]: p for p in prof["column_profiles"]}
    assert by["customerID"]["hints"]["id_candidate"] and by["TotalCharges"]["hints"]["numeric_text"]
    assert by["Partner"]["hints"]["yes_no"] and "histogram" in by["MonthlyCharges"]["numeric"]
    view = client.get(f"/api/datasets/{ds['id']}/manifest").json()
    assert view["manifest"]["status"] == "draft" and view["errors"] == []
    assert view["summary"]["roles"]["target"] == 1 and view["summary"]["concepts"]["monetary"] == "MonthlyCharges"


def test_rejects_bad_uploads(client):
    assert client.post("/api/datasets", files={"file": ("x.txt", b"hello")}).status_code == 400
    assert client.post("/api/datasets", files={"file": ("x.csv", b"a\n1\n2\n")}).status_code == 400
    assert client.get("/api/datasets/nope/manifest").status_code == 404


def test_training_requires_approval(client, ds):
    assert client.post(f"/api/datasets/{ds['id']}/train", json={"quick": True}).status_code == 409


def test_user_edits_then_approval(client, ds):
    i = ds["id"]
    r = client.put(f"/api/datasets/{i}/manifest", json={"columns": [{"name": "gender", "use_in_model": False},
                                                                     {"name": "SeniorCitizen", "concept": "senior", "label": "Senior"}]})
    assert r.status_code == 200 and "gender" in r.json()["changed"]
    cols = {c["name"]: c for c in r.json()["manifest"]["columns"]}
    assert cols["gender"]["source"] == "user" and cols["gender"]["use_in_model"] is False and cols["gender"]["confidence"] == 1.0
    assert client.put(f"/api/datasets/{i}/manifest", json={"columns": [{"name": "gender", "role": "banana"}]}).status_code == 422
    assert client.put(f"/api/datasets/{i}/manifest", json={"columns": [{"name": "tenure", "role": "target"}]}).status_code == 422
    ok = client.post(f"/api/datasets/{i}/manifest/approve")
    assert ok.status_code == 200 and ok.json()["manifest"]["status"] == "approved"


def test_charts_one_per_column(client, ds):
    out = client.get(f"/api/datasets/{ds['id']}/charts").json()
    assert len(out["charts"]) == 21
    by = {c["column"]: c for c in out["charts"]}
    assert by["customerID"]["chart"] == "none" and by["Churn"]["chart"] == "target"
    assert by["Contract"]["chart"] == "category" and {"label", "count", "rate"} <= set(by["Contract"]["data"]["bars"][0])
    num = by["MonthlyCharges"]
    assert num["chart"] == "numeric" and num["data"]["histogram"] and 2 <= len(num["data"]["deciles"]) <= 10
    assert sum(h["churned"] + h["retained"] for h in num["data"]["histogram"]) == 1500
    assert 0 <= by["Contract"]["signal"]["strength"] <= 1
    seg = client.get(f"/api/datasets/{ds['id']}/segments", params={"by": "Contract"}).json()
    assert sum(s["customers"] for s in seg["segments"]) == 1500 and seg["segments"][0]["churn_rate"] >= seg["segments"][-1]["churn_rate"]
    assert client.get(f"/api/datasets/{ds['id']}/segments", params={"by": "customerID"}).status_code == 422


def test_train_job_activates_dataset_and_serves_predictions(client, ds):
    i = ds["id"]
    r = client.post(f"/api/datasets/{i}/train", json={"quick": True, "explain": False})
    assert r.status_code == 200, r.text
    for _ in range(240):
        j = client.get(f"/api/datasets/{i}/job").json()
        if j["status"] in ("trained", "failed"):
            break
        time.sleep(0.5)
    assert j["status"] == "trained", j
    assert j["job"]["percent"] == 100 and 0.6 < j["job"]["registry"]["production"]["test"]["roc_auc"] <= 1
    time.sleep(0.5)                                     # on_done: etkinleştirme iş parçacığında biter
    h = client.get("/api/health").json()
    assert h["dataset_id"] == i and "production" in h["models"]

    fields = {f["name"]: f for f in client.get("/api/schema/input").json()["fields"]}
    assert "Churn" not in fields and "customerID" not in fields and "gender" not in fields
    assert fields["Contract"]["kind"] == "categorical" and fields["MonthlyCharges"]["kind"] == "numeric"
    risky = client.post("/api/predict", json={"customer": {"Contract": "Month-to-month", "tenure": 1}}).json()
    safe = client.post("/api/predict", json={"customer": {"Contract": "Two year", "tenure": 70}}).json()
    assert risky["churn_prob"] > safe["churn_prob"] and risky["shap_top"]

    raw = pd.read_csv(TELCO).head(20)
    buf = io.BytesIO(); raw.to_csv(buf, index=False)
    b = client.post("/api/predict/batch", files={"file": ("new.csv", buf.getvalue())})
    assert b.status_code == 200 and b.json()["n_rows"] == 20, b.text
    for path in ("/api/dashboard/summary", "/api/retention/strategies", "/api/metrics", "/api/models", "/api/segments"):
        assert client.get(path).status_code == 200, path
    # Telco'da CLV kolonu yok: değer harcamadan tahmin edilir, retention kademeleri ona göre çalışır
    mods = h["modules"]
    assert mods["value"] and mods["value_estimated"] and not mods["next_best_offer"]
    dash = client.get("/api/dashboard/summary").json()
    assert dash["kpis"]["value_column"] == "est_value" and dash["kpis"]["value_estimated"] and len(dash["segments"]) == 4
    ret = client.get("/api/retention/strategies").json()
    assert ret["segment_column"] == "est_value_tier" and ret["nbo_distribution_high_risk"] == []
    assert {r["tier"] for r in ret["matrix"]} <= {"low", "lower_mid", "upper_mid", "high", "top"}
    assert {r["segment"] for r in ret["matrix"]} == {"Low value", "Mid value", "High value", "Top value"}
    assert risky["segment"] in {"Low value", "Mid value", "High value", "Top value"} and risky["recommendation"]["matched_tier"] != "*"

    d = client.get(f"/api/datasets/{i}/drivers").json()
    assert d["signal_ranking"] and d["trained"] is False       # explain=False: SHAP üretilmedi, sinyal sıralaması var
    assert client.post("/api/datasets/builtin/activate").status_code in (200, 404)
