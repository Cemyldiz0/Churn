# EDA Raporu – data_2025

- Satır: 10000 · Kolon: 34 · Eksik hücre: 0
- Pozitif oran (churn): 54.0% · Dengeli: True

- cdate_range: 2024-06-01 → 2025-08-30

## Etki ≥ 0.1 olan özellikler (5)

`monetary`, `original_clv_score`, `clv_score`, `clv_segment`, `average_monthly_data_usage_gb`

## Özellik testleri (mutual information'a göre)

| # | Özellik | Rol | Tip | Test | p | Bonf. | Etki | MI |
|---|---|---|---|---|---|---|---|---|
| 1 | `monetary` | monetary | numeric | Mann-Whitney U | 0.0e+00 | ✓ | 0.985 | 0.5899 |
| 2 | `original_clv_score` |  | numeric | Mann-Whitney U | 4.1e-248 | ✓ | 0.380 | 0.2992 |
| 3 | `clv_score` | clv_score | numeric | Mann-Whitney U | 1.5e-248 | ✓ | 0.380 | 0.2930 |
| 4 | `clv_segment` | segment | categorical | Chi-square | 0.0e+00 | ✓ | 0.638 | 0.2502 |
| 5 | `average_monthly_data_usage_gb` | data_usage | numeric | Mann-Whitney U | 0.0e+00 | ✓ | 0.462 | 0.1338 |
| 6 | `expected_purchases` |  | numeric | Mann-Whitney U | 1.5e-02 | – | 0.028 | 0.0950 |
| 7 | `recency` | recency | numeric | Mann-Whitney U | 2.2e-03 | – | 0.035 | 0.0283 |
| 8 | `T` | tenure | numeric | Mann-Whitney U | 7.3e-03 | – | 0.031 | 0.0171 |
| 9 | `age` | age | numeric | Mann-Whitney U | 5.1e-01 | – | 0.008 | 0.0070 |
| 10 | `last_12_month_total_roaming_usage` | roaming | numeric | Mann-Whitney U | 6.5e-02 | – | 0.021 | 0.0034 |
| 11 | `complain_count` | complaints | numeric | Mann-Whitney U | 8.5e-01 | – | 0.002 | 0.0031 |
| 12 | `frequency` | frequency | categorical | Chi-square | 8.1e-05 | ✓ | 0.055 | 0.0018 |
| 13 | `probability_alive` |  | categorical | Chi-square | 7.0e-02 | – | 0.038 | 0.0008 |
| 14 | `package` | package | categorical | Chi-square | 5.8e-02 | – | 0.037 | 0.0007 |
| 15 | `province` | region | categorical | Chi-square | 5.8e-02 | – | 0.037 | 0.0007 |
| 16 | `customer_device_health` | device_health | categorical | Chi-square | 3.6e-04 | ✓ | 0.036 | 0.0006 |
| 17 | `last_month_number_of_calls_to_customer_service` | cs_calls | categorical | Chi-square | 5.1e-02 | – | 0.033 | 0.0006 |
| 18 | `call_center_interaction` | call_center_interaction | categorical | Chi-square | 1.7e-03 | – | 0.031 | 0.0005 |
| 19 | `last_month_internet_exceeding` | quota_exceeded | categorical | Chi-square | 1.8e-03 | – | 0.031 | 0.0005 |
| 20 | `peak_usage_hour` |  | categorical | Chi-square | 2.3e-02 | – | 0.031 | 0.0005 |
| 21 | `customer_type` | customer_type | categorical | Chi-square | 6.5e-03 | – | 0.027 | 0.0004 |
| 22 | `product_family` |  | categorical | Chi-square | 7.0e-03 | – | 0.027 | 0.0004 |
| 23 | `next_best_offer` | next_best_offer | categorical | Chi-square | 3.4e-01 | – | 0.026 | 0.0003 |
| 24 | `device_type` |  | categorical | Chi-square | 1.4e-01 | – | 0.024 | 0.0003 |
| 25 | `occupation` | occupation | categorical | Chi-square | 4.4e-01 | – | 0.019 | 0.0002 |
| 26 | `last_month_average_satisfaction_score_for_customer_service_calls` | satisfaction | categorical | Chi-square | 4.9e-01 | – | 0.019 | 0.0002 |
| 27 | `internet_speed_rate` |  | categorical | Chi-square | 5.4e-01 | – | 0.018 | 0.0002 |
| 28 | `add_on` | add_on | categorical | Chi-square | 7.5e-01 | – | 0.016 | 0.0001 |
| 29 | `most_used_service` |  | categorical | Chi-square | 7.0e-01 | – | 0.015 | 0.0001 |
| 30 | `ind_customer_type` |  | categorical | Chi-square | 1.6e-01 | – | 0.014 | 0.0001 |
| 31 | `contract_type` | contract | categorical | Chi-square | 1.6e-01 | – | 0.014 | 0.0001 |
| 32 | `commitment_duration` |  | categorical | Chi-square | 1.9e-01 | – | 0.013 | 0.0001 |

## Çoklu bağlantı (|r| > 0.8)

- `expected_purchases` ~ `probability_alive`: 0.94
- `clv_score` ~ `original_clv_score`: 0.93