# Cuvio – Mimari ve Kod Yapısı

Bu belge kodun nasıl düzenlendiğini anlatır. Sistemin uçtan uca nasıl çalıştığı (yükleme → NLP → onay → eğitim → grafikler) için `06_jenerik_sistem.md` dosyasına bakın.

## 1. Katmanlar

```
┌─────────────────────────────────────────────────────────────────────────┐
│ ARAYÜZ  frontend/src  (React 18 + Vite + visx; nginx ile servis)        │
│  pages/ · components/ · api.js (tek istemci) · ModelContext · constants │
└──────────────▲──────────────────────────────────────────────────────────┘
               │ HTTP/JSON  /api/*
┌──────────────┴──────────────────────────────────────────────────────────┐
│ API  cuvio/api  (FastAPI)                                               │
│  routers/   HTTP uçları – yalnızca delege eder                          │
│  services/  ScoringService · AnalyticsService · InsightService          │
│  state.py   AppState: aktif veri setinin modelleri, şeması, kuralları   │
│  runtime.py Runtime: hangi veri seti aktif, nasıl yüklenir              │
├─────────────────────────────────────────────────────────────────────────┤
│ VERİ SETİ YAŞAM DÖNGÜSÜ  cuvio/datasets                                 │
│  store (SQLite kayıt + dosyalar) · pipeline (analiz → eğitim işi)       │
│  editor (manifest düzeltmeleri) · charts (kolon başına grafik)          │
├─────────────────────────────────────────────────────────────────────────┤
│ PIPELINE ADIMLARI                                                       │
│  nlp/ kolonları anla → data/ temizle → features/ türet →                │
│  modeling/ eğit → explain/ SHAP·LIME → segmentation/ K-Means            │
│  retention/ kademe × risk aksiyonları · insights/ Claude yorumu         │
├─────────────────────────────────────────────────────────────────────────┤
│ ŞEMALAR  cuvio/schemas            │ ÇEKİRDEK  cuvio/core                │
│  dataset  (DatasetSchema)         │  constants  bütün sabitler          │
│  manifest (ColumnSpec, Manifest)  │  config     Paths + Settings        │
│  ontology (Concept, Ontology)     │  helpers/   sınıf tabanlı yardımcı  │
│  api      (istek gövdeleri)       │                                     │
└─────────────────────────────────────────────────────────────────────────┘
   Veri dosyaları: schemas/*.json · data/ · artifacts/ (git dışı; GitHub Release'ten)
```

Bağımlılık yönü tektir: `core` hiçbir şeyi içe aktarmaz → `schemas` yalnızca `core`'u → pipeline adımları `core` + `schemas`'ı → `datasets` adımları → `api` hepsini.

## 2. Klasörler

| Yer | İçerik |
|---|---|
| `cuvio/core/constants.py` | **Bütün sabitler**: iş kavramları (`Roles`), kolon rolleri (`ColumnRoles`), türev özellik adları (`Derived`), risk seviyeleri, değer kademeleri (`ValueTiers`), dosya adları (`Files`), ortam değişkenleri (`Env`), arayüz etiketleri (`Labels`) |
| `cuvio/core/config.py` | `Paths` (klasör düzeni) ve `Settings` (**bütün eşikler**: sızıntı AUC'si, embedding kabul eşiği, profil oranları, risk bantları, yükleme sınırı) |
| `cuvio/core/helpers/` | Sınıf tabanlı yardımcılar: `TableIO`, `JsonIO`, `StatsHelper`, `TextHelper`, `EnvHelper`. Modüller ortak işleri bunlar üzerinden yapar |
| `cuvio/schemas/` | Şema sınıfları. JSON veri dosyaları kökteki `schemas/` klasöründedir |
| `schemas/` | `ontology.json` (kavramların tek kaynağı) · `retention_rules.json` (kademe × risk aksiyonları) · `data_2025.json` (gömülü veri setinin şeması) |
| `cuvio/nlp/` | `ColumnProfiler`, üç eşleştirme katmanı (`LexicalMatcher`, `EmbeddingMatcher`, `LLMResolver`), `ColumnAnalyzer` |
| `cuvio/data/` | `DataCleaner`, `DataProfiler`, `DataVisualizer`, `DataService` |
| `cuvio/features/` | `FeatureBuilder` + plugin grupları (`groups/`) |
| `cuvio/modeling/` | `ModelCatalog`, `ChurnTrainer`, `Evaluator`, `ModelRegistry`, `ModelingService` |
| `cuvio/explain/`, `segmentation/`, `retention/`, `insights/`, `synth/` | SHAP/LIME · kümeleme · aksiyon matrisi · LLM yorumu · sentetik veri |
| `scripts/` | `model_bundle.py` (model paketini üret / indir) · `eval_embedding_only.py` (embedding eşiğinin ölçümü) |
| `tests/` | API, veri seti hattı, NLP, çekirdek ve regresyon testleri; `golden/` sabit referanslar |

## 3. Jenerik yapıyı koruyan kurallar

1. **Kodda kolon adı yok.** Pipeline "monetary rolündeki kolon" diye sorar; hangi kolon olduğu manifest'ten (ya da `schemas/<ad>.json`) gelir.
2. **Kavramların tek kaynağı ontoloji.** `Roles`, ontolojide `pipeline: true` olan kavramların kimlikleridir; bir test ikisinin birebir aynı olduğunu denetler. Kolon adından kavram tahmini yalnızca NLP katmanında yapılır.
3. **Sabitler `constants.py`, eşikler `Settings`.** Bir eşik tüm kurulum için (`CUVIO_SETTINGS`) ya da tek bir veri seti için (`data/datasets/<id>/settings.json`) ezilebilir.
4. **Eksik kavram hata değildir.** Her türev özellik gereken kavram yoksa kendini atlar; API hangi bölümlerin anlamlı olduğunu `/api/health → modules` ile bildirir, arayüz buna göre sayfa/bölüm gizler.
5. **Değer ve segment her veri setinde var.** Veri setinin kendi CLV skoru/segmenti yoksa harcamadan tahmini değer ve dilimi üretilir (`features/groups/value.py`).
6. **Retention kuralları kademeyle yazılır**, segment adıyla değil (`ValueTiers`).

## 4. Modeller repoda değil

Eğitilmiş modeller (`artifacts/`) ve işlenmiş veri (`data/processed/`) git'e girmez. Gömülü veri setinin paketi bir GitHub Release'e asset olarak yüklenir; `model_bundle.json` etiketi, dosya adını ve sha256 özetini sabitler.

```bash
python scripts/model_bundle.py fetch     # indir + sha256 doğrula + aç (Docker build de bunu yapar)
python scripts/model_bundle.py pack      # yeniden eğittikten sonra: dist/<asset> üret, sha256'yı güncelle
```

`.joblib` dosyaları yalnızca `docker/constraints.txt` içindeki kütüphane sürümleriyle açılır; Release notunda bu sürümler ve eğitim komutları yazar.

## 5. Kalite kapıları

- `ruff check .` – kullanılmayan import/değişken, import sırası, yaygın hatalar (ayarlar `pyproject.toml`).
- `vulture` – ölü kod raporu (bilgi amaçlı; FastAPI uçları ve dataclass alanları yanlış alarm verir).
- `python -m pytest tests -q` – testler. `tests/test_regression.py` gömülü modellerin kilitli test setindeki AUC'sinin `tests/golden/data_2025_metrics.json` içindeki **sabit** referansın ±0.01 aralığında kaldığını denetler.
- `.github/workflows/ci.yml` her push ve PR'da bunları ve frontend build'ini çalıştırır.
