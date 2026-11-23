# Cuvio – Projede Ne Yaptık, Nasıl Yaptık, Neden Yaptık

Bu belge projeyi baştan sona anlatır. Amaç: her adımı kendin anlatabilmen ve jüride "neden böyle yaptın?" sorusuna cevap verebilmen. Her bölümde üç şey var: **ne yaptık**, **nasıl yaptık** (hangi dosya, hangi yöntem), **neden böyle yaptık** (alternatifler ve gerekçe). Sonunda muhtemel jüri soruları ve cevapları var.

---

## 0. Projenin tek cümlelik özeti

Cuvio, telekom müşteri verisini alıp her müşteri için **"gidecek mi, neden, ne kadar değerli, ne yapmalıyız"** sorularını cevaplayan bir karar destek sistemidir. Makine öğrenmesi modeli churn olasılığını üretir, SHAP ve LIME nedenini açıklar, segmentasyon müşteriyi gruplar, iş katmanı maliyet tabanlı eşik ve aksiyon önerir, LLM katmanı bunları yönetici diline çevirir. Hepsi FastAPI arka ucu ve React arayüzüyle, Docker ile tek komutta çalışır.

---

## 1. Veri inceleme (Adım 0)

### Ne yaptık
`Data_2025.xlsx` dosyasını 39 kolon, 10.000 satır olarak profilledik: tip, eksik değer, benzersiz değer sayısı, her kolonun churn ile ilişkisi.

