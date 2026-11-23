# Özellik Sözlüğü (otomatik üretildi: ml/src/prep.py)

Satır: 10000 · Kolon: 34 · Kaynak: data/raw/Data_2025.xlsx

| Kolon | Tip | Benzersiz | Açıklama |
|---|---|---|---|
| `customer_type` | int64 | 2 | 0 = Bireysel, 1 = Kurumsal |
| `ind_customer_type` | int64 | 2 | İkincil müşteri tipi bayrağı (0/1) |
| `province` | object | 8 | Eyalet (8 kategori) |
| `occupation` | object | 5 | Meslek (5 kategori) |
| `age` | int64 | 43 | Yaş (18-60) |
| `package` | object | 8 | Mevcut paket (kısa ad, 8 kategori) |
| `internet_speed_rate` | int64 | 5 | İnternet hız kademesi (0-4) |
| `product_family` | int64 | 2 | Ürün ailesi (0/1) |
| `contract_type` | int64 | 2 | Kontrat tipi (0/1) |
| `last_month_internet_exceeding` | int64 | 2 | Geçen ay kota aşımı (0/1) |
| `add_on` | int64 | 6 | Ek paket sayısı (0-5) |
| `call_center_interaction` | int64 | 2 | Çağrı merkeziyle etkileşim oldu mu (0/1) |
| `customer_device_health` | int64 | 2 | Cihaz sağlığı (0/1) |
| `device_type` | int64 | 4 | Cihaz tipi (4 kategori) |
| `average_monthly_data_usage_gb` | float64 | 6175 | Aylık ortalama veri kullanımı (z-score, sürekli) |
| `peak_usage_hour` | int64 | 4 | Yoğun kullanım saati dilimi (4 kategori) |
| `most_used_service` | int64 | 5 | En çok kullanılan servis (5 kategori) |
| `next_best_offer` | object | 7 | Öneri motorunun önerdiği paket (modele girmez, aksiyon için) |
| `cdate` | datetime64[ns] | 456 | Müşteri kayıt tarihi |
| `monetary` | float64 | 9099 | Harcama (z-score, sürekli) - en güçlü sinyal |
| `frequency` | int64 | 8 | Tekrar alım sayısı (0-7) |
| `recency` | int64 | 434 | Son alımdaki müşteri yaşı (gün) |
| `T` | int64 | 456 | Müşteri yaşı (gün) |
| `expected_purchases` | float64 | 2231 | BG/NBD beklenen alım (CLV bloğu) |
| `probability_alive` | float64 | 9 | BG/NBD hayatta olma olasılığı (CLV bloğu) |
| `clv_score` | int64 | 90 | CLV skoru 0-100 (CLV bloğu) |
| `original_clv_score` | int64 | 141 | Ölçeklenmemiş CLV skoru (CLV bloğu) |
| `clv_segment` | object | 6 | CLV segmenti: Costly Customer/Basic/Silver/Gold/Platinum/VIP |
| `churn` | int64 | 2 | HEDEF: 1 = churn |
| `commitment_lvl` | int64 | 2 | Taahhüt süresi seviyesi (0 kısa, 1 uzun) |
| `roaming_lvl` | int64 | 21 | Son 12 ay roaming kullanım seviyesi (0-20) |
| `cs_calls_lvl` | int64 | 6 | Geçen ay çağrı merkezi arama seviyesi (0-5) |
| `satisfaction_lvl` | int64 | 5 | Çağrı merkezi memnuniyet puanı seviyesi (0-4 ≈ 1-5 puan) |
| `complain_lvl` | int64 | 12 | Şikayet sayısı seviyesi (0-11) |

## Atılan kolonlar

| Kolon | Neden |
|---|---|
| `prob_0`, `prob_1` | Veri dosyasında hazır gelen tahmin olasılıkları, hedefi sızdırıyor |
| `customer_id` | Tekil değil; mükerrer ID'ler farklı müşteriler |
| `clv_emoji` | `clv_segment` ile birebir aynı bilgi |
| `district` | `province` ile iç içe (her ilde 4 ilçe) |

## Ordinal dönüşüm eşlemeleri

**`commitment_duration` → `commitment_lvl`**: -0.9073→0, 1.1022→1

**`last_12_month_total_roaming_usage` → `roaming_lvl`**: -1.6345→0, -1.4615→1, -1.2884→2, -1.1154→3, -0.9424→4, -0.7694→5, -0.5963→6, -0.4233→7, -0.2503→8, -0.0772→9, 0.0958→10, 0.2688→11, 0.4418→12, 0.6149→13, 0.7879→14, 0.9609→15, 1.134→16, 1.307→17, 1.48→18, 1.653→19, 1.8261→20

**`last_month_number_of_calls_to_customer_service` → `cs_calls_lvl`**: -1.1077→0, -0.6681→1, -0.2285→2, 0.211→3, 0.6506→4, 1.0902→5

**`last_month_average_satisfaction_score_for_customer_service_calls` → `satisfaction_lvl`**: -1.0007→0, -0.5002→1, 0.0003→2, 0.5007→3, 1.0012→4

**`complain_count` → `complain_lvl`**: -2.676→0, -2.5276→1, -2.3792→2, -2.2308→3, -2.0823→4, -1.9339→5, -1.7855→6, -1.6371→7, -1.4887→8, -1.3403→9, -1.1919→10, -1.0435→11
