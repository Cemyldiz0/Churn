# Cuvio – Jenerik Churn Sistemi: Nasıl Çalışır

Bu belge sistemi parça parça anlatır: her parça ne yapar, hangi dosyada durur, neyi alıp neyi üretir.
Kısa cevap: **herhangi bir churn tablosu yüklenir → kolonlar otomatik anlaşılır → kullanıcı onaylar → model eğitilir → grafikler kolon sayısı kadar kendiliğinden oluşur.**

```
 Excel/CSV ──► 1 Profil ──► 2 NLP (kural → embedding → LLM) ──► 3 MANIFEST (taslak)
                                                                     │  kullanıcı düzeltir + onaylar
                                                                     ▼
 6 Arayüz ◄── 5 Grafik/analitik API ◄── 4 Pipeline: temizlik → özellik → eğitim → SHAP
```

Çalıştırma:

```bash
uvicorn cuvio.api.app:app --port 8000        # API  (http://localhost:8000/docs)
cd frontend && npm run dev                    # Arayüz (http://localhost:5173)
python scripts/model_bundle.py fetch          # hazır modeller (GitHub Release) – ilk kurulumda bir kez
python -m pytest tests -q                     # testler
```

---

## 0. Merkezdeki fikir: manifest

"Hangi kolon modele girer, hangisi sızıntı, hangisi kategorik" kararları kodda değil, veri setine ait bir JSON dosyasında durur: **manifest**. Kodun hiçbir yerinde kolon adı geçmez.

| Alan | Anlamı |
|---|---|
| `role` | Kolon teknik olarak ne? `target · id · leakage · date · binary · categorical · ordinal · numeric · text · ignore` |
| `concept` | İş anlamı ne? Ontolojideki bir kimlik: `monetary`, `tenure`, `complaints`… ya da boş |
| `use_in_model` | Modele girsin mi |
| `confidence`, `source`, `reason` | Sistem ne kadar emin, kararı hangi katman verdi, neden |
| `standardized` | z-score'lanmış görünüyor (eğitimde seviye numarasına çevrilir) |
| `derived` | Başka kolonlardan türetilmiş (CLV bloğu); "core" deneyine girmez |
| `duplicate_of`, `warnings` | Kopya / şüpheli sızıntı / çok kategorili uyarıları |

Manifest önce **taslak** (`draft`) üretilir, kullanıcı onaylayınca **onaylı** (`approved`) olur. Eğitim yalnızca onaylı manifest ile başlar.

- Kod: `cuvio/schemas/manifest.py` · JSON Schema: `GET /api/manifest/schema`
- Pipeline köprüsü: `Manifest.to_schema()` manifest'i pipeline'ın okuduğu `DatasetSchema`'ya çevirir.

---

## 1. Yükleme ve profil (Faz 1)

**Ne yapar:** Dosyayı kaydeder, her kolonun "kimlik kartını" çıkarır.

- `POST /api/datasets` → dosya `data/datasets/<id>/raw.*` altına yazılır, kayıt SQLite'a (`data/datasets/registry.db`) düşer.
- Profil (`profile.json`): tip, eksik oranı, benzersiz sayısı, dağılım, en sık değerler ve **yapısal ipuçları**:

| İpucu | Nasıl anlaşılır | Neye yarar |
|---|---|---|
| `zscore_like` | ortalama ≈ 0, std ≈ 1 | "standardize edilmiş" etiketi |
| `equally_spaced` | az sayıda, eşit aralıklı, tamsayı olmayan seviye | z-score'lanmış sayım → ordinal |
| `yes_no` | iki değer | ikili kolon + hangi değer "1" |
| `date_like` | değerlerin %95'i tarih olarak ayrışıyor | tarih rolü |
| `id_candidate` | neredeyse her satır farklı | kimlik rolü |
| `probability_like` | 0–1 arası sürekli | sızıntı şüphesi |
| `numeric_text` | metin ama %95'i sayı (`"29.85"`) | sayıya çevir |
| `small_int` | 3–12 değerli tamsayı | sayım mı, seviye mi, kod mu? (kavrama sorulur) |

Hedef biliniyorsa her kolonun **tek başına ayırt etme gücü** (AUC) de hesaplanır; sızıntı kontrolü ve "en güçlü sinyal" sıralaması bunu kullanır.

- Kod: `cuvio/nlp/profile.py`, `cuvio/datasets/store.py`

---

## 2. NLP ile kolonları anlama (Faz 2 – projenin çekirdeği)

**Ne yapar:** Her kolona rol ve kavram verir. Üç katman sırayla çalışır; biri karar verirse sonraki devreye girmez.

