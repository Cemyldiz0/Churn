"""
Proje genelindeki SABİTLER – kimlikler, adlar, etiketler. Kodun başka hiçbir yerinde bu değerler elle yazılmaz.

Burada sayısal eşik YOKTUR: değiştirilebilir her eşik core/config.py içindeki Settings'te durur
(veri setine göre ezilebilir). Burası yalnızca "bu şeyin adı nedir" sorusunu yanıtlar.
"""
from __future__ import annotations


class Roles:
    """Pipeline'ın tanıdığı iş kavramları. Her biri ontolojideki (schemas/ontology.json) bir kavram kimliğidir."""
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

    ALL = (MONETARY, FREQUENCY, RECENCY, TENURE, SIGNUP_DATE, DATA_USAGE, SATISFACTION, COMPLAINTS,
           CS_CALLS, CALL_CENTER, PACKAGE, NEXT_BEST_OFFER, AGE, OCCUPATION, REGION, CUSTOMER_TYPE,
           SEGMENT, CLV_SCORE, CONTRACT, ADD_ON, ROAMING, QUOTA_EXCEEDED, DEVICE_HEALTH, TOTAL_SPEND)


class Concepts:
    """Pipeline rolü olmayan ama analizde özel davranılan ontoloji kavramları."""
    CHURN_LABEL = "churn_label"
    CHURN_PROBABILITY = "churn_probability"
    CUSTOMER_ID = "customer_id"
    RESERVED = (CHURN_LABEL, CHURN_PROBABILITY, CUSTOMER_ID)      # LLM bu kavramları atayamaz


class ConceptKinds:
    """Ontolojide bir kavramın doğal tipi (az değerli tamsayı kolonun rolünü bu belirler)."""
    DATE = "date"
    NOMINAL = "nominal"
    ORDINAL = "ordinal"
    COUNT = "count"
    NUMERIC = "numeric"


class ColumnRoles:
    """Manifest'te bir kolonun TEKNİK rolü."""
    TARGET = "target"
    ID = "id"
    LEAKAGE = "leakage"
    DATE = "date"
    BINARY = "binary"
    CATEGORICAL = "categorical"
    ORDINAL = "ordinal"
    NUMERIC = "numeric"
    TEXT = "text"
    IGNORE = "ignore"

    ALL = (TARGET, ID, LEAKAGE, DATE, BINARY, CATEGORICAL, ORDINAL, NUMERIC, TEXT, IGNORE)
    MODEL = (BINARY, CATEGORICAL, ORDINAL, NUMERIC, DATE)         # modele (doğrudan ya da türevle) girebilenler
    DISCRETE = (BINARY, CATEGORICAL, ORDINAL)
    TABULAR = (BINARY, CATEGORICAL, ORDINAL, NUMERIC)
    NO_CONCEPT_OWNER = (IGNORE, LEAKAGE, ID, TARGET)             # bu roldeki kolon bir kavramın "sahibi" olamaz


class Sources:
    """Bir kolon kararını veren katman."""
    RULE = "rule"
    EMBEDDING = "embedding"
    LEXICAL = "lexical"
    LLM = "llm"
    STATS = "stats"
    USER = "user"
    ALL = (RULE, EMBEDDING, LEXICAL, LLM, STATS, USER)


class ColumnWarnings:
    SUSPECTED_LEAKAGE = "suspected_leakage"
    HIGH_CARDINALITY = "high_cardinality"
    REDUNDANT = "redundant"
    ONE_TO_ONE = "one_to_one"


class ManifestStatus:
    DRAFT = "draft"
    APPROVED = "approved"
    VERSION = 1


class DatasetStatus:
    """Yüklenen bir veri setinin yaşam döngüsü."""
    UPLOADED = "uploaded"
    ANALYZED = "analyzed"
    APPROVED = "approved"
    TRAINING = "training"
    TRAINED = "trained"
    FAILED = "failed"


class FeatureKinds:
    NUMERIC = "numeric"
    CATEGORICAL = "categorical"
    BINARY = "binary"
    ACTION = "action"          # modele girmez; raporlama / aksiyon ekranları kullanır