### Ne bulduk (projeyi şekillendiren bulgular)
| Bulgu | Anlamı | Kararımız |
|---|---|---|
| `prob_0` / `prob_1` kolonları, churn ile %99,1 örtüşüyor | Veri dosyasında hazır gelen tahmin olasılıkları (veri setini üreten kaynak hesaplamış, bizim modelimiz değil); hedefi sızdırıyor (**leakage**) | Kesinlikle atıldı |
| `churn`, `monetary` ile korelasyon −0,86; sadece monetary + veri kullanımıyla lojistik regresyon %97 doğruluk | Etiket büyük ihtimalle harcama üzerinde bir **eşik kuralıyla** üretilmiş (sentetik veri) | "Davranışsal model" deneyi tasarlandı |
| `customer_id` tekil değil: 6.338 benzersiz / 10.000; mükerrerlerin yaşı, ili, paketi farklı | ID anlamlı bir anahtar değil | Atıldı, her satır bağımsız kayıt |
| CLV bloğu (`clv_score`, `clv_segment`, `expected_purchases`, `probability_alive`) RFM'den türetilmiş; `clv_emoji` = `clv_segment` | Aynı bilginin kopyaları | Modelde ham RFM kullanıldı, CLV ayrı deneyde test edildi |
| 7 kolon zaten z-score standardize; 5'i eşit aralıklı (aslında sayım) | Yorumlanabilirlik kaybı | Ordinal seviyeye (0..k) geri çevrildi |
| Telco davranış kolonları (şikayet, memnuniyet, çağrı merkezi, kontrat…) churn ile ilişkisiz (Cramér's V ≈ 0,04) | Sinyal yok | Modelde tutuldu ama ana sinyal olmadığı raporlandı |
| `district` → `province` iç içe (her ilde 4 ilçe) | Fazlalık | district atıldı |

### Neden önemli
Profesyonel bir projede ilk iş veriye güvenmemektir. Sızıntıyı bulup belgelemek, "model %99 başarılı" demekten çok daha değerlidir. Bu bulgular `docs/01_veri_inceleme_raporu.md` dosyasında.

---

## 2. Veri hazırlama (Adım 1) – `ml/src/prep.py`

### Ne yaptık
Ham Excel → temiz parquet. Adımlar sırasıyla:
1. **Yükleme** (`load_raw`).
2. **Sızıntı ve gereksiz kolonları atma** (`drop_columns`): prob_0, prob_1, customer_id, clv_emoji, district. Script, atmadan önce prob_1 ile churn uyumunu ölçüp yazdırır (%99,1) – raporda kanıt.
3. **Tip düzeltme** (`fix_types`): tarih dönüşümü, Yes/No → 1/0, paket metinlerini kısaltma ("Youth 15GB – 15GB – 1000 SMS…" → "Youth 15GB"), CLV segment adını tek kelimeye indirme.
4. **Ordinal geri çevirme** (`learn_ordinal_map` + `apply_ordinal_map`): eşit aralıklı z-score değerleri küçükten büyüğe sıralanıp 0..k-1 tam sayı yapılır. Eşleme **eğitim verisinden öğrenilir ve `ml/models/ordinal_map.json` olarak kaydedilir**; canlı tahminde aynı eşleme uygulanır, görülmemiş değer en yakın seviyeye gider.
5. **Mantık kontrolleri** (`sanity_checks`): eksik yok, hedef 0/1, recency ≤ T, sızıntı kolonu kalmadı. Biri bozulursa script durur.
6. **Özellik sözlüğü** otomatik üretilir: `docs/04_feature_dictionary.md`.

### Tasarım kararı: `clean_dataframe()`
Aynı temizlik hem eğitimde hem de canlıda (backend toplu yükleme, tekil tahmin) **tek fonksiyonla** yapılır. Böylece eğitim ile servis arasında fark oluşmaz (training-serving skew).

### Neden config.py?
Tüm kolon kararları (`LEAKAGE_COLS`, `DROP_COLS`, `CLV_COLS`, `ORDINAL_RECODE_COLS`, deney setleri, model kaydı) `ml/src/config.py` dosyasında, her birinin yanında "neden" yorumu var. Bir karar değişince tek yer düzenlenir.

---

## 3. Özellik mühendisliği (Adım 2) – `ml/src/features.py`

### Ne yaptık
`build_features(df)` fonksiyonu 17 türev kolon üretir:

| Grup | Özellikler | Mantık |
|---|---|---|
| Demografi | `age_group` (18-25/26-35/36-45/46-55/56-60), `occ_x_type` (meslek × bireysel/kurumsal) | Raporlama ve hedefleme ekseni |
| Paket | `pkg_tier` (0-7 sıra), `nbo_tier`, `nbo_tier_delta`, `nbo_is_upgrade` | Paket büyüklüğünü sayıya çevirme; öneri motorunun teklifi yükseltme mi? |
| RFM / zaman | `is_one_time` (frequency==0), `days_since_last` (T − recency), `purchase_rate`, `tenure_months`, `signup_month` | BG/NBD tanımlarından türetilmiş müşteri yaşam döngüsü ölçüleri |
| Hizmet sürtünmesi | `friction_score` = şikayet + çağrı − memnuniyet, `low_satisfaction` | Üç zayıf sinyali tek skora toplama denemesi |
| Kullanım | `data_usage_pos` (kullanım > 0), `heavy_user` (> 1σ), `usage_vs_package` | Veride net eşik vardı: 0'ın altı churn ~%80, üstü ~%27 |

### Bulgu
`data_usage_pos` bayrağı ham veri kullanımından daha güçlü sinyal verdi (korelasyon −0,49 vs −0,40). Özellik mühendisliğinin somut katkısı.

### Önemli tasarım kararları
- **Encoding burada yapılmaz.** One-hot gibi dönüşümler `train.py` içindeki sklearn Pipeline'da. Böylece kaydedilen model dosyası encoding'i de içerir; backend ham satırı verip tahmin alır.
- **Öneri motoru kolonları modele girmez** (`action_columns`). `next_best_offer` başka bir modelin çıktısı; churn tahmininde değil, aksiyon ekranında kullanılır.
- **`feature_columns()` üç deney setini tek yerden üretir**: A (çekirdek, 39 özellik), B (CLV'li, 44), C (monetary'siz, 38).
- **Training-serving skew hatası ve düzeltmesi:** `usage_vs_package` için standart sapma veriden hesaplanıyordu; tek satırlık canlı tahminde std = NaN oldu ve model çöktü. Çözüm: sabitleri config'e yazmak (`PKG_TIER_MEAN/STD`). Jüride anlatmaya değer klasik üretim hatası.

---

## 4. Keşifsel veri analizi (EDA) – `ml/src/eda.py`

### Ne yaptık
39 özelliğin **hepsi** aynı istatistiksel prosedürden geçti; "ilginç" kolonlar seçilmedi.

| Özellik tipi | Test | Etki büyüklüğü |
|---|---|---|
| Sayısal (benzersiz > 10) | Mann-Whitney U (churn/kalan dağılımı farklı mı?) | Rank-biserial \|r\|, point-biserial korelasyon |
| Kategorik / ordinal | Ki-kare bağımsızlık | Cramér's V, kategoriler arası churn oranı aralığı |
| Hepsi | Mutual information (doğrusal olmayan bağımlılık) | bit |

Çoklu test düzeltmesi: **Bonferroni** (α = 0,05 / test sayısı). Karar ölçütü p-değeri değil **etki büyüklüğü**, çünkü 10.000 satırda önemsiz farklar bile "anlamlı" çıkar.

### Ne bulduk
- Etki ≥ 0,1 olan sadece 6 özellik: monetary (0,985), clv_segment (0,64), data_usage_pos (0,49), data usage (0,46), clv_score (0,38), usage_vs_package (0,34).
- **Etkileşim ısı haritası:** harcamanın en düşük 4 dilimi %100 churn, en yüksek 3 dilimi %0. Veri kullanımı sadece sınırdaki dilimde iş görüyor. → Etiket bir davranış değil, **harcama üzerinde eşik kuralı**.
- Çoklu bağlantı: `T` ~ `tenure_months` 1,00 (birebir aynı), `original_clv_score` ~ `is_one_time` 0,92, `clv_score` ~ `original_clv_score` 0,93.

### Çıktılar
`docs/05_eda_report.md`, `data/processed/eda_feature_tests.csv`, `reports/figures/eda_*.png` (8 grafik: sinyal sıralaması, dağılımlar, kategorik oranlar, korelasyon matrisi, karar yüzeyi, etkileşim, demografi, zaman).

---

## 5. Modelleme (Adım 3) – `ml/src/train.py`

### Ne yaptık
1. **Ayrım:** %80 eğitim / %20 test, stratified, seed 42. Test seti kilitli; tüm model seçimi eğitim setindeki **5 katlı stratified çapraz doğrulamayla**. Teste bir kez bakıldı.
2. **Ön işleme:** `ColumnTransformer` → kategoriklere One-Hot (handle_unknown="ignore"), sayısallara LR için StandardScaler. Pandas çıktısı açık, kolon adları modele kadar taşınır.
3. **7 model** (önerideki taahhüt): Logistic Regression, Random Forest, XGBoost, LightGBM, CatBoost, **Soft Voting** (4 ağaç modelinin olasılık ortalaması), **Stacking** (4 ağaç → lojistik regresyon meta-model, iç cv=3).
4. **3 deney × 7 model = 21 koşu**, hepsi **MLflow**'a (SQLite) parametre ve metrikleriyle kaydedildi.
5. **Metrikler:** ROC-AUC, PR-AUC, F1, Recall, Precision, Accuracy (CV ortalama ± std ve test). Ek iş metrikleri: **Precision@top20%** ("en riskli %20'yi ararsak kaçı gerçekten gidiyor?") ve **Recall@top20%**.
6. **Model kaydı (registry):** `champion` = A setinin en iyisi, `behavioral` = C setinin en iyisi; joblib ile sıkıştırılmış (153 MB → 29 MB).
7. **metrics.json:** tüm sonuçlar, ROC eğrisi noktaları, kalibrasyon, karışıklık matrisi, eşik taraması. Frontend performans sayfası doğrudan bunu okur; **uydurma metrik yok**.

### Sonuçlar (CV ROC-AUC)
| Model | A çekirdek | B CLV'li | C monetary'siz |
|---|---|---|---|
| Logistic Regression | 0,9997 | 0,9997 | 0,769 |
| Random Forest | 0,992 | 0,995 | 0,819 |
| XGBoost | 0,999 | 0,999 | 0,821 |
| LightGBM | 0,999 | 0,999 | 0,819 |
| CatBoost | 0,999 | 0,999 | 0,824 |
| Soft Voting | 0,998 | 0,999 | **0,825** |
| Stacking | 0,999 | 0,999 | 0,823 |

### Üç bulgu
1. **A = B.** CLV bloğu hiçbir şey katmıyor çünkü zaten monetary'den türetilmiş. "CLV'yi neden modele koymadın?" sorusunun kanıtlı cevabı.
2. **A'da en basit model kazanıyor.** Etiket doğrusal kural olduğu için lojistik regresyon kusursuz; ağaçlar düz çizgiyi parça parça taklit ediyor. Verinin sentetik olduğunu rapor dilinde söylemenin yolu.
3. **C gerçek öğrenme problemi.** Monetary çıkınca AUC 0,82; modeller farklılaşıyor; ensemble öne geçiyor (önerideki "ensemble daha iyidir" iddiası burada kanıtlanıyor). En riskli %20'de isabet %94.

### Üründe iki model
- **Full Model** (champion): harcamayı kullanır, neredeyse kusursuz.
- **Behavioral Model**: harcamayı dışlar; parası düşmeden önce davranışı bozulan müşteriyi yakalar. Satış hikâyesi olarak daha güçlü. Admin sayfasından seçilir.

---

## 6. Açıklanabilirlik (Adım 4) – `ml/src/explain.py`

### Ne yaptık
- **SHAP:** model-bağımsız `PermutationExplainer`, **olasılık çıktısı** üzerinde. 400 test müşterisi, 100 satırlık arka plan. Böylece LR ile Soft Voting aynı birimde ("churn olasılığına +0,12 kattı") karşılaştırılır.
- **One-hot toplama:** `package_Basic + package_Family + … = package`. İş kullanıcısı dummy sütun görmez (`aggregate_to_features`).
- **Global önem:** ortalama |SHAP| + yön (özellik arttıkça churn artar mı?).
- **Segment bazlı SHAP:** aynı değerler clv_segment / yaş grubu / müşteri tipi kırılımında ortalanır → "her segment neden churn ediyor?" Önerideki "segment-level explainability" taahhüdü.
- **SHAP etkileşim:** `TreeExplainer.shap_interaction_values`; final model tek ağaç değilse aynı veride eğitilen LightGBM vekil kullanılır ve JSON'a not düşülür.
- **LIME:** en yüksek riskli test müşterisi için yerel doğrusal açıklama.
- Çıktılar: `ml/models/explain_{champion,behavioral}.json`, `reports/figures/shap_*.png`.

### Bulgular
- Tam modelde her segmentin tek sürücüsü harcama (ısı haritası tek sıra kırmızı).
- Davranışsal modelde segmentler **farklılaşıyor**: Costly Customer'da veri kullanımı baskın, Gold/Platinum'da recency ve alım hızı, VIP'de hizmet sürtünmesi görünür.
- Canlı tahminde aynı explainer kullanılır (backend `predict_one`), her tahmin ilk 8 sürücüyle gelir.

---

## 7. Backend (Adım 5) – `backend/app/`

### Yapı
| Dosya | Görev |
|---|---|
| `schemas.py` | API sözleşmesi (Pydantic). Müşteri girdisi 30 alan, hepsinin varsayılanı var |
| `services.py` | Tüm iş mantığı: model yükleme, skorlama, SHAP, toplu iş, dashboard, K-Means, retention, eşik optimizasyonu, LLM bağlamı. HTTP bilmez → pytest ile doğrudan test edilir |
| `routers.py` | 15 endpoint, her biri servise delege eder |
| `llm.py` | LLM yorumlama katmanı |
| `main.py` | FastAPI uygulaması, CORS, lifespan'de modeller bir kez yüklenir |
| `data/retention_rules.json` | Segment × risk aksiyon tablosu (varsayım olduğu açıkça yazılı) |

### Endpoint'ler
`/health`, `/models`, `POST /predict`, `POST /whatif`, `POST /predict/batch`, `/jobs/{id}/download`, `/dashboard/summary`, `/explain/global`, `/segments`, `/retention/strategies`, `/metrics`, `GET/PUT /settings`, `POST /optimize/threshold`, `POST /insights`.

### Önemli parçalar
- **Tekil tahmin:** `clean_dataframe` → `build_features` → pipeline → olasılık; SHAP için önbelleklenmiş explainer; CLV segmenti + risk seviyesiyle öneri tablosundan aksiyon.
- **Toplu skorlama:** ham Excel/CSV → aynı temizlik → skor → CSV olarak `data/jobs/` altına, `job_id` ile indirme.
- **K-Means segmentasyon:** 8 davranışsal özellik (monetary, veri kullanımı, frequency, recency, T, friction, add_on, roaming) standardize edilip k=4; kümeler churn oranına göre At-Risk (%93) / Watch (%75) / Stable (%30) / Loyal (%16) adlandırılır.
- **Retention matrisi:** segment × risk hücresi → aksiyon, birim maliyet, beklenen uplift → beklenen kurtarılan müşteri = n × ort. olasılık × uplift; CLV kazancına göre sıralı.
- **Maliyet tabanlı eşik optimizasyonu:** kilitli test setinde 0,05–0,95 taranır; maliyet = FP × kampanya maliyeti + FN × kaybedilen müşteri maliyeti; en düşük maliyetli eşik ve eğri döner. Varsayılan 20/150 $ ile optimum 0,31, test setinde 780 $ tasarruf.
- **Ayarlar** (eşik, aktif model) `settings.json`'da kalıcı.
- **Testler:** `backend/tests/test_api.py`, 14 test (sağlık, tahmin, monetary yönü, what-if, Excel yükle-indir, eşik, analitik uçlar, optimizasyon mantığı, LLM şablon yolu, müşteri kapsamı).

---

## 8. Frontend (Adım 6) – `frontend/src/`

### Yapı
React 18 + Vite + Recharts + lucide-react. Eski 760 satırlık tek dosya, sayfa başına dosyalara bölündü:
- `pages/` 8 sayfa: Dashboard, SinglePrediction, BatchPrediction, Explainability, Segmentation, Retention, ModelPerformance, Admin.
- `components/ui.jsx` ortak bileşenler (KPI kartı, risk rozeti, gauge, SHAP çubukları), `components/InsightCard.jsx` LLM kartı.
- `api.js` tek API istemcisi + `useApi` hook'u. Sayfalar backend ile sadece bunun üzerinden konuşur.
- `ModelContext.jsx` aktif model ve ayarlar tüm sayfalarda ortak.
- `theme.js`, `constants.js` renkler ve form seçenekleri.

### Ne değişti
Hiçbir sayfada sahte veri kalmadı. Form Data_2025 alanlarına çevrildi. Toplu yükleme ve CSV indirme gerçek. Performans sayfası `metrics.json`'dan okur. Admin'de model seçici ve eşik optimizasyonu. Görsel doğrulama headless Chrome (Playwright) ile sekiz sayfada yapıldı, konsol hatası sıfır.

---

## 9. Docker (Paketleme)

- `backend/Dockerfile`: python:3.12-slim + libgomp (LightGBM/CatBoost için), bağımlılıklar, kod, eğitilmiş modeller ve işlenmiş veri imajda; sağlık kontrolü `/api/health`.
- `frontend/Dockerfile`: node:20 ile Vite build → nginx:alpine; `nginx.conf` `/api` isteklerini backend konteynerine yönlendirir, 50 MB yükleme izni, SPA fallback.
- `docker-compose.yml`: backend (8000) + frontend (8080), `.env` ile API anahtarı, `cuvio-jobs` hacmi, isteğe bağlı MLflow (`--profile dev`, 5000).
- `.dockerignore` ve `.gitignore`: `.env`, node_modules, mlruns, raw veri, jobs dışarıda.
- Tek komut: `docker compose up --build`.

---

## 10. LLM yorumlama katmanı (Adım 7) – `backend/app/llm.py`

### Ne yaptık
Önerideki "LLM-assisted interpretation" bileşeni. Teknik çıktıları (olasılık, SHAP, segment profili, retention matrisi) iş diline çevirir; **model çıktısını değiştirmez, sadece anlatır.**

- Model: `claude-opus-5-5`, düşük effort, 2.000 token çıktı sınırı.
- Üç kapsam: **executive** (dashboard için yönetici özeti), **customer** (temsilciye tek müşteri açıklaması + müşteriye söylenecek cümle), **segment** (pazarlama için segment brifingi). İngilizce ve Türkçe.
- **Sistem promptu kuralları:** yalnızca verilen sayılar kullanılır, SHAP "riski X puan yukarı/aşağı iter" diye anlatılır, z-score'lar "ortalamanın altında/üstünde" diye çevrilir, varsayım olan maliyetler belirtilir, dört sabit başlık.
- **Güvenli düşüş:** anahtar yoksa / çağrı hata verirse **şablon özet** döner; arayüzdeki rozet kaynağı (Claude / şablon) dürüstçe gösterir. Uygulama hiçbir koşulda bozulmaz.
- **Önbellek:** aynı bağlam 1 saat tutulur (maliyet + hız).
- **Sunucu tarafı refusal fallback** açık: güvenlik sınıflandırıcısı reddederse otomatik başka modelle denenir.
- Anahtar `.env` dosyasında, git ve imaj dışında.

### Değerlendirme (öneri 7.3)
Netlik, tutarlılık, verilen sayılara sadakat. Örnek: yönetici özeti kendiliğinden "indirim odaklı aksiyonlar harcamayı düşürerek riski artırabilir" uyarısı üretti; bu, modelin yapısının doğru anlaşıldığını gösterir.

---

## 11. Jüri soruları ve cevapları

**"Model %99,97 AUC veriyor, bu gerçekçi mi?"**
Hayır ve bunu ilk gün tespit ettik. Etiket harcama üzerinde eşik kuralıyla üretilmiş (EDA etkileşim haritası). Bu yüzden monetary'siz C deneyini kurduk; gerçek öğrenilebilir sinyal 0,82 AUC. Üründe iki model birlikte sunuluyor.

**"Test setine kaç kez baktınız?"**
Bir kez. Tüm model seçimi 5 katlı çapraz doğrulamayla eğitim setinde yapıldı; test metrikleri `metrics.json`'da, MLflow'da 21 koşu kayıtlı.

**"Neden CLV kolonlarını modele koymadınız?"**
B deneyi A ile aynı sonucu verdi; CLV bloğu monetary'den türetilmiş, yeni bilgi taşımıyor. Segmentasyon ve aksiyon planında kullanıyoruz.

**"Sınıf dengesizliği için SMOTE kullandınız mı?"**
Gerek kalmadı: churn oranı %54, dengeli. Öneride yazdı ama veri gerektirmedi; bunu raporda belirtiyoruz.

**"SHAP'ı ensemble modele nasıl uyguladınız?"**
Model-bağımsız permütasyon SHAP, olasılık çıktısında. Böylece tüm modeller aynı birimde açıklanıyor. Etkileşimler için tek ağaç gerektiğinden LightGBM vekil kullanıldı ve bu JSON'da belirtiliyor.

**"Eğitimle canlı tahmin arasında fark olmadığını nasıl garanti ediyorsunuz?"**
Aynı `clean_dataframe` ve `build_features` fonksiyonları iki tarafta da çalışır; ordinal eşlemesi eğitimden kaydedilip canlıda uygulanır; encoding pipeline'ın içinde. Bu konuda bir hata yakaladık (std = NaN) ve sabitlerle düzelttik.

**"Retention maliyet ve ROI rakamları nereden?"**
Varsayım; `retention_rules.json` dosyasında açıkça yazıyor ve her ekranda "assumption" ibaresi var. Gerçek kampanya verisi gelince iş birimi günceller.

**"LLM yanlış sayı uydurursa?"**
Sistem promptu sadece verilen bağlamdaki sayıları kullanmasını emreder; bağlam zaten hesaplanmış değerlerden kurulur; çıktı kaynak rozetiyle işaretlenir ve çağrı başarısızsa şablon devreye girer. LLM karar vermez, anlatır.

**"Neden React + FastAPI, Streamlit değil?"**
Öneride arayüz kavramsal kapsamda; biz bir adım ileri gidip satılabilir ürün mimarisi kurduk: ayrı API sözleşmesi, nginx, Docker. Streamlit prototip için yeterliydi ama çok kullanıcılı ürün için değil.
