# Cuvio – Sistem Planı (tartışma taslağı)

## 1. Ürün tanımı
Telekom operatörleri için churn analitik platformu. Müşteri verisini alır, churn olasılığı üretir,
nedenini açıklar, segmentlere ayırır ve her segment için retention aksiyonu önerir.

**Kullanıcı rolleri**
| Rol | Ne yapar | Sayfalar |
|---|---|---|
| Müşteri temsilcisi | Telefondaki müşteriyi sorgular, öneriyi görür | Tekil Tahmin |
| Pazarlama / CRM yöneticisi | Toplu skorlar, kampanya listesi çıkarır | Dashboard, Toplu Tahmin, Segmentasyon, Retention |
| Veri bilimci | Modeli izler, eşiği ayarlar, yeniden eğitir | Model Performansı, Admin |

## 2. Mimari

```
┌──────────────┐   HTTP/JSON    ┌──────────────┐   pickle/joblib   ┌──────────────┐
│  frontend/   │ ─────────────► │  backend/    │ ◄──────────────── │  ml/         │
│  React+Vite  │ ◄───────────── │  FastAPI     │                   │  eğitim      │
└──────────────┘                └──────┬───────┘                   └──────┬───────┘
                                       │ SQLite                           │ MLflow
                                       ▼                                  ▼
                                 toplu iş geçmişi,                 deney kayıtları,
                                 ayarlar (eşik, aktif model)       model registry
```

**Teknoloji**
| Katman | Seçim | Neden |
|---|---|---|
| Frontend | React 18 + Vite + Recharts (mevcut) | Zaten var, görsel dil hazır |
| Backend | FastAPI + Pydantic | Hızlı, otomatik Swagger dokümantasyonu, Python ML ile aynı dil |
| ML | pandas, scikit-learn, LightGBM, SHAP, lifelines (sağkalım) | Endüstri standardı |
| Deney takibi | MLflow | Jüriye "14 deney yaptım" tablosunu kanıtla gösterir |
| Depolama | Parquet (veri), joblib (model), SQLite (uygulama durumu) | Sıfır kurulum, taşınabilir |
| Paketleme | Docker Compose (frontend + backend) | Tek komutla demo |
| Test | pytest (backend + ml), vitest (frontend, isteğe bağlı) | |

## 3. API sözleşmesi (front ile backend arasındaki anlaşma)

| Endpoint | Girdi | Çıktı |
|---|---|---|
| `POST /predict` | Tek müşteri (Data_2025 şemasındaki alanlar) | `churn_prob`, `risk_level`, `shap_top` (feature, value, direction), `recommended_action` |
| `POST /predict/batch` | CSV/XLSX dosyası | Skorlanmış tablo + `job_id`; `GET /jobs/{id}/download` ile CSV indir |
| `GET /dashboard/summary` | – | KPI'lar, risk dağılımı, aylık churn trendi (cdate'e göre), segment kartları |
| `GET /explain/global` | – | Global SHAP önemleri, segment bazlı SHAP |
| `GET /segments` | – | clv_segment ve K-Means segment profilleri, radar verisi |
| `GET /retention/strategies` | – | Segment × aksiyon tablosu |
| `POST /whatif` | Müşteri + değiştirilen alanlar | Yeni olasılık (gerçek modelle) |
| `GET /metrics` | – | Model karşılaştırma, ROC, kalibrasyon, confusion matrix (eğitimden gelen gerçek JSON) |
| `GET/PUT /settings` | – | Eşik, aktif model |

Front, model hazır olana kadar `backend/app/fixtures/*.json` ile aynı şemada sahte cevaplar alır.
Model gelince sadece fixture → gerçek fonksiyon değişir. Front'a dokunulmaz.

## 4. Tekil tahmin formu – yeni alanlar
Temsilcinin dolduracağı alanlar (Data_2025 şeması):
- Müşteri tipi (Bireysel/Kurumsal), yaş, meslek, il
- Paket, kontrat tipi, taahhüt, ek paket sayısı, internet hız kademesi
- Aylık veri kullanımı, geçen ay aşım var mı, roaming seviyesi
- Şikayet sayısı, çağrı merkezi arama sayısı, memnuniyet puanı (1–5)
- Cihaz tipi, cihaz sağlığı
- Harcama (monetary), alışveriş sıklığı, müşteri yaşı (gün)

## 5. İş akışı – fazlar

| Faz | Çıktı | Süre tahmini |
|---|---|---|
| **F1 – Veri & ML çekirdeği** | `ml/src/prep.py`, `features.py`, `train.py`; temiz parquet; baseline + LightGBM; MLflow'da A/B/C deneyleri; `metrics.json`; `model.joblib` | 1–2 hafta |
| **F2 – Backend** | FastAPI, 9 endpoint, SHAP servisi, batch job, SQLite, pytest | 1 hafta |
| **F3 – Frontend yeniden bağlama** | `App.jsx` → sayfa dosyaları; form yeni şema; tüm sayfalar API'den okur; CSV yükle/indir çalışır | 1 hafta |
| **F4 – İleri analitik** | K-Means segmentasyon, Kaplan-Meier sağkalım, NBO entegrasyonu, (karar: NLP) | 1 hafta |
| **F5 – Paketleme & rapor** | Docker Compose, README, bitirme raporu, sunum, demo senaryosu | 1 hafta |

## 6. Jüri demo senaryosu (hedef)
1. Dashboard açılır: 10.000 müşteri, risk dağılımı, aylık trend.
2. Toplu tahmin: yeni bir Excel yüklenir, 10 saniyede skorlanır, yüksek riskliler indirilir.
3. Tekil tahmin: bir kurumsal müşteri girilir, SHAP ile "neden" gösterilir, NBO önerisi çıkar.
4. What-if: memnuniyet puanı artırılınca olasılık nasıl düşüyor.
5. Model performansı: gerçek deney tablosu, "monetary'siz model" bulgusu anlatılır.
6. Admin: eşik değiştirilir, kaç müşteri bayraklanır anlık görünür.

## 7. Karar bekleyen konular
1. İkinci veri seti (IBM Telco) eklenecek mi? → Metodolojinin genelliğini kanıtlar, 2–3 gün ek iş.
2. NLP: yok / paket metni ayrıştırma / sentetik yorum + duygu analizi.
3. Kimlik doğrulama: gerçek login (JWT) mi, rol seçici demo mu?
4. Dil: arayüz İngilizce kalsın mı (satış için), Türkçe mi (jüri için), ikisi de mi?
5. Sağkalım analizi (Kaplan-Meier) projeye girsin mi?
