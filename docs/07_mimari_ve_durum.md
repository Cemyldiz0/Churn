# Cuvio – Mimari, Yapılanlar ve Kalanlar

## Bölüm A. Mimari: en baştan nasıl kurduk

### A.1 Kurulum sırası (kronolojik)
1. **Veri denetimi** → sızıntı, mükerrer ID, türev kolonlar tespit edildi, kolon kararları yazıldı.
2. **Proje iskeleti** → `ml/`, `backend/`, `frontend/`, `data/`, `docs/`, `reports/` klasörleri; eski React prototipi `frontend/` altına taşındı.
3. **ML çekirdeği** → `config.py` (kararlar) → `prep.py` (temizlik) → `features.py` (türevler) → `eda.py` (istatistik) → `train.py` (7 model × 3 deney, MLflow, registry) → `explain.py` (SHAP/LIME).
4. **API sözleşmesi** → `schemas.py` önce yazıldı; frontend ve backend bu sözleşmeye göre bağımsız geliştirildi.
5. **Backend** → `services.py` (iş mantığı) → `routers.py` (HTTP) → `main.py` → pytest.
6. **Frontend** → tek dosya sayfalara bölündü, `api.js` + `ModelContext` ile gerçek API'ye bağlandı; headless Chrome ile görsel doğrulama.
7. **Paketleme** → Dockerfile'lar, nginx, docker-compose, README.
8. **İş + LLM katmanı** → eşik optimizasyonu, `llm.py`, InsightCard, ThresholdOptimizer.

### A.2 Katmanlı mimari

```
┌──────────────────────────────────────────────────────────────────────┐
│ KULLANICI ARAYÜZÜ  (React 18 + Vite + Recharts, nginx ile servis)    │
│  Dashboard · Single · Batch · Explainability · Segmentation ·        │
│  Retention · Model Performance · Admin                               │
│  api.js (tek istemci) · ModelContext (aktif model/ayarlar)           │
└───────────────▲──────────────────────────────────────────────────────┘
                │ HTTP/JSON  (/api/*  → nginx proxy → backend:8000)
┌───────────────┴──────────────────────────────────────────────────────┐
│ API KATMANI  (FastAPI)                                               │
│  routers.py  → 15 endpoint, sadece delege eder                       │
│  schemas.py  → Pydantic sözleşme (girdi/çıktı tipleri, varsayılanlar)│
├──────────────────────────────────────────────────────────────────────┤
│ SERVİS KATMANI  (services.py – HTTP bilmez, test edilebilir)         │
│  ChurnService                                                        │
│   ├ skorlama (clean_dataframe → build_features → pipeline)           │
│   ├ tekil SHAP (PermutationExplainer, önbellekli)                    │
│   ├ toplu iş (xlsx/csv → skor → csv, job_id)                         │
│   ├ dashboard / segments (K-Means k=4) / retention matrisi           │
│   ├ eşik optimizasyonu (FP/FN maliyet, kilitli test seti)            │
│   ├ ayarlar (eşik, aktif model → settings.json)                      │
│   └ InsightEngine (llm.py: Claude ↔ şablon düşüşü, 1 saat önbellek)  │
├──────────────────────────────────────────────────────────────────────┤
│ ML ARTEFAKTLARI  (ml/models/ – eğitimde üretilir, serviste okunur)   │
│  champion.joblib · behavioral.joblib (pipeline = one-hot + model)    │
│  ordinal_map.json · metrics.json · explain_champion.json ·           │
│  explain_behavioral.json                                             │
├──────────────────────────────────────────────────────────────────────┤
│ ML PIPELINE  (ml/src/ – çevrimdışı, tekrar üretilebilir)             │
│  config → prep → features → eda → train (MLflow) → explain           │
├──────────────────────────────────────────────────────────────────────┤
│ VERİ  data/raw/Data_2025.xlsx → data/processed/churn_clean.parquet   │
│       → churn_features.parquet                                       │
└──────────────────────────────────────────────────────────────────────┘
   Dış servisler: Anthropic API (LLM) · MLflow UI (deney takibi, dev)
   Paketleme: Docker Compose (backend + frontend [+ mlflow profile])
```

### A.3 Veri akışları

**Eğitim (çevrimdışı):**
`Data_2025.xlsx` → prep (sızıntı at, ordinal) → features (17 türev) → train (80/20, 5-fold CV, 21 koşu) → registry (2 model) + metrics.json → explain (SHAP/LIME JSON + grafik).

