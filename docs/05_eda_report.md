# EDA Raporu (otomatik üretildi: ml/src/eda.py)

Kaynak: `data/processed/churn_features.parquet` · 10000 satır · 44 özellik test edildi

## 1. Veri sağlığı

- Eksik değer: 0
- Churn oranı: %54.0 (dengeli; SMOTE/class-weight gerekmez)
- Tarih aralığı: 2024-06-01 → 2025-08-30

## 2. Yöntem

Her özellik aynı prosedürden geçer: sayısal → Mann-Whitney U + rank-biserial etki; kategorik/ordinal → ki-kare + Cramér's V; hepsi → mutual information. Çoklu test düzeltmesi Bonferroni (α = 0.05 / 44 = 1.14e-03).

## 3. Özet

- 10 / 44 özellik Bonferroni sonrası anlamlı.
- Etki büyüklüğü ≥ 0.1 olan özellik sayısı: 8 → **monetary, clv_score, original_clv_score, clv_segment, average_monthly_data_usage_gb, data_usage_pos, usage_vs_package, heavy_user**
- Geri kalan özelliklerin istatistiksel olarak anlamlı olsa bile pratik etkisi küçük (etki < 0.1). 10.000 satırda küçük farklar bile anlamlı çıkar; bu yüzden karar ölçütü p-değeri değil etki büyüklüğüdür.

## 4. Özellik tablosu (mutual information'a göre sıralı)

