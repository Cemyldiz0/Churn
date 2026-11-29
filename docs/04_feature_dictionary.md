# Özellik Sözlüğü – data_2025

Otomatik üretildi: `python -m cuvio.features`. Kaynak: `cuvio/features/groups/` içindeki FeatureSpec tanımları.

## Türev özellikler

| Grup | Özellik | Tür | Gereken kavramlar | Açıklama | Bu veri setinde |
|---|---|---|---|---|---|
| demographic | `age_group` | categorical | age | Yaş aralığı | üretildi |
| demographic | `customer_type_label` | action | customer_type | Müşteri tipi etiketi (raporlama) | üretildi |
| demographic | `occ_x_type` | categorical | occupation, customer_type | Meslek × müşteri tipi | üretildi |
| package | `pkg_tier` | numeric | package | Paket büyüklük sırası | üretildi |
| package | `nbo_tier` | action | next_best_offer | Önerilen paketin sırası | üretildi |
| package | `nbo_tier_delta` | action | next_best_offer, package | Öneri − mevcut | üretildi |
| package | `nbo_is_upgrade` | action | next_best_offer, package | Öneri yükseltme mi | üretildi |
| rfm | `is_one_time` | binary | frequency | Tekrar alım yok | üretildi |
| rfm | `days_since_last` | numeric | tenure, recency | T − recency | üretildi |
| rfm | `purchase_rate` | numeric | frequency, tenure | Birim zamanda alım | üretildi |
| rfm | `signup_month` | numeric | signup_date | Kayıt ayı | üretildi |
| usage | `data_usage_pos` | binary | data_usage | Kullanım ortalamanın üstünde | üretildi |
| usage | `heavy_user` | binary | data_usage | Kullanım > ortalama + 1 std | üretildi |
| usage | `usage_vs_package` | numeric | data_usage, package | Kullanım z − paket tier z | üretildi |
| friction | `friction_score` | numeric | – | z(şikayet) + z(çağrı) − z(memnuniyet) | üretildi |
| friction | `low_satisfaction` | binary | satisfaction | Memnuniyet alt %25'te | üretildi |
| ratios | `spend_per_tenure` | numeric | total_spend, tenure | Toplam harcama / kıdem | atlandı (kavram yok) |
| ratios | `spend_trend` | numeric | monetary, total_spend, tenure | Güncel harcama − geçmiş ortalama | atlandı (kavram yok) |

## Deney setleri (özellik sayısı)

- `core`: 38
- `with_derived`: 43
- `behavioral`: 37

## Modele girmeyen aksiyon / raporlama kolonları

`customer_type_label`, `nbo_tier`, `nbo_tier_delta`, `nbo_is_upgrade`, `next_best_offer`

## Türetilmiş sayılan ham kolonlar (yalnızca `with_derived` setinde)

`expected_purchases`, `probability_alive`, `clv_score`, `original_clv_score`, `clv_segment`