| Katman | Yöntem | Hangi kolonlarda karar verir |
|---|---|---|
| 1. Kural | Profil ipuçları + ad kalıpları (`prob_`, `_id`…) + ontoloji sözlüğünde birebir eşleşme | Yapıdan belli olanlar: kimlik, tarih, ikili, sabit kolon, z-score'lanmış ordinal |
| 2. Embedding | Çok dilli sentence-transformer (`paraphrase-multilingual-MiniLM-L12-v2`). Kolon adı (ve kategorik kolonlarda örnek değerler) ontolojideki ifadelerle karşılaştırılır | Kavram ataması: `aylik_fatura_tutari` ≈ `monthly charges` |
| 3. LLM | Claude, JSON şemalı çıktı | Embedding'in kararsız kaldığı kolonlar ve bulunamayan hedef kolon |

**Embedding ne zaman "eminim" der?** Benzerlik ≥ 0.62 **ve** ikinci adayla fark ≥ 0.04 (`Settings.embedding_accept`, `embedding_margin`). Bu kural ölçümle konuldu: yanlış eşleşmelerin neredeyse hepsinde skor yüksek ama fark küçüktü (`scripts/eval_embedding_only.py`). Fark küçükse kolon kavramsız kalır ve LLM'e gider.

**Ontoloji** (`schemas/ontology.json`, sınıf: `cuvio/schemas/ontology.py`): kavramların **tek kaynağı**; 46 kavram, her biri için Türkçe + İngilizce eş anlamlılar, açıklama, aile (harcama, kullanım, demografi…) ve doğal tip. Doğal tip, yapıdan anlaşılamayan durumu çözer: 4 değerli bir tamsayı kolon `device_type` kavramındaysa **kategorik**, `add_on` kavramındaysa **sayım**dır.

**NLP'den bağımsız istatistik kontrolleri** (isimden etkilenmez):

