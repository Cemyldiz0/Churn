# Customer Churn – Detaylı Proje Planı

## 0. Netleştirilen anlamlar ve veriyle kontrolü

| Kolon | Anlam (senden) | Veride ne görüyoruz |
|---|---|---|
| `customer_type` | 0 = Bireysel, 1 = Kurumsal | Kurumsal churn %52.5, bireysel %55.2. Küçük ama tutarlı fark. Paket dağılımı iki tipte de aynı (Business 100GB paketi bireysellere de eşit dağılmış) → veri sentetik. |
| `clv_emoji` | 😄 memnun, 😢 memnun değil, 🤩 çok memnun | Emoji **birebir `clv_segment`'ten geliyor**: Basic+Costly = 😢, Silver+Gold+Platinum = 😄, VIP = 🤩. Memnuniyet puanı ve şikayet sayısıyla **hiç** ilişkisi yok; sadece `monetary`/`clv_score` ile ilişkili. |

**Sonuç:** Emoji "memnuniyet" diye isimlendirilmiş ama aslında "kârlılık/değer durumu" etiketi. Projede bunu şöyle kullanacağız: emojiyi **"CLV tabanlı memnuniyet segmenti"** olarak raporlayacağız, gerçek memnuniyet ölçüsü olarak ise `satisfaction_score + complain_count + calls_to_cs` üçlüsünü kullanacağız. İkisi arasındaki uyumsuzluk kendi başına bir bulgu (rapor maddesi).

---

## 1. Yaş / meslek / müşteri tipi kırılımları – ne bulduk

Churn oranı tüm kırılımlarda %50–60 bandında, yani demografi tek başına churn'ü açıklamıyor:

| Kırılım | En düşük | En yüksek |
|---|---|---|
| Yaş grubu | 18-25: %51.8 | 26-35: %55.0 |
| Meslek × Bireysel | Teacher %52.9 | Technician %56.6 |
| Meslek × Kurumsal | Doctor %51.0 | Engineer %55.0 |
| Yaş × Meslek | 18-25 Salesperson %45.5 | 26-35 Engineer %59.5 |

Buradan çıkan yaklaşım: demografi **modelin ana sinyali değil, raporlama ve hedefleme ekseni**. Yani "kim churn eder?" sorusunun cevabı monetary/data usage'da; "hangi grupta müdahale edelim?" sorusunun cevabı demografide.

---

## 2. Proje mimarisi – 5 modül

```
D:\Customer_Churn\
├── data/
│   ├── raw/Data_2025.xlsx
│   └── processed/churn_clean.parquet
├── notebooks/
│   ├── 01_eda.ipynb
│   ├── 02_feature_engineering.ipynb
│   ├── 03_modeling.ipynb
│   ├── 04_segmentation.ipynb
│   └── 05_nlp.ipynb              (karar bekliyor, bkz. bölüm 5)
├── src/
│   ├── prep.py        # temizlik + encoding
│   ├── features.py    # türev özellikler
│   ├── train.py       # model eğitimi + CV
│   └── explain.py     # SHAP
├── reports/
│   └── figures/
└── 01_veri_inceleme_raporu.md, 02_proje_plani.md
```

### Modül 1 – Veri hazırlama
- Sızıntı kolonlarını at: `prob_0`, `prob_1`.
- `customer_id` at (tekil değil).
- Standardize 7 kolonu ordinal seviyeye geri çevir (`rank` ile 0..k). Yorumlanabilirlik için.
- `customer_type` → `Personal/Business` etiketi.
- `clv_emoji` → `clv_mood` (Sad/Happy/VeryHappy) olarak yeniden adlandır; `clv_segment` ile aynı bilgi olduğundan **modelde sadece biri** kalır.
- `cdate` → datetime; `district` at (`province` yeter).
- Stratified train/test split (%80/%20, `churn` üzerinden), seed sabit.

### Modül 2 – Özellik mühendisliği
**Demografi**
- `age_group`: 18-25 / 26-35 / 36-45 / 46-55 / 56-60
- `occupation × customer_type` birleşik kategori (ör. `Engineer_Business`)
- `age_group × occupation` (sadece raporlama için)

**Paket (hafif NLP / metin ayrıştırma)**
- `package` metninden regex ile: `pkg_gb` (5/8/10/15/20/50/100/∞), `pkg_sms_unlimited`, `pkg_voice_min`, `pkg_tier` (0–7 sıra)
- `next_best_offer` için aynısı → `nbo_tier`, `nbo_is_upgrade = nbo_tier > pkg_tier`, `nbo_gb_delta`

**RFM / zaman**
- `is_one_time = frequency == 0`
- `days_since_last = T − recency`
- `purchase_rate = frequency / (T+1)`
- `tenure_months = T / 30`

**Hizmet sürtünmesi**
- `complain_lvl`, `calls_lvl`, `satisfaction_lvl` (ordinal)
- `friction_score = complain_lvl + calls_lvl − satisfaction_lvl`
- `low_satisfaction = satisfaction_lvl ≤ 1`