**Tekil tahmin (canlı):**
Form → `POST /predict` → `clean_dataframe` (kaydedilmiş ordinal eşleme) → `build_features` → pipeline.predict_proba → SHAP (ilk 8 sürücü) → risk seviyesi + CLV segmenti → retention kuralı → yanıt. İsteğe bağlı `POST /insights` ile LLM açıklaması.

**Toplu tahmin:**
Excel yükle → aynı temizlik/özellik → skor → `data/jobs/{id}.csv` → önizleme + indirme linki.

**Yönetim:**
Admin → `PUT /settings` (eşik, aktif model) → tüm sayfalar `ModelContext` ile yenilenir. `POST /optimize/threshold` → maliyet eğrisi → "Apply".

### A.4 Teknoloji seçimleri ve gerekçeleri
| Katman | Seçim | Neden |
|---|---|---|
| ML | pandas, scikit-learn, XGBoost, LightGBM, CatBoost, SHAP, LIME, MLflow | Öneride taahhüt; endüstri standardı; MLflow deney kanıtı |
| API | FastAPI + Pydantic | Python ML ile aynı dil, otomatik Swagger, tip güvenli sözleşme |
| UI | React + Vite + Recharts | Mevcut prototip; bileşen tabanlı; grafik kütüphanesi hazır |
| Servis | nginx | Statik dosya + ters proxy, üretim standardı |
| Depolama | parquet, joblib, JSON, SQLite (MLflow) | Sıfır kurulum, taşınabilir |
| Paketleme | Docker Compose | Tek komutla demo, ortam bağımsız |
| LLM | Anthropic SDK, claude-opus-5-5 | Önerideki LLM katmanı; düşük effort ile maliyet kontrolü |
| Test | pytest + FastAPI TestClient; Playwright + Chrome (görsel) | HTTP ve iş mantığı birlikte; görsel regresyon |

---

## Bölüm B. Yapılanlar (başlıklara göre)

### B.1 Veri
- 39 kolon profillendi; sızıntı (prob_0/prob_1, %99,1 uyum) ve mükerrer ID tespit edildi.
- CLV bloğunun RFM türevi olduğu, clv_emoji'nin clv_segment kopyası olduğu kanıtlandı.
- 5 standardize kolon ordinal seviyeye çevrildi; eşleme JSON olarak kaydedildi.
- Temiz parquet (10.000 × 34) ve otomatik özellik sözlüğü üretildi.

### B.2 Özellik mühendisliği
- 17 türev özellik (demografi, paket tier, RFM/zaman, hizmet sürtünmesi, kullanım).
- `data_usage_pos` ham kolondan güçlü çıktı (−0,49 vs −0,40).
- Üç deney seti tek fonksiyondan (A: 39, B: 44, C: 38 özellik).
- Training-serving skew hatası (std = NaN) bulunup sabitlerle düzeltildi.

### B.3 EDA
- Tüm özelliklere aynı test: Mann-Whitney / ki-kare, rank-biserial / Cramér's V, mutual information, Bonferroni.
- Etiketin harcama eşiği olduğu etkileşim ısı haritasıyla gösterildi.
- Çoklu bağlantı çiftleri listelendi (T ~ tenure_months 1,00 vb.).
- Rapor + 8 grafik + test sonuç CSV'si.

### B.4 Modelleme
- 7 model × 3 deney = 21 koşu, 5-fold stratified CV, MLflow (SQLite) kaydı.
- Precision@20 / Recall@20 iş metrikleri.
- Registry: champion (A / LogReg, test AUC 0,9997), behavioral (C / Soft Voting, test AUC 0,827, P@20 %94).
- metrics.json: CV ve test metrikleri, ROC, kalibrasyon, karışıklık matrisi, eşik taraması.
- Model dosyaları sıkıştırıldı (153 MB → 29 MB).

### B.5 Açıklanabilirlik
- Permütasyon SHAP (olasılık ölçeği), one-hot'tan özelliğe toplama.
- Global, segment bazlı (CLV segmenti / yaş grubu / müşteri tipi), etkileşim (TreeExplainer, gerekirse LightGBM vekil), LIME.
- İki model için JSON + 8 grafik; canlı tahminde aynı explainer.

### B.6 Backend
- 15 endpoint; schemas / services / routers / llm ayrımı.
- Tekil tahmin + SHAP + öneri; what-if; toplu Excel/CSV skorlama ve indirme.
- Dashboard özeti, K-Means (k=4) segmentler, CLV segment profilleri, retention matrisi (CLV kazancına göre sıralı), NBO dağılımı.
- Maliyet tabanlı eşik optimizasyonu (kilitli test setinde).
- Ayarların kalıcılığı; 14 pytest.