- **Sızıntı:** tek başına AUC ≥ 0.98 (`Settings.leak_auc`) **ve** kolon bir olasılık/skor görünümündeyse → `leakage`, modelden çıkar. AUC ≥ 0.999 ise görünüme bakılmadan çıkar.
- **Şüpheli sızıntı:** AUC ≥ 0.98 ama sıradan bir iş kolonuysa (Data_2025'te `monetary`, 0.993) → kolon kalır, `suspected_leakage` uyarısı alır ve **o kolon olmadan ikinci bir model** eğitilir.
- **Kopya kolon:** Bir kolon diğerinden birebir türetilebiliyorsa (her `clv_segment` değerinin tek bir `clv_emoji` karşılığı var) kaba olan atılır. Çok kategorili alt kırılım (32 ilçe → 8 il) varsa az kategorili olan tutulur.

**Gizlilik:** LLM'e ham satır gitmez. Yalnızca kolon adı, tip özeti ve en fazla 4 maskelenmiş örnek değer gider (e-posta ve 5+ haneli sayılar gizlenir). Kimlik kolonlarından örnek hiç gönderilmez.

- Kod: `cuvio/nlp/analyzer.py` (akış), `cuvio/nlp/layers.py` (üç katman), `cuvio/core/helpers/text_helpers.py` (ad normalizasyonu + maske)

---

## 3. Kolon İnceleme: insan onayı

NLP yanılabilir; bu yüzden son söz kullanıcıdadır.

- Arayüz: **Column Review** sayfası. Her kolon için önerilen rol, kavram, güven çubuğu, kararı veren katman ve gerekçe.
- Kullanıcı rolü/kavramı değiştirir, kolonu modelden çıkarır. Değişen kolonun kaynağı `user`, güveni %100 olur.
- Her düzenleme manifest'i taslağa döndürür; **Approve manifest** ile kesinleşir.
- API: `GET/PUT /api/datasets/{id}/manifest`, `POST …/manifest/approve`, `POST …/analyze` (baştan analiz)
- Kod: `cuvio/datasets/editor.py` (düzeltmelerin manifest'e işlenmesi)

---

## 4. Pipeline: manifest'ten modele (Faz 3)

`POST /api/datasets/{id}/train` arka planda bir iş başlatır; ilerleme `GET …/job` ile yüzde olarak izlenir.

| Adım | Ne yapar | Kod |
|---|---|---|
| Temizlik | Sızıntı/atılacak kolonlar çıkar · Yes/No → 0/1 · z-score'lu seviyeler → 0..k-1 · metin-sayılar sayıya · tarihler tarihe. Öğrenilen her şey kaydedilir; canlı tahminde **aynı** dönüşüm uygulanır | `cuvio/data/cleaner.py` |
| Özellik üretimi | Plugin grupları. Her türev, ihtiyaç duyduğu kavram veri setinde yoksa kendini atlar | `cuvio/features/groups/` |
| Eğitim | %80/%20 ayrım, 5 katlı çapraz doğrulama, Random Forest. İsteğe bağlı karşılaştırma: LR, XGBoost, LightGBM, CatBoost | `cuvio/modeling/` |
| Açıklama | SHAP: global, segment bazlı, tekil müşteri | `cuvio/explain/` |
| Segmentasyon | K-Means (yeterli sayısal kavram varsa) | `cuvio/segmentation/` |

**İki model kaydedilir:**

- `production` – tüm özelliklerle.
- `behavioral` – harcama kolonu ve şüpheli sızıntı kolonları **olmadan**. Etiket tek bir kolona neredeyse deterministik bağlıysa gerçekten öğrenilebilir sinyali bu model gösterir.

**Plugin grupları** (`cuvio/features/groups/`):

| Grup | Gereken kavramlar | Ürettikleri |
|---|---|---|
| `demographic` | age, occupation, customer_type | yaş grubu, meslek × tip |
| `package` | package, next_best_offer | paket kademesi, öneri yükseltme mi |
| `rfm` | frequency, recency, tenure, signup_date | tek seferlik müşteri, alım hızı, kayıt ayı; hazır kıdem yoksa tarihten kıdem |
| `usage` | data_usage, package | ortalama üstü kullanım, yoğun kullanıcı |
| `friction` | complaints, cs_calls, satisfaction | hizmet sürtünme skoru |
| `ratios` | total_spend, tenure, monetary | dönem başına harcama, harcama eğilimi |
| `value` | total_spend ya da monetary — **yalnızca veri setinde CLV/segment yoksa** | tahmini müşteri değeri ve değer dilimi (modele girmez; raporlama ve retention için) |

**CLV'si olmayan veri setleri (ör. IBM Telco).** Veri setinde CLV skoru ya da değer segmenti yoksa `value` grubu harcamadan bir **tahmini değer** (`est_value`) ve çeyrek dilimlerini (`est_value_tier`: Low/Mid/High/Top value) üretir. Dashboard'daki "value at risk", segment kartları, segment bazlı SHAP ve retention matrisi bu kolonlarla çalışır. Bu bir CLV modeli değildir (geleceği tahmin etmez); arayüzde "estimated" olarak etiketlenir.

Çıktılar: `data/datasets/<id>/processed/` (temiz ve özellikli veri) ve `data/datasets/<id>/models/` (modeller, metrikler, SHAP).

- Kod: `cuvio/datasets/pipeline.py`

---

## 5. Grafik ve analitik API (Faz 4)

`GET /api/datasets/{id}/charts` manifest'teki **her kolon için bir grafik tanımı** döndürür. Tip rolden seçilir:

| Rol | Grafik |
|---|---|
| binary / categorical (≤ 20 kategori) | kategori başına churn oranı + müşteri sayısı |
| categorical (çok kategorili) | en sık 15 kategori + "Diğer" |
| numeric | churn eden/kalan dağılımı + 10'luk dilimlerde churn oranı |
| ordinal | seviye başına churn oranı |
| date | aylık kohort churn trendi |
| target | sınıf dağılımı |
| id / leakage / ignore / text | grafik yok; kartta uyarı ve gerekçe |

Diğer uçlar: `…/segments?by=<kolon>` (seçilen kolona göre kırılım), `…/drivers` (istatistiksel sinyal sıralaması + SHAP ilk N).

- Kod: `cuvio/datasets/charts.py`, `cuvio/api/routers/datasets.py`

---

## 6. Arayüz (Faz 5)

| Sayfa | Ne gösterir |
|---|---|
| **Datasets** | Yükleme, liste, durum, eğitim ilerleme çubuğu, etkinleştirme |
| **Column Review** | Manifest tablosu: düzelt + onayla |
| **Column Analysis** | Kolon başına bir kart; rol filtresi, "en güçlü sinyal" sıralaması |
| Dashboard, Single/Batch Prediction, Explainability, Segmentation, Retention, Model Performance, Admin | **Etkin** veri setinin modeliyle çalışır. Tahmin formu şemadan üretilir |

**Arayüz veri setine göre şekillenir.** `GET /api/health` üç şey bildirir: `modules` (hangi bölümler anlamlı: değer, kümeleme, öneri motoru, zaman eğilimi, SHAP), `segment_tiers` (her segmentin değer kademesi) ve `risk_bands` (risk sınırları). Arayüzde segment adı ya da kolon adı yazılı değildir: karşılığı olmayan sayfa menüden kalkar, bölüm gizlenir, renkler kademeden gelir (`frontend/src/constants.js`, `ModelContext.jsx`).

| | |
|---|---|

Aynı anda tek bir veri seti "servis edilir". Eğitim bitince veri seti otomatik etkinleşir; Datasets sayfasından başka birine ya da gömülü Data_2025'e dönülür.

---

## 7. Veri dosyaları

| Dosya | Ne |
|---|---|
| `data/raw/Data_2025.xlsx` | Özgün veri: 10.000 satır × 39 kolon (dokunulmaz) |
| `data/synthetic/Data_2025_synthetic_30000.xlsx` | 30.000 sentetik satır + `.quality.json` kalite raporu |
| `data/external/ibm_telco_churn.csv` | Halka açık IBM Telco: 7.043 gerçek satır, 21 kolon |
| `data/test/Data_2025_tr.xlsx` | Data_2025'in Türkçe adlı, sırası karışık kopyası (NLP testi) |

**Sentetik veri nasıl üretilir** (`python -m cuvio.synth --input … --target … --rows N`): kolonlar sırayla üretilir; her kolon, önceki kolonlar üzerine kurulan bir karar ağacının yaprağındaki gerçek değerlerden örneklenir (synthpop yöntemi). Birbirinden türeyen kolonlar (ilçe → il, segment → emoji) üretilmez, tablodan türetilir; böylece ilişkiler bozulmaz. Üretilen satırlar gerçek müşteri değildir.

---

## 8. Genişletme

**Yeni kavram eklemek:** `schemas/ontology.json` içine bir kayıt yazın (`id`, `family`, `kind`, `en`, `tr`, `description`, `synonyms`). Kod değişikliği gerekmez; embedding katmanı açılışta yeniden hesaplar.

**Yeni özellik plugin'i yazmak:**

```python
# cuvio/features/groups/benim_grubum.py
class BenimGrubum(FeatureGroup):
    name = "benim"
    def specs(self):
        return [FeatureSpec("sikayet_orani", [Roles.COMPLAINTS, Roles.TENURE],
                            lambda df, g: g.series(df, Roles.COMPLAINTS) / (g.series(df, Roles.TENURE) + 1))]
```

`groups/__init__.py` içindeki `DEFAULT_GROUPS` listesine ekleyin. Gereken kavramlar manifest'te yoksa özellik atlanır. Plugin'in kullandığı kavram `Roles` içinde (`cuvio/core/constants.py`) tanımlı ve ontolojide `"pipeline": true` olmalıdır; bu eşleşmeyi bir test denetler. Yeni özelliğin adı `Derived`, etiketi `Labels.DERIVED` içine yazılır.

**Bir eşiği değiştirmek:** bütün eşikler `cuvio/core/config.py` içindeki `Settings` sınıfındadır. Tüm kurulum için `CUVIO_SETTINGS=<dosya.json>`, tek bir veri seti için `data/datasets/<id>/settings.json` yazın; örnek: `{"embedding_accept": 0.7, "risk_high": 0.5}`.

**Retention kurallarını değiştirmek:** `schemas/retention_rules.json`. Kurallar segment adıyla değil **değer kademesiyle** yazılır (`top … low`, `unprofitable`, `*`). Bir veri setinin segmentleri kademelere önce `aliases` tablosuyla (vip, gold, basic…), yoksa küçükten büyüğe sıralarına göre eşlenir.

---

## 9. Bilinen sınırlar

- **Metin kolonları (Faz 6) yapılmadı.** `text` rolündeki kolonlar tanınır ama modele girmez, grafiği çizilmez.
- **Tahmini değer bir CLV modeli değildir.** CLV kolonu olmayan veri setlerinde değer, geçmiş harcamanın çeyrek dilimidir; gelecek değeri tahmin etmez.
- **Retention tablosundaki maliyet ve uplift değerleri varsayımdır**; iş birimi tarafından doldurulmalıdır.
- **Embedding tek başına her adı çözemez.** Ontolojide hiç geçmeyen adlarda kavramların yaklaşık %75–85'ini doğru bulur, kalanında kararsız kalır; bu yüzden LLM katmanı ve insan onayı vardır.
- **Eğitim işleri sunucu belleğinde çalışır.** Sunucu yeniden başlarsa süren eğitim kaybolur; veri seti "failed" olarak işaretlenir, yeniden eğitin. Tek işçi (worker) ile çalıştırılmalıdır.
- **API'de kimlik doğrulama yok.** Demo/yerel kullanım içindir; internete açılacaksa önüne kimlik doğrulayan bir katman konmalıdır. Yüklenen dosyalar `Settings.max_upload_mb` (varsayılan 50 MB) ile sınırlıdır.
- **Modeller repoda değil, GitHub Release'te.** `.joblib` dosyaları yalnızca `docker/constraints.txt` içindeki kütüphane sürümleriyle açılır.
