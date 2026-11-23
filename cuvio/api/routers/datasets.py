"""
Veri seti uçları: yükleme → profil → NLP taslağı → kullanıcı düzeltmesi/onayı → eğitim işi → grafikler.
Analitik uçlardan farklı olarak aktif bir model gerektirmez (ilk kurulumda da çalışır).
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field

from ...core.helpers import JsonIO
from ...core.manifest import MODEL_ROLES, ROLES, Manifest, manifest_json_schema
from ...datasets import ChartBuilder, DatasetPipeline, DatasetStore, segment_breakdown
from ...nlp.layers import Ontology
from ..runtime import load_state, use_builtin

router = APIRouter(tags=["datasets"])
_ontology = Ontology()


# ── istek gövdeleri ────────────────────────────────────────────────────────
class ColumnEdit(BaseModel):
    name: str
    role: Optional[str] = None
    concept: Optional[str] = Field(None, description="ontoloji kimliği; kavramı kaldırmak için boş metin gönderin")
    use_in_model: Optional[bool] = None
    label: Optional[str] = None
    derived: Optional[bool] = None
    positive_value: Optional[str] = None


class ManifestEdit(BaseModel):
    columns: list[ColumnEdit] = Field(default_factory=list)
    target_positive: Optional[Any] = None


class TrainRequest(BaseModel):
    compare: bool = Field(False, description="tüm algoritmaları karşılaştır (LR, RF, XGBoost, LightGBM, CatBoost)")
    quick: bool = Field(False, description="daha az ağaç: hızlı deneme")
    explain: bool = Field(True, description="SHAP ve segmentasyon da üretilsin")
    activate: bool = Field(True, description="bitince bu veri setini aktif yap")


# ── yardımcılar ────────────────────────────────────────────────────────────
def _store(request: Request) -> DatasetStore: return request.app.state.datasets
def _pipe(request: Request) -> DatasetPipeline: return request.app.state.pipeline


def _get(store: DatasetStore, ds_id: str) -> dict:
    try:
        return store.get(ds_id)
    except KeyError:
        raise HTTPException(404, f"veri seti yok: {ds_id}")


def _manifest(store: DatasetStore, ds_id: str) -> Manifest:
    _get(store, ds_id)
    try:
        return store.manifest(ds_id)
    except FileNotFoundError as e:
        raise HTTPException(409, str(e))


def _manifest_view(store: DatasetStore, ds_id: str, m: Manifest) -> dict:
    return {"manifest": m.to_dict(), "errors": m.validate(set(_ontology.ids())),
            "analysis": store.read_json(ds_id, "analysis.json"),
            "summary": {"roles": {r: len(m.by_role(r)) for r in ROLES if m.by_role(r)},
                        "in_model": len([c for c in m.columns if c.use_in_model]),
                        "low_confidence": [c.name for c in m.columns if c.confidence < 0.7],
                        "warnings": {c.name: c.warnings for c in m.columns if c.warnings},
                        "concepts": m.concepts()}}


def _apply_edits(m: Manifest, body: ManifestEdit, profile: dict | None) -> list[str]:
    """Kullanıcı düzeltmelerini manifest'e işler; değişen kolonlar kaynak='user', güven=1 olur."""
    hints = {p["name"]: p for p in (profile or {}).get("column_profiles", [])}
    changed = []
    for e in body.columns:
        try:
            c = m.col(e.name)
        except KeyError:
            raise HTTPException(422, f"manifest'te böyle bir kolon yok: {e.name}")
        before = (c.role, c.concept, c.use_in_model, c.label, c.derived, c.positive_value)
        if e.role is not None:
            if e.role not in ROLES:
                raise HTTPException(422, f"geçersiz rol: {e.role}")
            if e.role == "target" and c.role != "target":
                p = hints.get(c.name, {})
                if p.get("n_unique") != 2:
                    raise HTTPException(422, f"'{c.name}' hedef olamaz: ikili değil ({p.get('n_unique')} farklı değer)")
                for old in m.by_role("target"):                      # eski hedef sıradan bir ikili kolona döner
                    old.role, old.use_in_model, old.concept, old.source = "binary", True, None, "user"
                    if old.dtype == "object":
                        old.positive_value = str(hints.get(old.name, {}).get("hints", {}).get("positive_value"))
                m.target = {"column": c.name, "positive": p.get("hints", {}).get("positive_value")}
                c.concept = "churn_label"
            c.role = e.role
            c.use_in_model = e.role in MODEL_ROLES and "redundant" not in c.warnings if e.use_in_model is None else e.use_in_model
            if e.role == "binary" and c.dtype == "object" and not c.positive_value:
                c.positive_value = str(hints.get(c.name, {}).get("hints", {}).get("positive_value", ""))
        if e.concept is not None:
            if e.concept and e.concept not in _ontology.concepts:
                raise HTTPException(422, f"bilinmeyen kavram: {e.concept}")
            c.concept = e.concept or None
            cd = _ontology.get(c.concept)
            c.derived = bool(cd and cd.derived) if e.derived is None else c.derived
        if e.use_in_model is not None:
            c.use_in_model = e.use_in_model and c.role in MODEL_ROLES
        if e.label is not None and e.label.strip():
            c.label = e.label.strip()
        if e.derived is not None:
            c.derived = e.derived
        if e.positive_value is not None:
            c.positive_value = e.positive_value
        if before != (c.role, c.concept, c.use_in_model, c.label, c.derived, c.positive_value):
            c.source, c.confidence = "user", 1.0
            c.reason = "kullanıcı tarafından düzeltildi" + (f" (önceki: {before[0]}" + (f"/{before[1]}" if before[1] else "") + ")")
            changed.append(c.name)
    if body.target_positive is not None:
        m.target["positive"] = body.target_positive
        changed.append(m.target["column"])
    m.normalize()
    return changed