class Derived:
    """Özellik gruplarının ürettiği kolon adları."""
    AGE_GROUP = "age_group"
    CUSTOMER_TYPE_LABEL = "customer_type_label"
    OCC_X_TYPE = "occ_x_type"
    PKG_TIER = "pkg_tier"
    NBO_TIER = "nbo_tier"
    NBO_TIER_DELTA = "nbo_tier_delta"
    NBO_IS_UPGRADE = "nbo_is_upgrade"
    IS_ONE_TIME = "is_one_time"
    DAYS_SINCE_LAST = "days_since_last"
    PURCHASE_RATE = "purchase_rate"
    SIGNUP_MONTH = "signup_month"
    TENURE_DAYS = "tenure_days"
    DATA_USAGE_POS = "data_usage_pos"
    HEAVY_USER = "heavy_user"
    USAGE_VS_PACKAGE = "usage_vs_package"
    FRICTION_SCORE = "friction_score"
    LOW_SATISFACTION = "low_satisfaction"
    SPEND_PER_TENURE = "spend_per_tenure"
    SPEND_TREND = "spend_trend"
    EST_VALUE = "est_value"                  # veri setinde CLV yoksa harcamadan tahmin edilen müşteri değeri
    EST_VALUE_TIER = "est_value_tier"


class Experiments:
    """Özellik setleri (bkz. FeatureBuilder.feature_columns)."""
    CORE = "core"
    WITH_DERIVED = "with_derived"
    BEHAVIORAL = "behavioral"
    ALL = (CORE, WITH_DERIVED, BEHAVIORAL)


class ModelKeys:
    PRODUCTION = "production"
    BEHAVIORAL = "behavioral"


class RiskLevels:
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    ALL = (HIGH, MEDIUM, LOW)


class ValueTiers:
    """Retention kurallarının dili: segment ADI değil, değer KADEMESİ. Veri setindeki segmentler bu kademelere eşlenir."""
    UNPROFITABLE = "unprofitable"
    LOW = "low"
    LOWER_MID = "lower_mid"
    UPPER_MID = "upper_mid"
    HIGH = "high"
    TOP = "top"
    ANY = "*"                                                    # segment bilgisi yok / eşlenemedi
    RANKED = (LOW, LOWER_MID, UPPER_MID, HIGH, TOP)              # sıralı segmentler bu kademelere yayılır
    EST_LABELS = ("Low value", "Mid value", "High value", "Top value")   # tahmini değer kademeleri (küçükten büyüğe)
    ALL_CUSTOMERS = "All customers"                              # segment kolonu olmayan veri setinde matris satırının adı


class InputGroups:
    """Tekil tahmin formundaki alan grupları."""
    PROFILE = "Profile"
    PACKAGE = "Package & contract"
    USAGE = "Usage"
    SERVICE = "Service experience"
    VALUE = "Value (RFM)"
    OTHER = "Other"
    BY_ROLE = {
        PROFILE: (Roles.AGE, Roles.OCCUPATION, Roles.REGION, Roles.CUSTOMER_TYPE),
        PACKAGE: (Roles.PACKAGE, Roles.NEXT_BEST_OFFER, Roles.CONTRACT, Roles.ADD_ON),
        USAGE: (Roles.DATA_USAGE, Roles.ROAMING, Roles.QUOTA_EXCEEDED, Roles.DEVICE_HEALTH),
        SERVICE: (Roles.SATISFACTION, Roles.COMPLAINTS, Roles.CS_CALLS, Roles.CALL_CENTER),
        VALUE: (Roles.MONETARY, Roles.FREQUENCY, Roles.RECENCY, Roles.TENURE, Roles.SEGMENT, Roles.CLV_SCORE),
    }
    YES_NO_ROLES = (Roles.QUOTA_EXCEEDED, Roles.DEVICE_HEALTH, Roles.CALL_CENTER)


class Labels:
    """Arayüzde görünen adlar (manifest'te etiket yoksa)."""
    ROLE = {
        Roles.MONETARY: "Spending", Roles.FREQUENCY: "Purchase frequency", Roles.RECENCY: "Recency (days)",
        Roles.TENURE: "Customer age (days)", Roles.DATA_USAGE: "Monthly data usage", Roles.SATISFACTION: "Satisfaction score",
        Roles.COMPLAINTS: "Complaint level", Roles.CS_CALLS: "Call-center calls", Roles.CALL_CENTER: "Call-center interaction",
        Roles.PACKAGE: "Package", Roles.AGE: "Age", Roles.OCCUPATION: "Occupation", Roles.REGION: "Region",
        Roles.CUSTOMER_TYPE: "Customer type", Roles.SEGMENT: "Value segment", Roles.CLV_SCORE: "CLV score",
        Roles.CONTRACT: "Contract type", Roles.ADD_ON: "Add-on count", Roles.ROAMING: "Roaming usage",
        Roles.QUOTA_EXCEEDED: "Quota exceeded", Roles.DEVICE_HEALTH: "Device health",
    }
    DERIVED = {
        Derived.AGE_GROUP: "Age group", Derived.OCC_X_TYPE: "Occupation × type", Derived.PKG_TIER: "Package tier",
        Derived.IS_ONE_TIME: "One-time customer", Derived.DAYS_SINCE_LAST: "Days since last purchase",
        Derived.PURCHASE_RATE: "Purchase rate", Derived.SIGNUP_MONTH: "Signup month",
        Derived.DATA_USAGE_POS: "Above-average data usage", Derived.HEAVY_USER: "Heavy data user",
        Derived.USAGE_VS_PACKAGE: "Usage vs package size", Derived.TENURE_DAYS: "Customer age (days)",
        Derived.SPEND_PER_TENURE: "Average spend per period", Derived.SPEND_TREND: "Spending trend (current vs average)",
        Derived.FRICTION_SCORE: "Service friction score", Derived.LOW_SATISFACTION: "Low satisfaction",
        Derived.EST_VALUE: "Estimated value (from spend)", Derived.EST_VALUE_TIER: "Value tier (estimated)",
    }
    AGE_GROUPS = ("<=25", "26-35", "36-45", "46-55", "56+")
    YES_NO = ("No", "Yes")