**Kullanım**
- `data_usage_pos = data_usage > 0` (veride net eşik var: altı %80 churn, üstü %27)
- `heavy_user = data_usage > 1`
- `usage_vs_package = data_usage_lvl − pkg_gb_rank` (paketine göre az/çok kullanıyor mu)

### Modül 3 – Makine öğrenmesi (evet, projenin kalbi)
**Problem tipi:** İkili sınıflandırma (`churn` 0/1). Veri dengeli (%54), SMOTE vb. gerekmez.

**Modeller (sırayla, karşılaştırmalı):**
1. Lojistik Regresyon – baseline, katsayılar yorumlanabilir
2. Random Forest
3. LightGBM veya XGBoost – ana model
4. (İsteğe bağlı) CatBoost – kategorikleri doğal işler

**Değerlendirme:** 5-fold stratified CV. Metrikler: ROC-AUC, PR-AUC, F1, Recall, Precision@top-20% (en riskli %20'yi yakalama oranı – iş için en anlamlısı).

**Açıklanabilirlik:** SHAP summary + dependence plot'lar; yaş grubu ve mesleğe göre SHAP ortalaması (hangi grupta hangi faktör churn'ü sürüklüyor).

**Üç deney (projenin analitik derinliği buradan gelir):**

| Deney | Özellik seti | Beklenti | Neden yapıyoruz |
|---|---|---|---|
| A | Tüm özellikler (CLV hariç) | AUC ~0.98 | Ana model |
| B | A + CLV bloğu | AUC ~0.99 | CLV katkısını ölç |
| C | A − `monetary` − `clv_*` | AUC ~0.70? | "Para dışında ne açıklıyor?" → iş içgörüsü asıl burada |

Deney C kritik: monetary'yi çıkarınca kalan sinyal (data usage, frequency, friction, demografi) iş birimine "önlem alınabilir" faktörleri gösterir.

**Ek analiz – Sağkalım (survival):** `T` (müşteri yaşı) + `churn` ile Kaplan-Meier eğrileri: yaş grubu, meslek, müşteri tipi, paket bazında "kaçıncı ayda kopuyorlar?" Bu, klasik sınıflandırmanın veremediği zaman boyutunu ekler.

### Modül 4 – Segmentasyon ve aksiyon
- **Denetimsiz:** RFM + usage + friction üzerinde K-Means (k=4–6), segment profilleri.
- **CLV × Churn riski matrisi:**

| | Düşük risk | Yüksek risk |
|---|---|---|
| **Yüksek CLV** (Gold/Platinum/VIP) | Koru, ödüllendir | **Öncelik 1** – NBO ile hemen müdahale |
| **Düşük CLV** (Basic/Costly) | İzle | Maliyet-etkin kampanya veya bırak |

- Her hücre için: müşteri sayısı, ortalama `monetary`, baskın yaş/meslek, önerilen `next_best_offer` dağılımı.

### Modül 5 – NLP (karar gerekiyor)
**Gerçek:** Veride serbest metin kolonu **yok**. Dolayısıyla klasik NLP (duygu analizi, konu modelleme) için ham malzeme yok.

Üç seçenek, dürüstçe:

| Seçenek | Ne yapılır | Artı | Eksi |
|---|---|---|---|
| **N1 – Metin ayrıştırma (minimum NLP)** | `package`, `next_best_offer`, `clv_segment` metinlerini regex/tokenizasyon ile yapısal özelliğe çevir | Veriye sadık, hemen yapılır | "NLP" adını zor hak eder |
| **N2 – Sentetik geri bildirim metni** | Her müşteri için `satisfaction`, `complain_count`, `emoji`, `package` bilgisinden LLM ile kısa müşteri yorumu üret → TF-IDF / transformer ile duygu skoru → modele özellik olarak ekle | Tam NLP pipeline gösterilir | Metin sentetik; raporda açıkça belirtilmeli, gerçek içgörü değil demo |
| **N3 – Dış metin veri seti** | Kamuya açık telekom şikayet/yorum veri setinde duygu modeli eğit, metodolojiyi göster | Gerçek metin | Bizim müşterilerle birleştirilemez, ayrı bir yan çalışma olur |

**Önerim:** Proje gereksinimi NLP'yi şart koşmuyorsa **N1** ile yetin. Şart koşuyorsa **N2**'yi "sentetik veri ile NLP entegrasyonu demo'su" olarak yap ve sınırlarını yaz. N3 gereksiz.

---

## 3. Çıktılar
1. Temiz veri seti (`parquet`) + özellik sözlüğü
2. EDA raporu (figürler: churn × segment, churn × yaş/meslek ısı haritası, monetary dağılımı, KM eğrileri)
3. Model karşılaştırma tablosu (A/B/C deneyleri) + SHAP görselleri
4. Segment × risk aksiyon matrisi
5. Sonuç raporu (Markdown veya dashboard) – "ne bulduk, kime ne öneriyoruz, verinin sınırları"

## 4. Sıra
1. Modül 1 + 2 → `prep.py`, `features.py` (ilk kod adımı)
2. EDA notebook
3. Modelleme + deneyler
4. Segmentasyon + sağkalım
5. NLP (karar sonrası)
6. Rapor