# ── sözlük ─────────────────────────────────────────────────────────────────
@router.get("/ontology")
def ontology():
    """Kolon İnceleme ekranındaki rol ve kavram seçenekleri."""
    return {"roles": list(ROLES), "model_roles": list(MODEL_ROLES), **_ontology.to_public()}


@router.get("/manifest/schema")
def manifest_schema():
    return manifest_json_schema(_ontology.ids())


# ── veri setleri ───────────────────────────────────────────────────────────
@router.get("/datasets")
def list_datasets(request: Request):
    st = getattr(request.app.state, "cuvio", None)
    return {"datasets": _store(request).list(),
            "active": {"dataset_id": st.dataset_id, "name": st.schema.name, "builtin": st.dataset_id is None} if st else None,
            "nlp_layers": _pipe(request).analyzer().layer_status() if DatasetPipeline._analyzer else None}


@router.post("/datasets")
async def upload_dataset(request: Request, file: UploadFile = File(...), name: Optional[str] = Form(None),
                         target: Optional[str] = Form(None), llm: bool = Form(True)):
    """Excel/CSV yükler, profilini çıkarır ve NLP ile taslak manifest üretir."""
    store, pipe = _store(request), _pipe(request)
    try:
        rec = store.create(await file.read(), file.filename or "upload.csv", name)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(400, f"dosya okunamadı: {e}")
    try:
        pipe.analyze(rec["id"], target=target or None, use_llm=llm)
    except ValueError as e:            # ör. hedef kolon bulunamadı: kayıt kalır, kullanıcı hedefi seçip yeniden analiz eder
        store.update(rec["id"], error=str(e))
    return dataset_detail(rec["id"], request)


