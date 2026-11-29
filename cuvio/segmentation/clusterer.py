"""
Clusterer – davranışsal kümeleme. K-Means üretim yöntemi; DBSCAN ve GMM karşılaştırma için.
Kümeleme kolonları rollerden seçilir (mevcut olanlar): monetary, data_usage, frequency,
recency, tenure, friction_score, add_on, roaming. Kalite: silhouette, Davies-Bouldin.
Kümeler hedef oranına göre okunur adlar alır (At-Risk → Loyal).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN, KMeans
from sklearn.metrics import davies_bouldin_score, silhouette_score
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler

from ..core.constants import Derived, Roles
from ..schemas import DatasetSchema

CLUSTER_NAMES = ["At-Risk", "Watch", "Stable", "Loyal", "Core", "Niche"]


@dataclass
class ClusterResult:
    method: str
    labels: np.ndarray
    names: dict[int, str]
    n_clusters: int
    silhouette: float | None
    davies_bouldin: float | None
    noise_share: float = 0.0
    params: dict = field(default_factory=dict)


class Clusterer:
    ROLE_ORDER = [Roles.MONETARY, Roles.DATA_USAGE, Roles.FREQUENCY, Roles.RECENCY, Roles.TENURE, Roles.ADD_ON, Roles.ROAMING]
    DERIVED = [Derived.FRICTION_SCORE]

    def __init__(self, schema: DatasetSchema, random_state: int = 42) -> None:
        self.schema, self.rs = schema, random_state
        self.columns: list[str] = []
        self.scaler = StandardScaler()
        self.model = None
        self.names: dict[int, str] = {}

    # ── kolon seçimi ───────────────────────────────────────────────────────
    def select_columns(self, df: pd.DataFrame) -> list[str]:
        cols = [self.schema.col(r) for r in self.ROLE_ORDER if self.schema.col(r) in df]
        cols += [c for c in self.DERIVED if c in df]
        self.columns = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
        if len(self.columns) < 2:
            raise ValueError("kümeleme için en az 2 sayısal rol kolonu gerekli")
        return self.columns

    def _matrix(self, df: pd.DataFrame, fit: bool) -> np.ndarray:
        X = df[self.columns].astype(float).fillna(df[self.columns].median())
        return self.scaler.fit_transform(X) if fit else self.scaler.transform(X)

    # ── yöntemler ──────────────────────────────────────────────────────────
    def fit_kmeans(self, df: pd.DataFrame, k: int = 4) -> ClusterResult:
        X = self._matrix(df, fit=True)
        self.model = KMeans(n_clusters=k, n_init=10, random_state=self.rs).fit(X)
        return self._result("kmeans", self.model.labels_, df, X, {"k": k})

    def compare(self, df: pd.DataFrame, k: int = 4) -> list[ClusterResult]:
        """Önerideki karşılaştırma: K-Means, GMM, DBSCAN aynı veride."""
        X = self._matrix(df, fit=True)
        out = [self._result("kmeans", KMeans(n_clusters=k, n_init=10, random_state=self.rs).fit_predict(X), df, X, {"k": k}),
               self._result("gmm", GaussianMixture(n_components=k, random_state=self.rs).fit(X).predict(X), df, X, {"k": k})]
        # DBSCAN: eps'i k-dist medyanından türet (jenerik, elle ayar yok)
        from sklearn.neighbors import NearestNeighbors
        d = NearestNeighbors(n_neighbors=10).fit(X).kneighbors(X)[0][:, -1]
        eps = float(np.percentile(d, 90))
        out.append(self._result("dbscan", DBSCAN(eps=eps, min_samples=10).fit_predict(X), df, X, {"eps": round(eps, 3), "min_samples": 10}))
        return out

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        if self.model is None:
            raise RuntimeError("fit_kmeans() çağrılmadı")
        return self.model.predict(self._matrix(df, fit=False))

    def label_names(self, labels: np.ndarray) -> pd.Series:
        return pd.Series(labels).map(self.names).fillna("Noise")

    # ── yardımcılar ────────────────────────────────────────────────────────
    def _result(self, method: str, labels: np.ndarray, df: pd.DataFrame, X: np.ndarray, params: dict) -> ClusterResult:
        y = df[self.schema.target].to_numpy()
        valid = labels >= 0
        uniq = sorted(set(labels[valid]))
        sil = float(silhouette_score(X[valid], labels[valid])) if len(uniq) > 1 and valid.sum() > len(uniq) else None
        db = float(davies_bouldin_score(X[valid], labels[valid])) if len(uniq) > 1 else None
        rates = {c: float(y[labels == c].mean()) for c in uniq}
        order = sorted(uniq, key=lambda c: -rates[c])
        names = {c: CLUSTER_NAMES[i] if i < len(CLUSTER_NAMES) else f"C{i}" for i, c in enumerate(order)}
        if method == "kmeans" and self.model is not None:
            self.names = names
        return ClusterResult(method, labels, names, len(uniq), sil, db, float((~valid).mean()), params)