class Words:
    """Dil sabitleri: metinden anlam çıkarırken bakılan kelimeler ve kalıplar."""
    POSITIVE = frozenset({"yes", "true", "y", "1", "evet", "e", "var", "churn", "churned", "positive", "exited", "left", "ayrildi", "iptal"})
    LABEL_SEPARATORS = (" – ", " - ", " (", " | ", ": ")        # 'Youth 15GB – 15GB – 1000 SMS' -> 'Youth 15GB'
    SCORE_NAME = r"^(prob|proba|probability|pred|prediction|predicted|score|olasilik|tahmin)\d*$"
    ID_NAME = r"(id|no|numarasi|number|key|uuid|kodu)$"
    DATE_VALUE = r"^\s*\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}"
    EMAIL = r"[\w.+-]+@[\w-]+\.[\w.-]+"
    TURKISH_FOLD = ("ığüşöçİĞÜŞÖÇ", "igusocIGUSOC")


class Files:
    """Pipeline'ın yazdığı / okuduğu dosya adları."""
    CLEAN = "clean.parquet"
    CLEANER_STATE = "cleaner_state.json"
    SCHEMA = "schema_resolved.json"
    PROFILE = "profile.json"
    EDA_REPORT = "eda_report.md"
    FEATURES = "features.parquet"
    BUILDER_STATE = "feature_builder_state.json"
    FEATURE_SUMMARY = "feature_summary.json"
    FEATURE_DICTIONARY = "feature_dictionary.md"
    METRICS = "metrics.json"
    CLUSTERER = "segments.joblib"
    SEGMENTS = "segments.json"
    EXPLAIN = "explain_{key}.json"
    ONTOLOGY = "ontology.json"
    RETENTION_RULES = "retention_rules.json"
    DATASET_SETTINGS = "settings.json"                           # data/datasets/<id>/ altında: o veri setine özel ayarlar
    MANIFEST = "manifest.json"                                   # data/datasets/<id>/ altındaki dosyalar
    ANALYSIS = "analysis.json"
    CHARTS = "charts.json"
    TRAINING = "training.json"
    TRAINING_ERROR = "training_error.json"


class Env:
    """Ortam değişkenleri (ad, varsayılan)."""
    EMBEDDING_MODEL = ("CUVIO_EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    LLM_MODEL = ("CUVIO_LLM_MODEL", "claude-opus-5-5")
    DISABLE_LLM = "CUVIO_DISABLE_LLM"
    API_KEY = "ANTHROPIC_API_KEY"
    SETTINGS = "CUVIO_SETTINGS"                                  # Settings'i ezen JSON dosyasının yolu
    RULES = "CUVIO_RULES"                                        # schemas/retention_rules.json yerine kullanılacak kural dosyası
    DATASET = ("CUVIO_DATASET", "data_2025")                     # gömülü veri setinin adı
    PROCESSED = ("CUVIO_PROCESSED", "data/processed/v2")
    RUNTIME = ("CUVIO_RUNTIME", "artifacts/runtime")
    DATASETS = ("CUVIO_DATASETS", "data/datasets")
    DATASETS_SEED = "CUVIO_DATASETS_SEED"                        # hazır veri setleri klasörü: depo boşsa ilk açılışta buradan doldurulur
    AUTH_USER = ("CUVIO_AUTH_USER", "admin")                     # giriş kullanıcı adı
    AUTH_PASSWORD = "CUVIO_AUTH_PASSWORD"                        # giriş parolası; boşsa oturum kapalı, API herkese açık
    CORS = ("CUVIO_CORS", "http://localhost:5173,http://127.0.0.1:5173")