@router.get("/datasets/{ds_id}")
def dataset_detail(ds_id: str, request: Request):
    store = _store(request)
    rec = _get(store, ds_id)
    m = store.manifest(ds_id) if store.manifest_path(ds_id).exists() else None
    prof = store.read_json(ds_id, "profile.json")
    if prof is None:                    # analiz başarısızsa bile kullanıcı kolonları görüp hedef seçebilsin
        df = store.load_raw(ds_id)
        columns = [{"name": c, "n_unique": int(df[c].nunique())} for c in df.columns]
    else:
        columns = [{"name": p["name"], "n_unique": p["n_unique"]} for p in prof["column_profiles"]]
    return {**rec, "manifest_status": m.status if m else None, "columns_overview": columns,
            "target_candidates": [c["name"] for c in columns if c["n_unique"] == 2],
            "training": store.read_json(ds_id, "training.json")}


@router.delete("/datasets/{ds_id}")
def delete_dataset(ds_id: str, request: Request):
    store = _store(request)
    rec = _get(store, ds_id)
    if rec["status"] == "training":
        raise HTTPException(409, "eğitim sürerken silinemez")
    was_active = rec["active"]
    store.delete(ds_id)
    if was_active:
        use_builtin(request.app)
    return {"deleted": ds_id}


@router.get("/datasets/{ds_id}/profile")
def dataset_profile(ds_id: str, request: Request):
    _get(_store(request), ds_id)
    prof = _store(request).read_json(ds_id, "profile.json")
    if prof is None:
        raise HTTPException(409, "profil yok; önce analiz çalıştırın")
    return prof


@router.post("/datasets/{ds_id}/analyze")
def analyze(ds_id: str, request: Request, target: Optional[str] = Query(None), llm: bool = Query(True)):
    """NLP analizini yeniden çalıştırır (kullanıcı düzeltmeleri silinir, manifest taslağa döner)."""
    store = _store(request)
    if _get(store, ds_id)["status"] == "training":
        raise HTTPException(409, "eğitim sürerken analiz yenilenemez")
    try:
        m = _pipe(request).analyze(ds_id, target=target, use_llm=llm)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return _manifest_view(store, ds_id, m)


@router.get("/datasets/{ds_id}/manifest")
def get_manifest(ds_id: str, request: Request):
    store = _store(request)
    return _manifest_view(store, ds_id, _manifest(store, ds_id))


@router.put("/datasets/{ds_id}/manifest")
def edit_manifest(ds_id: str, body: ManifestEdit, request: Request):
    """Kolon İnceleme ekranındaki düzeltmeler. Her düzenleme manifest'i taslağa döndürür."""
    store = _store(request)
    m = _manifest(store, ds_id)
    changed = _apply_edits(m, body, store.read_json(ds_id, "profile.json"))
    m.status, m.approved_at = "draft", None
    store.save_manifest(ds_id, m)
    rec = store.get(ds_id)
    store.update(ds_id, status="analyzed" if rec["status"] in ("approved", "analyzed", "uploaded") else rec["status"], target=m.target["column"])
    return {**_manifest_view(store, ds_id, m), "changed": changed}


@router.post("/datasets/{ds_id}/manifest/approve")
def approve_manifest(ds_id: str, request: Request):
    store = _store(request)
    m = _manifest(store, ds_id)
    try:
        m.approve()
    except ValueError as e:
        raise HTTPException(422, f"manifest onaylanamadı: {e}")
    store.save_manifest(ds_id, m)
    if store.get(ds_id)["status"] != "training":
        store.update(ds_id, status="approved")
    return _manifest_view(store, ds_id, m)


@router.post("/datasets/{ds_id}/train")
def train(ds_id: str, request: Request, body: TrainRequest = TrainRequest()):
    """Eğitimi arka planda başlatır; ilerleme GET /datasets/{id}/job ile izlenir."""
    store, app = _store(request), request.app
    _manifest(store, ds_id)

    def done(i: str) -> None:
        if body.activate:
            try:
                load_state(app, i)
            except Exception as e:
                store.update(i, error=f"eğitim tamam ama etkinleştirilemedi: {e}"[:400])
    try:
        job = _pipe(request).start_training(ds_id, on_done=done, compare=body.compare, quick=body.quick, explain=body.explain)
    except ValueError as e:
        raise HTTPException(409, str(e))
    except RuntimeError as e:
        raise HTTPException(409, str(e))
    return {"dataset_id": ds_id, "job": job}


