# Customer Churn – Veri İnceleme Raporu

Kaynak: `Data_2025.xlsx.xlsx` (Sheet1) · 10.000 satır · 39 kolon · Eksik değer yok
Tarih aralığı (`cdate`): 2024-06-01 → 2025-08-30 · Churn oranı: %54 (dengeli)

---

## 1. Kritik Bulgular (projeyi şekillendiren noktalar)

| # | Bulgu | Etkisi |
|---|-------|--------|
| 1 | `prob_0` / `prob_1` veri dosyasında hazır gelen tahmin olasılığı kolonları (veri setini üreten kaynak tarafından hesaplanmış; bizim projemizle ilgisi yok). `churn = 1` olan her satırda `prob_1 > 0.5`. | **Sızıntı (leakage).** Modelden kesinlikle çıkarılacak. |
| 2 | `churn`, `monetary` ile neredeyse deterministik (korelasyon −0.86). Sadece `monetary + data_usage` ile lojistik regresyon %97 doğruluk veriyor. | Etiket büyük ihtimalle sentetik üretilmiş. Diğer özelliklerin sinyali çok zayıf; bunu raporda açıkça söylemek gerekir. |
| 3 | `customer_id` tekil değil: 10.000 satırda 6.338 benzersiz ID. Aynı ID'ye sahip satırların yaş, il, paket gibi sabit alanları bile farklı. | ID anlamlı bir müşteri anahtarı değil. Her satır ayrı bir kayıt kabul edilecek, `customer_id` atılacak. |
| 4 | CLV bloğu (`expected_purchases`, `probability_alive`, `clv_score`, `original_clv_score`, `clv_segment`, `clv_emoji`) RFM kolonlarından (`monetary`, `frequency`, `recency`, `T`) türetilmiş. `clv_segment` = `clv_score` aralık binleri, `clv_emoji` = `clv_segment`'in özeti. | Modelde ya ham RFM ya da CLV kullanılmalı, ikisi birden değil. CLV bloğu segmentasyon/raporlama için ideal. |
| 5 | 7 kolon zaten z-score standardize edilmiş (`commitment_duration`, `roaming`, `calls_to_cs`, `satisfaction`, `complain_count`, `data_usage`, `monetary`). Değerler eşit aralıklı → aslında ordinal sayımlar. | Yorumlanabilirlik için sıralı seviyelere (0,1,2…) geri çevrilebilir. Ağaç modelleri için fark etmez. |
| 6 | Telco davranış kolonlarının (şikayet, memnuniyet, çağrı merkezi, kontrat, cihaz vb.) churn ile ilişkisi yok denecek kadar az (kategoriler arası churn %52–%57, korelasyon < 0.04). | Bu kolonlar modele katkı vermez ama iş hikâyesi ve segment analizi için tutulur. |
| 7 | `next_best_offer` hiçbir satırda mevcut paketle aynı değil → başka bir öneri modelinin çıktısı. | Churn modeline girdi değil; **aksiyon/retention** aşamasında kullanılır. |
| 8 | `district` → `province` tam iç içe (her ilde 4 ilçe). | İkisinden biri yeter. |
| 9 | `recency = 0` ⇔ `frequency = 0` (satırların %37'si). | "Tek seferlik müşteri" bayrağı olarak güçlü bir türev özellik. |

---

## 2. Kolon Kolon Değerlendirme

### 2.1 Hedef ve sızıntı — MODELDEN ÇIKAR
| Kolon | Karar | Neden |
|-------|-------|-------|
| `churn` | Hedef (y) | |
| `prob_0`, `prob_1` | Çıkar | Veri dosyasında hazır gelen tahmin olasılıkları, doğrudan sızıntı |
| `clv_emoji` | Çıkar | `clv_segment`'in birebir kopyası |
| `customer_id` | Çıkar | Anahtar değil, rastgele |

### 2.2 Güçlü sinyal — MODELİN ÇEKİRDEĞİ
| Kolon | Tip | Not |
|-------|-----|-----|
| `monetary` | Standardize sürekli | Churn'ü tek başına %95 açıklıyor. Düşük harcama → churn. |
| `average_monthly_data_usage_gb` | Standardize sürekli | Eşik etkisi var: 0'ın altı churn ~%80, üstü ~%27. |

### 2.3 RFM bloğu — HAM ÖZELLİK OLARAK KULLAN
| Kolon | Not | Türev fikirleri |
|-------|-----|-----------------|
| `frequency` | 0–7 tekrar alım | `is_one_time = (frequency==0)` |
| `recency` | Son alımdaki müşteri yaşı (gün) | `days_since_last = T − recency` |
| `T` | Müşteri yaşı (gün) | `purchase_rate = frequency / T` |
| `cdate` | Müşteri kayıt tarihi | Ay/mevsim (zayıf), `tenure_months` |

### 2.4 CLV bloğu — SEGMENTASYON İÇİN KULLAN, MODELDE DENEYSEL
| Kolon | Not |
|-------|-----|
| `expected_purchases`, `probability_alive` | BG/NBD benzeri model çıktısı |
| `clv_score` (0–100), `original_clv_score` (0–233) | Birbirinin ölçeklenmişi (korelasyon 0.93) |
| `clv_segment` | Basic %99 churn, Gold/Platinum ~%7, VIP %3 → segment bazlı aksiyon planı için çok iyi |

> Öneri: İki ayrı deney yap. (A) Ham RFM ile, CLV bloğu yok. (B) CLV bloğu ile. Farkı raporla.

### 2.5 Telco davranış — ZAYIF AMA İŞ DEĞERİ VAR
| Kolon | Tip | Türev fikri |
|-------|-----|-------------|
| `complain_count` | 12 seviye (standardize) | Ordinal seviyeye çevir |
| `last_month_number_of_calls_to_customer_service` | 6 seviye | Ordinal seviyeye çevir |
| `last_month_average_satisfaction_score_...` | 5 seviye (1–5 puan) | `low_satisfaction = seviye ≤ 2` |
| `call_center_interaction` | Yes/No | Binary |
| `last_month_internet_exceeding` | 0/1 | |
| `last_12_month_total_roaming_usage` | 21 seviye | Ordinal |
| `add_on` | 0–5 adet | |
| `customer_device_health` | 0/1 | |
| `device_type` | 4 kategori | One-hot |
| `peak_usage_hour` | 4 kategori | One-hot |
| `most_used_service` | 5 kategori | One-hot |
| `internet_speed_rate` | 0–4 | Ordinal |
| `contract_type` | 0/1 | |
| `commitment_duration` | 2 seviye | Binary'ye çevir |
| `product_family` | 0/1 | |

Birleşik türev: `service_friction = complain_lvl + calls_lvl + (1 − satisfaction_lvl)` gibi bir "sürtünme skoru".

### 2.6 Demografi / Ürün — ZAYIF, TUTULABİLİR
| Kolon | Karar |
|-------|-------|
| `age` | Tut; 18–60, bin'le (genç/orta/olgun) |
| `occupation` | Tut (5 kategori) |
| `province` | Tut; `district` ile ikisinden birini seç |
| `district` | İsteğe bağlı (32 kategori, il ile iç içe) |
| `package` | Tut; paket tier sırası çıkar (Basic < Social < Standard < Youth < Family < Premium < Unlimited < Business) |
| `customer_type`, `ind_customer_type` | Anlamı belirsiz, birbirinden bağımsız. Tut ama açıklaması sorulmalı. |

### 2.7 Aksiyon aşaması — MODELE GİRMEZ
| Kolon | Kullanım |
|-------|----------|
| `next_best_offer` | Churn riski yüksek müşteriye sunulacak teklif. Türev: `nbo_is_upgrade` (NBO tier > mevcut paket tier). |

---

## 3. Önerilen Proje Akışı

1. **Veri hazırlama** – sızıntı kolonlarını at, standardize kolonları ordinal'e çevir, tarih türevleri üret, encoding.
2. **EDA** – churn × segment, churn × monetary/data usage dağılımları, RFM dağılımları, telco kolonlarının zayıflığını görselleştir.
3. **Özellik mühendisliği** – bölüm 2'deki türevler.
4. **Modelleme** – Baseline lojistik regresyon → LightGBM/XGBoost → 5-fold CV, SHAP ile açıklama.
   - Deney A: Ham RFM + telco + demografi (CLV yok)
   - Deney B: + CLV bloğu
   - Deney C: `monetary` olmadan → "para dışında ne churn'ü açıklıyor?" (iş değeri için)
5. **Segment bazlı churn analizi** – `clv_segment` × churn riski → aksiyon matrisi (hangi segmente hangi NBO).
6. **Çıktı** – Notebook + sonuç raporu + (isteğe bağlı) dashboard.

---

## 4. Sana Sorular
- `customer_type` ve `ind_customer_type` ne anlama geliyor (bireysel/kurumsal? aktif/pasif?)
- Standardize kolonların orijinal (ham) hali var mı? Varsa yorumlanabilirlik için onları kullanmak daha iyi.
- `churn` etiketi gerçek gözlem mi, yoksa `prob_1`'den mi üretildi? (Veri bunun ikincisi olduğunu gösteriyor.)
- Mükerrer `customer_id`'ler bilerek mi? Yoksa veri üretiminde bir hata mı?
