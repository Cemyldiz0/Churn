"""Ön işleme: kategorikler one-hot, sayısallar (isteğe bağlı) ölçekli; kolon adları korunur."""
from __future__ import annotations

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


class PreprocessorFactory:
    @staticmethod
    def make(cat_cols: list[str], num_cols: list[str], scale_numeric: bool = False) -> ColumnTransformer:
        ct = ColumnTransformer([
            # en sık 40 kategori ayrı sütun olur, kalanı tek "nadir" sütununda toplanır (çok kategorili kolonlar patlamasın)
            ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", max_categories=40, sparse_output=False), cat_cols),
            ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()) if scale_numeric
                    else SimpleImputer(strategy="median"), num_cols),
        ], verbose_feature_names_out=False)
        ct.set_output(transform="pandas")     # SHAP/LIME'da isimler görünsün, LightGBM uyarısı olmasın
        return ct