### B.7 Frontend
- 8 sayfa ayrı dosyalarda; ortak bileşenler; tek API istemcisi; model bağlamı.
- Form Data_2025 şemasında (5 bölüm, 30 alan); model seçici.
- Toplu yükleme/indirme, filtre, arama.
- Performans sayfası gerçek metriklerle; Admin'de eşik slider'ı, model seçici, eşik optimizasyonu kartı.
- InsightCard (LLM) üç sayfada; kaynak rozeti (Claude / şablon).
- Headless Chrome ile 8 sayfa görsel doğrulama, konsol hatası 0; favicon eklendi.

### B.8 Paketleme ve çalıştırma
- backend/Dockerfile, frontend/Dockerfile + nginx.conf, docker-compose.yml (backend + frontend + isteğe bağlı MLflow), .dockerignore, .gitignore, .env.example.
- README: Docker ile çalıştırma, geliştirme modu, pipeline'ı yeniden üretme komutları, proje yapısı.
- Çalıştırma: `docker compose up --build` → UI 8080, API 8000.

### B.9 LLM yorumlama katmanı
- `InsightEngine`: claude-opus-5-5, düşük effort, sistem promptu kuralları, 3 kapsam (executive / customer / segment), en/tr.
- Şablon düşüşü, 1 saat önbellek, refusal fallback, kısa hata mesajları, sağlık ekranında durum.
- Canlıda Türkçe ve İngilizce doğrulandı (örnek çıktılar belge 06'da).

### B.10 Dokümantasyon
- `01_veri_inceleme_raporu.md`, `02_proje_plani.md`, `03_cuvio_sistem_plani.md`, `04_feature_dictionary.md`, `05_eda_report.md`, `06_proje_anlatimi.md`, `07_mimari_ve_durum.md`, `README.md`.

---

## Bölüm C. Kalanlar

### C.1 Analitik (öneride taahhüt edilen)
- [ ] **Kaplan-Meier sağkalım analizi** (lifelines kuruldu): T + churn ile yaş grubu / meslek / müşteri tipi / paket eğrileri → "kaçıncı ayda kopuyorlar?"
- [ ] **DBSCAN ve GMM** kümeleme karşılaştırması; silhouette ve Davies-Bouldin ile doğrulama (öneri WP5, ekip arkadaşlarının paketi; altyapı senden).
- [ ] **PDP / ICE** grafikleri (öneri 7.3'te geçiyor; SHAP bağımlılık grafikleriyle karşılanabilir).

### C.2 Veri / model kararları
- [ ] `tenure_months` ile `T` birebir aynı → birini çıkar (öneri: tenure_months), yeniden eğit.
- [ ] Hiperparametre arama (Optuna veya GridSearch) – şu an makul sabit parametreler; C deneyinde kazanım olabilir.
- [ ] Model kartı (model card) belgesi: amaç, veri, sınırlar, adalet notu.

### C.3 Ürün
- [ ] Rol tabanlı erişim gerçek değil (öneride kavramsal). İstenirse basit JWT.
- [ ] Frontend ve ML pipeline için test yok (sadece backend'de 14 test).
- [ ] Toplu iş geçmişi listesi (jobs endpoint'i yalnızca indirme yapıyor).
- [ ] Adalet/bias kontrolü: yaş grubu ve müşteri tipine göre hata oranı karşılaştırması (öneri 8. bölüm etik taahhüdü).

### C.4 Sunum ve rapor
- [ ] Final raporu: öneri bölümlerine birebir eşleyerek (metodoloji → bulgular → değerlendirme → sınırlar).
- [ ] Öneri metnindeki "blank" yer tutucularını "Cuvio" ile değiştir.
- [ ] Sunum: 6 adımlık demo senaryosu (Dashboard → Admin model değişimi → Single + LLM → Batch → Explainability → Optimizasyon).
- [ ] Ekran görüntüleri ve grafikler rapora.

### C.5 Güvenlik / operasyon
- [ ] Sohbete yazılan API anahtarını proje sonunda iptal et, yenisini `.env`'e kendin yaz.
- [ ] Üretim senaryosu için: HTTPS, kimlik doğrulama, model yeniden eğitim planı (öneri kapsam dışı; "gelecek çalışma" olarak yaz).
