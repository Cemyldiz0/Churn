"""Oturum testleri: parola tanımlıyken API kapalı, giriş çerezi ile açılır; parola yokken herkese açık."""
import pytest
from fastapi.testclient import TestClient

from cuvio.api.app import create_app
from cuvio.api.auth import MAX_FAILURES, Auth
from cuvio.api.config import ApiConfig


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    cfg = ApiConfig(datasets_dir=tmp_path_factory.mktemp("datasets"), auth_user="demo", auth_password="s3cret-pass")
    with TestClient(create_app(cfg)) as c:
        yield c


def test_api_is_closed_without_session(client):
    assert client.get("/api/health").status_code == 200                 # sağlık kontrolü açık kalır
    assert client.get("/api/auth/me").json() == {"required": True, "authenticated": False, "user": None}
    assert client.get("/api/settings").status_code == 401
    assert client.get("/api/datasets").status_code == 401
    assert client.delete("/api/population").status_code == 401


def test_wrong_password_is_rejected(client):
    r = client.post("/api/auth/login", json={"username": "demo", "password": "nope"})
    assert r.status_code == 401 and "set-cookie" not in r.headers
    assert client.post("/api/auth/login", json={"username": "other", "password": "s3cret-pass"}).status_code == 401


def test_login_opens_api_and_logout_closes_it(client):
    r = client.post("/api/auth/login", json={"username": "demo", "password": "s3cret-pass"})
    assert r.status_code == 200 and r.json()["authenticated"] and "httponly" in r.headers["set-cookie"].lower()
    assert client.get("/api/auth/me").json()["user"] == "demo"
    assert client.get("/api/settings").status_code == 200
    client.post("/api/auth/logout")
    assert client.get("/api/settings").status_code == 401


def test_tokens_expire_and_cannot_be_forged():
    a = Auth("demo", "pw")
    assert a.valid(a.issue())
    assert not a.valid("1.deadbeef") and not a.valid("") and not a.valid(None)
    assert not a.valid(f"1.{a._sign(1)}")                               # süresi geçmiş
    assert not Auth("demo", "other").valid(a.issue())                   # başka parolayla imzalanmış


def test_repeated_failures_lock_login():
    a = Auth("demo", "pw")
    for _ in range(MAX_FAILURES):
        assert not a.check("1.2.3.4", "demo", "x")
    assert a.locked("1.2.3.4") and not a.locked("5.6.7.8")


def test_no_password_means_open_api(tmp_path):
    with TestClient(create_app(ApiConfig(datasets_dir=tmp_path, auth_password=None))) as c:
        assert c.get("/api/auth/me").json() == {"required": False, "authenticated": True, "user": None}
        assert c.get("/api/datasets").status_code == 200
