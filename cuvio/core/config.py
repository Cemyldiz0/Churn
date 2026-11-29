"""
Proje genelinde geçerli yollar ve AYARLAR.

  Paths     : standart klasör düzeni
  Settings  : değiştirilebilir bütün sayısal eşikler tek yerde (rastgelelik, sızıntı, NLP kabul eşikleri, risk bantları ...)

Veri setine özgü HİÇBİR kolon kararı burada yok; onlar manifest / DatasetSchema'da.
Ayarlar üç katmanda ezilebilir (sonraki öncekini ezer):
  1. buradaki varsayılanlar
  2. CUVIO_SETTINGS ortam değişkeninin gösterdiği JSON dosyası          (tüm kurulum için)
  3. data/datasets/<id>/settings.json                                   (yalnızca o veri seti için)
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, fields, replace
from pathlib import Path

from .constants import Env, Files


@dataclass(frozen=True)
class Paths:
    """Standart klasör düzeni. root verilmezse paket konumundan türetilir."""
    root: Path = field(default_factory=lambda: Path(__file__).resolve().parents[2])

    @property
    def data_raw(self) -> Path: return self.root / "data" / "raw"
    @property
    def data_processed(self) -> Path: return self.root / "data" / "processed"
    @property
    def artifacts(self) -> Path: return self.root / "artifacts"
    @property
    def models(self) -> Path: return self.artifacts / "models"
    @property
    def figures(self) -> Path: return self.artifacts / "reports" / "figures"
    @property
    def mlflow_db(self) -> Path: return self.artifacts / "mlflow.db"
    @property
    def schemas(self) -> Path: return self.root / "schemas"
    @property
    def ontology(self) -> Path: return self.schemas / Files.ONTOLOGY
    @property
    def retention_rules(self) -> Path: return self.schemas / Files.RETENTION_RULES

    def ensure(self) -> "Paths":
        for p in (self.data_processed, self.models, self.figures):
            p.mkdir(parents=True, exist_ok=True)
        return self


@dataclass(frozen=True)
class Settings:
    """Veri setinden bağımsız varsayılanlar; Settings.load() ile dosyadan ezilebilir."""
    # ── genel ──────────────────────────────────────────────────────────────
    random_state: int = 42
    test_size: float = 0.20
    cv_folds: int = 5

    # ── temizlik (DataCleaner) ─────────────────────────────────────────────
    leakage_agreement_threshold: float = 0.95     # hedefle bu kadar örtüşen kolon sızıntı sayılır (şemasız / auto_detect yolunda)
    id_key_unique_ratio: float = 0.999            # ID kolonu bu orandan az benzersizse anahtar olarak kullanılmaz
    ordinal_min_levels: int = 2                   # eşit aralıklı z-score seviyeleri -> ordinal
    ordinal_max_levels: int = 30
    ordinal_spacing_tolerance: float = 0.05
    categorical_max_unique: int = 60              # metin kolon en çok bu kadar değerliyse kategorik sayılır

    # ── kolon profili (ColumnProfiler) ─────────────────────────────────────
    parse_ratio: float = 0.95                     # değerlerin bu oranı sayıya/tarihe çevrilebiliyorsa kolon o tipte sayılır
    id_unique_ratio: float = 0.95                 # bu orandan fazla benzersiz + id_min_unique üstü -> kimlik adayı
    id_min_unique: int = 50
    zscore_tolerance: float = 0.15                # |ortalama| ve |std-1| bu kadar küçükse z-score'lanmış görünür
    small_int_min: int = 3                        # az değerli tamsayı (sayım / seviye / kod belirsizliği) aralığı
    small_int_max: int = 12
    long_text_min_chars: int = 40
    label_shorten_share: float = 0.8              # etiketlerin bu oranı ayırıcı içeriyorsa kısaltılabilir

    # ── kavram eşleştirme (NLP) ────────────────────────────────────────────
    lexical_score: float = 0.97                   # sözlükte birebir eşleşmenin güveni
    embedding_accept: float = 0.62                # embedding benzerliği en az bu kadarsa ...
    embedding_margin: float = 0.04                # ... ve ikinci adaydan en az bu kadar öndeyse kabul edilir
    embedding_gray: float = 0.48                  # bu skorun üstü "belirsiz": LLM'e / kullanıcıya sorulur
    embedding_context_penalty: float = 0.08       # açıklama (örnek değer) eşleşmesi ad eşleşmesinden zayıf kanıt
    low_confidence: float = 0.7                   # bunun altındaki kararlar "düşük güven" olarak işaretlenir
    one_hot_budget: int = 20                      # kaba kopya yerine tutulacak ayrıntılı kolonun en çok kategori sayısı
    llm_max_columns: int = 60                     # tek çağrıda LLM'e sorulan en çok kolon
    llm_min_concept_confidence: float = 0.6       # LLM kavramı bu güvenin altında kabul edilmez

    # ── sızıntı (tek kolonun hedefi ayırt etme gücü, AUC) ──────────────────
    leak_auc: float = 0.98                        # üstü: şüpheli (uyarı; hazır skor görünümündeyse sızıntı)
    leak_auc_hard: float = 0.999                  # üstü: kesin sızıntı

    # ── türev özellikler ───────────────────────────────────────────────────
    age_bins: tuple[int, ...] = (0, 25, 35, 45, 55, 200)

    # ── risk bantları ──────────────────────────────────────────────────────
    risk_high: float = 0.60
    risk_medium: float = 0.30

    # ── API sınırları ──────────────────────────────────────────────────────
    max_upload_mb: int = 50                       # yüklenen dosya (veri seti / toplu skorlama) boyut sınırı

    # ── yükleme / ezme ─────────────────────────────────────────────────────
    def with_overrides(self, overrides: dict) -> "Settings":
        known = {f.name: f for f in fields(self)}
        unknown = sorted(set(overrides) - set(known))
        if unknown:
            raise ValueError(f"bilinmeyen ayar: {', '.join(unknown)}")
        return replace(self, **{k: tuple(v) if isinstance(v, list) else v for k, v in overrides.items()})

    def with_file(self, path: Path | str | None) -> "Settings":
        """Dosya varsa içindeki alanlarla ezer; yoksa aynen döner."""
        if not path or not Path(path).is_file():
            return self
        return self.with_overrides(json.loads(Path(path).read_text(encoding="utf-8")))

    @classmethod
    def load(cls, dataset_dir: Path | str | None = None) -> "Settings":
        s = cls().with_file(os.getenv(Env.SETTINGS))
        return s.with_file(Path(dataset_dir) / Files.DATASET_SETTINGS) if dataset_dir else s