| # | Özellik | Tip | Test | p-değeri | Anlamlı (Bonf.) | Etki | Etki ölçüsü | MI (bit) | Not |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `monetary` | numeric | Mann-Whitney U | 0.00e+00 | ✓ | 0.985 | rank-biserial |r| | 0.5898 | ort. churn -0.79 / kal 0.93 |
| 2 | `clv_score` | numeric | Mann-Whitney U | 1.49e-248 | ✓ | 0.380 | rank-biserial |r| | 0.3020 | ort. churn 12.53 / kal 33.96 |
| 3 | `original_clv_score` | numeric | Mann-Whitney U | 4.12e-248 | ✓ | 0.380 | rank-biserial |r| | 0.3000 | ort. churn 66.98 / kal 101.90 |
| 4 | `clv_segment` | categorical/ordinal | Chi-square | 0.00e+00 | ✓ | 0.638 | Cramér's V | 0.2502 | churn oranı %3–%99 |
| 5 | `average_monthly_data_usage_gb` | numeric | Mann-Whitney U | 0.00e+00 | ✓ | 0.462 | rank-biserial |r| | 0.1350 | ort. churn -0.37 / kal 0.43 |
| 6 | `data_usage_pos` | categorical/ordinal | Chi-square | 0.00e+00 | ✓ | 0.494 | Cramér's V | 0.1276 | churn oranı %29–%79 |
| 7 | `expected_purchases` | numeric | Mann-Whitney U | 1.46e-02 | – | 0.028 | rank-biserial |r| | 0.0984 | ort. churn 48.39 / kal 49.17 |
| 8 | `purchase_rate` | numeric | Mann-Whitney U | 2.29e-01 | – | 0.014 | rank-biserial |r| | 0.0575 | ort. churn 0.00 / kal 0.00 |
| 9 | `usage_vs_package` | numeric | Mann-Whitney U | 1.20e-185 | ✓ | 0.337 | rank-biserial |r| | 0.0400 | ort. churn -0.36 / kal 0.45 |
| 10 | `recency` | numeric | Mann-Whitney U | 2.16e-03 | – | 0.035 | rank-biserial |r| | 0.0341 | ort. churn 116.04 / kal 125.37 |
| 11 | `heavy_user` | categorical/ordinal | Chi-square | 2.72e-103 | ✓ | 0.216 | Cramér's V | 0.0235 | churn oranı %33–%60 |
| 12 | `tenure_months` | numeric | Mann-Whitney U | 7.30e-03 | – | 0.031 | rank-biserial |r| | 0.0199 | ort. churn 9.47 / kal 9.70 |
| 13 | `T` | numeric | Mann-Whitney U | 7.30e-03 | – | 0.031 | rank-biserial |r| | 0.0137 | ort. churn 284.01 / kal 290.98 |
| 14 | `days_since_last` | numeric | Mann-Whitney U | 2.79e-01 | – | 0.013 | rank-biserial |r| | 0.0120 | ort. churn 167.97 / kal 165.61 |
| 15 | `signup_month` | numeric | Mann-Whitney U | 3.61e-01 | – | 0.011 | rank-biserial |r| | 0.0033 | ort. churn 6.60 / kal 6.66 |
| 16 | `age` | numeric | Mann-Whitney U | 5.12e-01 | – | 0.008 | rank-biserial |r| | 0.0026 | ort. churn 39.26 / kal 39.10 |
| 17 | `frequency` | categorical/ordinal | Chi-square | 8.13e-05 | ✓ | 0.055 | Cramér's V | 0.0018 | churn oranı %0–%100 |
| 18 | `occ_x_type` | categorical/ordinal | Chi-square | 5.70e-02 | – | 0.041 | Cramér's V | 0.0008 | churn oranı %51–%57 |
| 19 | `probability_alive` | categorical/ordinal | Chi-square | 6.96e-02 | – | 0.038 | Cramér's V | 0.0008 | churn oranı %45–%100 |
| 20 | `pkg_tier` | categorical/ordinal | Chi-square | 5.78e-02 | – | 0.037 | Cramér's V | 0.0007 | churn oranı %52–%57 |
| 21 | `province` | categorical/ordinal | Chi-square | 5.78e-02 | – | 0.037 | Cramér's V | 0.0007 | churn oranı %52–%57 |
| 22 | `package` | categorical/ordinal | Chi-square | 5.78e-02 | – | 0.037 | Cramér's V | 0.0007 | churn oranı %52–%57 |
| 23 | `customer_device_health` | categorical/ordinal | Chi-square | 3.56e-04 | ✓ | 0.036 | Cramér's V | 0.0006 | churn oranı %52–%56 |
| 24 | `cs_calls_lvl` | categorical/ordinal | Chi-square | 5.13e-02 | – | 0.033 | Cramér's V | 0.0006 | churn oranı %52–%57 |
| 25 | `call_center_interaction` | categorical/ordinal | Chi-square | 1.71e-03 | – | 0.031 | Cramér's V | 0.0005 | churn oranı %52–%56 |
| 26 | `last_month_internet_exceeding` | categorical/ordinal | Chi-square | 1.82e-03 | – | 0.031 | Cramér's V | 0.0005 | churn oranı %52–%55 |
| 27 | `peak_usage_hour` | categorical/ordinal | Chi-square | 2.26e-02 | – | 0.031 | Cramér's V | 0.0005 | churn oranı %53–%57 |
| 28 | `customer_type` | categorical/ordinal | Chi-square | 6.51e-03 | – | 0.027 | Cramér's V | 0.0004 | churn oranı %52–%55 |
| 29 | `product_family` | categorical/ordinal | Chi-square | 6.96e-03 | – | 0.027 | Cramér's V | 0.0004 | churn oranı %53–%56 |
| 30 | `device_type` | categorical/ordinal | Chi-square | 1.37e-01 | – | 0.024 | Cramér's V | 0.0003 | churn oranı %52–%55 |
| 31 | `age_group` | categorical/ordinal | Chi-square | 3.90e-01 | – | 0.020 | Cramér's V | 0.0002 | churn oranı %52–%55 |
| 32 | `occupation` | categorical/ordinal | Chi-square | 4.38e-01 | – | 0.019 | Cramér's V | 0.0002 | churn oranı %53–%56 |
| 33 | `satisfaction_lvl` | categorical/ordinal | Chi-square | 4.89e-01 | – | 0.019 | Cramér's V | 0.0002 | churn oranı %52–%55 |
| 34 | `internet_speed_rate` | categorical/ordinal | Chi-square | 5.44e-01 | – | 0.018 | Cramér's V | 0.0002 | churn oranı %53–%56 |
| 35 | `add_on` | categorical/ordinal | Chi-square | 7.51e-01 | – | 0.016 | Cramér's V | 0.0001 | churn oranı %53–%56 |
| 36 | `low_satisfaction` | categorical/ordinal | Chi-square | 1.19e-01 | – | 0.016 | Cramér's V | 0.0001 | churn oranı %53–%55 |
| 37 | `most_used_service` | categorical/ordinal | Chi-square | 6.95e-01 | – | 0.015 | Cramér's V | 0.0001 | churn oranı %53–%55 |
| 38 | `ind_customer_type` | categorical/ordinal | Chi-square | 1.60e-01 | – | 0.014 | Cramér's V | 0.0001 | churn oranı %53–%55 |
| 39 | `contract_type` | categorical/ordinal | Chi-square | 1.62e-01 | – | 0.014 | Cramér's V | 0.0001 | churn oranı %53–%55 |
| 40 | `is_one_time` | categorical/ordinal | Chi-square | 1.78e-01 | – | 0.013 | Cramér's V | 0.0001 | churn oranı %53–%55 |
| 41 | `commitment_lvl` | categorical/ordinal | Chi-square | 1.94e-01 | – | 0.013 | Cramér's V | 0.0001 | churn oranı %53–%55 |
| 42 | `roaming_lvl` | numeric | Mann-Whitney U | 6.53e-02 | – | 0.021 | rank-biserial |r| | 0.0000 | ort. churn 9.45 / kal 9.66 |
| 43 | `complain_lvl` | numeric | Mann-Whitney U | 8.55e-01 | – | 0.002 | rank-biserial |r| | 0.0000 | ort. churn 5.83 / kal 5.81 |
| 44 | `friction_score` | numeric | Mann-Whitney U | 2.65e-01 | – | 0.013 | rank-biserial |r| | 0.0000 | ort. churn 6.53 / kal 6.43 |