@router.get("/datasets/{ds_id}/job")
def job(ds_id: str, request: Request):
    rec = _get(_store(request), ds_id)
    return {"dataset_id": ds_id, "status": rec["status"], "job": rec["job"], "error": rec["error"], "active": rec["active"]}


@router.post("/datasets/{ds_id}/activate")
def activate(ds_id: str, request: Request):
    store = _store(request)
    if _get(store, ds_id)["status"] != "trained":
        raise HTTPException(409, "yalnızca eğitilmiş veri seti etkinleştirilebilir")
    try:
        st = load_state(request.app, ds_id)
    except Exception as e:
        raise HTTPException(500, f"veri seti yüklenemedi: {e}")
    return {"active": ds_id, "models": list(st.models)}


@router.post("/datasets/builtin/activate")
def activate_builtin(request: Request):
    st = use_builtin(request.app)
    if st is None:
        raise HTTPException(404, "gömülü veri seti yok")
    return {"active": None, "name": st.schema.name, "models": list(st.models)}


# ── Faz 4: jenerik analitik ────────────────────────────────────────────────
@router.get("/datasets/{ds_id}/charts")
def charts(ds_id: str, request: Request, refresh: bool = False):
    """Manifest'teki her kolon için bir grafik tanımı (rolüne göre)."""
    store = _store(request)
    m = _manifest(store, ds_id)
    cached = None if refresh else store.read_json(ds_id, "charts.json")
    if cached and cached.get("manifest_status") == m.status:
        return cached
    out = ChartBuilder(m, _ontology).build(store.load_raw(ds_id), store.read_json(ds_id, "profile.json"))
    store.write_json(ds_id, "charts.json", out)
    return out


@router.get("/datasets/{ds_id}/segments")
def segments(ds_id: str, request: Request, by: str = Query(..., description="kırılım kolonu")):
    store = _store(request)
    m = _manifest(store, ds_id)
    df = store.load_raw(ds_id)
    proba = None
    st = getattr(request.app.state, "cuvio", None)
    if st is not None and st.dataset_id == ds_id and len(st.reference) == len(df):
        proba = st.reference_scores(st.store.active_model)        # satır sırası ham veriyle aynı (temizlik satır atmaz)
    try:
        return segment_breakdown(df, m, by, proba)
    except KeyError:
        raise HTTPException(404, f"kolon yok: {by}")
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/datasets/{ds_id}/drivers")
def drivers(ds_id: str, request: Request, top: int = Query(15, ge=1, le=100), model: str = "production"):
    """Global sürücüler: istatistiksel sinyal sıralaması (MI + etki büyüklüğü) ve SHAP ilk N."""
    store = _store(request)
    m = _manifest(store, ds_id)
    prof = store.processed_dir(ds_id) / "profile.json"
    exp = store.models_dir(ds_id) / f"explain_{model}.json"
    labels = {c.name: c.label for c in m.columns}
    tests = JsonIO.read(prof)["feature_tests"] if prof.exists() else []
    ranking = [{"feature": t["feature"], "label": labels.get(t["feature"], t["feature"]), "type": t["type"], "test": t["test"],
                "p_value": t["p_value"], "effect": t["effect"], "effect_name": t["effect_name"], "mutual_info": t["mutual_info"],
                "significant": bool(t.get("significant_bonferroni"))} for t in tests[:top]]
    shap = JsonIO.read(exp).get("global_importance", [])[:top] if exp.exists() else []
    return {"dataset_id": ds_id, "model": model, "trained": exp.exists(), "signal_ranking": ranking, "shap": shap}
