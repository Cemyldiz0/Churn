"""
DatasetSchema – bir veri setinin "anlam haritası".

Sistemi jenerik yapan parça budur. Pipeline hiçbir kolonu adıyla bilmez;
"monetary rolündeki kolon", "hedef kolon", "tarih kolonları" diye sorar.
Şema üç yoldan gelir:
  1. JSON dosyasından (schemas/<ad>.json) – tam kontrol
  2. Otomatik çıkarım (DatasetSchema.infer) – kolon adı ve tiplerinden tahmin
  3. İkisinin karışımı: infer + JSON'daki alanlar üzerine yazar
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

import pandas as pd


class Roles:
    """Özellik gruplarının tanıdığı anlamsal roller. Değerler şemadaki anahtarlardır."""
    MONETARY = "monetary"
    FREQUENCY = "frequency"
    RECENCY = "recency"
    TENURE = "tenure"
    SIGNUP_DATE = "signup_date"
    DATA_USAGE = "data_usage"
    SATISFACTION = "satisfaction"
    COMPLAINTS = "complaints"
    CS_CALLS = "cs_calls"
    CALL_CENTER = "call_center_interaction"
    PACKAGE = "package"
    NEXT_BEST_OFFER = "next_best_offer"
    AGE = "age"
    OCCUPATION = "occupation"
    REGION = "region"
    CUSTOMER_TYPE = "customer_type"
    SEGMENT = "segment"
    CLV_SCORE = "clv_score"
    CONTRACT = "contract"
    ADD_ON = "add_on"
    ROAMING = "roaming"
    QUOTA_EXCEEDED = "quota_exceeded"
    DEVICE_HEALTH = "device_health"
    TOTAL_SPEND = "total_spend"

    ALL = [MONETARY, FREQUENCY, RECENCY, TENURE, SIGNUP_DATE, DATA_USAGE, SATISFACTION, COMPLAINTS,
           CS_CALLS, CALL_CENTER, PACKAGE, NEXT_BEST_OFFER, AGE, OCCUPATION, REGION, CUSTOMER_TYPE,
           SEGMENT, CLV_SCORE, CONTRACT, ADD_ON, ROAMING, QUOTA_EXCEEDED, DEVICE_HEALTH, TOTAL_SPEND]


# Kolon adından rol tahmini için anahtar kelimeler (küçük harf, alt çizgi normalize edilmiş)
_ROLE_KEYWORDS: dict[str, list[str]] = {
    Roles.MONETARY: ["monetary", "monthly_charge", "monthlycharges", "revenue", "spend", "arpu", "total_charge"],
    Roles.FREQUENCY: ["frequency", "purchase_count", "n_orders"],
    Roles.RECENCY: ["recency"],
    Roles.TENURE: ["tenure", "customer_age_days"],
    Roles.SIGNUP_DATE: ["cdate", "signup", "join_date", "start_date", "created"],
    Roles.DATA_USAGE: ["data_usage", "usage_gb", "gb_download", "avg_monthly_gb"],
    Roles.SATISFACTION: ["satisfaction", "nps", "csat"],
    Roles.COMPLAINTS: ["complain", "complaint"],
    Roles.CS_CALLS: ["calls_to_customer_service", "cs_calls", "support_calls", "customer_service_calls"],
    Roles.CALL_CENTER: ["call_center_interaction", "contacted_support"],
    Roles.PACKAGE: ["package", "plan_name", "tariff"],
    Roles.NEXT_BEST_OFFER: ["next_best_offer", "nbo", "recommended_offer"],
    Roles.AGE: ["age"],
    Roles.OCCUPATION: ["occupation", "job"],
    Roles.REGION: ["province", "state", "region", "city"],
    Roles.CUSTOMER_TYPE: ["customer_type"],
    Roles.SEGMENT: ["clv_segment", "segment"],
    Roles.CLV_SCORE: ["clv_score", "ltv"],
    Roles.CONTRACT: ["contract"],
    Roles.ADD_ON: ["add_on", "addon"],
    Roles.ROAMING: ["roaming"],
    Roles.QUOTA_EXCEEDED: ["exceeding", "quota_exceed", "overage"],
    Roles.DEVICE_HEALTH: ["device_health"],
}

_DATE_KEYWORDS = ["date", "cdate", "_at", "timestamp", "signup", "join"]


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


@dataclass
class DatasetSchema:
    name: str
    target: str
    positive_label: Any = 1
    id_column: Optional[str] = None
    date_columns: list[str] = field(default_factory=list)
    drop_columns: list[str] = field(default_factory=list)        # kullanıcı kararıyla atılacaklar
    leakage_columns: list[str] = field(default_factory=list)     # bilinen sızıntı kolonları (otomatik tespit eklenir)
    ordinal_recode: list[str] = field(default_factory=list)      # elle belirtilen; otomatik tespit eklenir
    categorical: list[str] = field(default_factory=list)         # elle belirtilen kategorikler
    binary_text: dict[str, str] = field(default_factory=dict)    # kolon -> pozitif değer ("Yes")
    text_shorten: dict[str, str] = field(default_factory=dict)   # kolon -> ayırıcı; ilk parça tutulur
    ordered_values: dict[str, list[str]] = field(default_factory=dict)  # kolon -> sıralı kategori listesi (ör. paket tier)
    roles: dict[str, str] = field(default_factory=dict)          # rol -> kolon
    derived_columns: list[str] = field(default_factory=list)     # başka kolonlardan türetilmiş (ör. CLV skoru); "core" setine girmez
    label_maps: dict[str, dict[str, str]] = field(default_factory=dict)  # kolon -> {değer: etiket} (raporlama)
    numeric_text: list[str] = field(default_factory=list)        # metin olarak saklanmış sayılar ("29.85", " ") -> sayı
    suspect_columns: list[str] = field(default_factory=list)     # hedefi tek başına neredeyse veren kolonlar; "behavioral" setine girmez
    labels: dict[str, str] = field(default_factory=dict)         # kolon -> arayüz etiketi (manifest'ten)
    auto_detect: bool = True
    notes: dict[str, str] = field(default_factory=dict)

    # ── Rol erişimi ────────────────────────────────────────────────────────
    def col(self, role: str) -> Optional[str]:
        return self.roles.get(role)

    def has(self, *roles: str) -> bool:
        return all(self.roles.get(r) for r in roles)

    def role_of(self, column: str) -> Optional[str]:
        for r, c in self.roles.items():
            if c == column:
                return r
        return None

    # ── Kalıcılık ──────────────────────────────────────────────────────────
    def to_json(self, path: Path | str) -> None:
        Path(path).write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def from_json(cls, path: Path | str) -> "DatasetSchema":
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))

    # ── Otomatik çıkarım ───────────────────────────────────────────────────
    @classmethod
    def infer(cls, df: pd.DataFrame, target: str, name: str = "inferred",
              categorical_max_unique: int = 60, overrides: Optional["DatasetSchema"] = None) -> "DatasetSchema":
        """
        Kolon adlarından ve tiplerinden şema tahmini. overrides verilirse,
        oradaki dolu alanlar tahminin üzerine yazılır (JSON + otomatik karışımı).
        """
        if target not in df.columns:
            raise ValueError(f"hedef kolon yok: {target}")
        cols = [c for c in df.columns if c != target]
        norm = {c: _norm(c) for c in cols}
        positive_label = cls._infer_positive_label(df[target])

        # tarih kolonları: datetime dtype veya ada göre ve parse edilebilen metin
        dates = []
        for c in cols:
            if pd.api.types.is_datetime64_any_dtype(df[c]):
                dates.append(c)
            elif df[c].dtype == object and any(k in norm[c] for k in _DATE_KEYWORDS):
                try:
                    pd.to_datetime(df[c].dropna().head(50)); dates.append(c)
                except Exception:
                    pass

        # ikili metin (Yes/No gibi)
        binary_text = {}
        for c in cols:
            if df[c].dtype == object and df[c].nunique() == 2:
                vals = sorted(df[c].dropna().unique().tolist(), key=str)
                pos = next((v for v in vals if str(v).lower() in ("yes", "true", "y", "1", "evet")), vals[-1])
                binary_text[c] = str(pos)

        # kategorik: metin ve makul benzersiz sayı
        categorical = [c for c in cols if df[c].dtype == object and c not in dates and c not in binary_text
                       and df[c].nunique() <= categorical_max_unique]

        # id adayı: adında id geçen ve çoğunlukla benzersiz
        id_col = next((c for c in cols if norm[c].endswith("_id") or norm[c] == "id" or norm[c] == "customer_id"), None)

        # roller: anahtar kelime eşleşmesi; en uzun/en özel eşleşme kazanır
        roles: dict[str, str] = {}
        for role, keys in _ROLE_KEYWORDS.items():
            best = None
            for c in cols:
                n = norm[c]
                if n == "t" and role == Roles.TENURE:          # BG/NBD gösterimi: T = müşteri yaşı
                    best = c; break
                for k in keys:
                    if k in n and (best is None or len(norm[best]) > len(n)):
                        best = c
            if best and best not in roles.values():
                roles[role] = best

        schema = cls(name=name, target=target, positive_label=positive_label, id_column=id_col,
                     date_columns=dates, categorical=categorical, binary_text=binary_text, roles=roles)
        if overrides:
            schema = schema.merged(overrides)
        return schema

    @staticmethod
    def _infer_positive_label(y: pd.Series) -> Any:
        """Hedef 0/1 ise 1; metin ise 'yes/true/churn/1' benzeri değer; ikisi de değilse azınlık sınıfı."""
        vals = y.dropna().unique().tolist()
        if len(vals) != 2:
            raise ValueError(f"hedef ikili değil ({len(vals)} farklı değer)")
        if set(vals) <= {0, 1, True, False}:
            return 1
        for v in vals:
            if str(v).strip().lower() in ("yes", "true", "y", "1", "churn", "churned", "evet", "positive"):
                return v
        return y.value_counts().idxmin()      # azınlık sınıfı pozitif kabul edilir

    def merged(self, other: "DatasetSchema") -> "DatasetSchema":
        """other'daki dolu alanlar bu şemanın üzerine yazılır; listeler birleştirilir."""
        out = DatasetSchema(**asdict(self))
        for k, v in asdict(other).items():
            if k in ("name", "target", "auto_detect"):
                setattr(out, k, v)
            elif k == "positive_label" and other.target == out.target:
                setattr(out, k, v)           # JSON hedefi aynıysa oradaki pozitif etiket geçerli
            elif isinstance(v, list) and v:
                setattr(out, k, sorted(set(getattr(out, k)) | set(v)))
            elif isinstance(v, dict) and v:
                getattr(out, k).update(v)
            elif v not in (None, [], {}, "") and not isinstance(v, (list, dict)):
                setattr(out, k, v)
        return out

    def summary(self) -> str:
        lines = [f"Schema '{self.name}': target={self.target}, id={self.id_column}",
                 f"  dates={self.date_columns}", f"  categorical={len(self.categorical)} cols",
                 f"  binary_text={list(self.binary_text)}", f"  leakage={self.leakage_columns}",
                 f"  roles: " + ", ".join(f"{r}→{c}" for r, c in self.roles.items())]
        return "\n".join(lines)