## 5. Grafikler

### Sinyal sıralaması (mutual information)

![eda_signal_ranking.png](../reports/figures/eda_signal_ranking.png)

### En güçlü sayısal özelliklerin churn'e göre dağılımı

![eda_numeric_distributions.png](../reports/figures/eda_numeric_distributions.png)

### Kategorik özelliklerde churn oranı

![eda_categorical_rates.png](../reports/figures/eda_categorical_rates.png)

### Korelasyon matrisi (çoklu bağlantı kontrolü)

![eda_correlation_heatmap.png](../reports/figures/eda_correlation_heatmap.png)

### monetary × data usage karar yüzeyi

![eda_decision_surface.png](../reports/figures/eda_decision_surface.png)

### monetary × data usage etkileşim ısı haritası

![eda_interaction_monetary_usage.png](../reports/figures/eda_interaction_monetary_usage.png)

### Demografik kırılımlar

![eda_demographics.png](../reports/figures/eda_demographics.png)

### Zaman: kayıt ayına göre churn

![eda_time.png](../reports/figures/eda_time.png)

## 6. Çoklu bağlantı (|r| > 0.8 çiftler)

- `T` ~ `tenure_months`: 1.00
- `expected_purchases` ~ `probability_alive`: 0.94
- `clv_score` ~ `original_clv_score`: 0.93
- `original_clv_score` ~ `is_one_time`: 0.92
- `satisfaction_lvl` ~ `low_satisfaction`: 0.88
- `average_monthly_data_usage_gb` ~ `data_usage_pos`: 0.87
- `complain_lvl` ~ `friction_score`: 0.82