"""
Data_2025'in kolon adları Türkçeleştirilmiş, sırası karıştırılmış kopyasını üretir (NLP katmanının testi).
Değerler de kısmen çevrilir: Yes/No -> Evet/Hayır, hedef 1/0 -> Evet/Hayır.

CLI:  python -m cuvio.synth.turkish_copy
Çıktı: data/test/Data_2025_tr.xlsx ve data/test/Data_2025_tr.mapping.json (yeni ad -> özgün ad)
"""
from __future__ import annotations

import sys

import numpy as np

from ..core.config import Paths
from ..core.helpers import JsonIO, TableIO

# Gerçek hayattaki Excel başlıkları gibi: bir kısmı boşluklu ve Türkçe karakterli, bir kısmı snake_case
TR_NAMES = {
    "customer_id": "Müşteri No", "customer_type": "musteri_tipi", "ind_customer_type": "bireysel_musteri_tipi",
    "province": "İl", "district": "İlçe", "occupation": "Meslek", "age": "Yaş", "package": "Tarife",
    "internet_speed_rate": "internet_hiz_seviyesi", "product_family": "urun_ailesi", "contract_type": "Sözleşme Tipi",
    "commitment_duration": "taahhut_suresi", "last_month_internet_exceeding": "gecen_ay_kota_asimi",
    "last_12_month_total_roaming_usage": "son_12_ay_yurtdisi_kullanim", "add_on": "ek_paket_sayisi",
    "last_month_number_of_calls_to_customer_service": "gecen_ay_musteri_hizmetleri_arama_sayisi",
    "last_month_average_satisfaction_score_for_customer_service_calls": "gecen_ay_ortalama_memnuniyet_puani",
    "call_center_interaction": "Çağrı Merkezi Görüşmesi", "complain_count": "Şikayet Sayısı",
    "customer_device_health": "cihaz_sagligi", "device_type": "cihaz_tipi",
    "average_monthly_data_usage_gb": "aylik_ortalama_veri_kullanimi_gb", "peak_usage_hour": "yogun_kullanim_saati",
    "most_used_service": "en_cok_kullanilan_servis", "next_best_offer": "Önerilen Teklif", "cdate": "Kayıt Tarihi",
    "monetary": "harcama_tutari", "frequency": "alim_sikligi", "recency": "son_alim_gunu", "T": "musteri_yasi_gun",
    "expected_purchases": "beklenen_alim_sayisi", "probability_alive": "aktif_olma_olasiligi",
    "clv_score": "yasam_boyu_deger_skoru", "original_clv_score": "ham_yasam_boyu_deger_skoru",
    "clv_segment": "Değer Segmenti", "clv_emoji": "deger_emoji", "churn": "Ayrıldı",
    "prob_0": "olasilik_0", "prob_1": "olasilik_1",
}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    paths = Paths()
    df = TableIO.read(paths.data_raw / "Data_2025.xlsx")
    missing = [c for c in df.columns if c not in TR_NAMES]
    if missing:
        raise SystemExit(f"çeviri eksik: {missing}")
    df["call_center_interaction"] = df["call_center_interaction"].map({"Yes": "Evet", "No": "Hayır"})
    df["churn"] = df["churn"].map({1: "Evet", 0: "Hayır"})
    rng = np.random.default_rng(7)
    cols = list(df.columns); rng.shuffle(cols)
    out = df[cols].sample(frac=1.0, random_state=7).rename(columns=TR_NAMES)
    dest = paths.root / "data" / "test" / "Data_2025_tr.xlsx"
    TableIO.write(out, dest)
    JsonIO.write({v: k for k, v in TR_NAMES.items()}, dest.with_suffix(".mapping.json"))
    print(f"[out] {dest}  ({out.shape[0]} × {out.shape[1]})  ilk kolonlar: {list(out.columns[:6])}")


if __name__ == "__main__":
    main()
