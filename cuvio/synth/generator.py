"""
TabularSynthesizer – gerçek bir tablodan sentetik satır üretir (sıralı CART sentezi, synthpop yöntemi).

Nasıl çalışır:
  1. Kolonlar arası DETERMİNİSTİK bağımlılıklar bulunur (district → province, clv_segment → clv_emoji,
     cdate → T ...). Bağımlı kolonlar üretilmez, belirleyicisinden tabloyla türetilir; böylece ilişki bozulmaz.
  2. Kalan "kök" kolonlar sırayla üretilir: j. kolon, önceki kolonlar üzerine kurulan bir karar ağacıyla
     modellenir; sentetik satır hangi yaprağa düşüyorsa o yapraktaki GERÇEK değerlerden biri çekilir.
     Hedef kolon ilk sıradadır, bu yüzden sınıf dengesi ve hedefle ilişkiler korunur.
  3. Çok değerli sürekli kolonlarda aynı yapraktan iki bağışçı arasında enterpolasyon yapılır
     (gerçek değerin birebir kopyası çıkmasın).
  4. Kimlik benzeri kolonlar (çoğu benzersiz tamsayı/metin) gerçek ID'lerle çakışmayan yeni değerlerle doldurulur.
  5. Gerçek veride %100 sağlanan A ≤ B eşitsizlikleri (recency ≤ T gibi) sentetikte de zorlanır.

Üretilen satırlar GERÇEK MÜŞTERİ DEĞİLDİR; kalite raporu (quality_report) gerçeğe ne kadar benzediğini ölçer.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor


@dataclass
class SynthPlan:
    id_like: list[str] = field(default_factory=list)
    derived: dict[str, str] = field(default_factory=dict)        # bağımlı kolon -> belirleyici
    roots: list[str] = field(default_factory=list)               # üretim sırası
    constraints: list[tuple[str, str]] = field(default_factory=list)  # (a, b): a <= b
    elapsed: list[tuple[str, str, float]] = field(default_factory=list)  # (n, tarih, son_gün): n >= son_gün - tarih
    dates: list[str] = field(default_factory=list)


class TabularSynthesizer:
    def __init__(self, target: str | None = None, min_leaf: int | None = None, smooth_min_unique: int = 1000,
                 fd_max_unique_ratio: float = 0.2, random_state: int = 42) -> None:
        self.target, self.min_leaf = target, min_leaf
        self.smooth_min_unique, self.fd_max_unique_ratio = smooth_min_unique, fd_max_unique_ratio
        self.rng = np.random.default_rng(random_state)
        self.random_state = random_state
        self.plan = SynthPlan()

    # ── fit ────────────────────────────────────────────────────────────────
    def fit(self, df: pd.DataFrame) -> "TabularSynthesizer":
        self.columns = list(df.columns)
        self.dtypes = df.dtypes.to_dict()
        real = df.copy()
        # tarihler: metin de olsa sıra sayısına çevir (ağaç sayısal görsün), sonda geri çevrilir
        self._date_fmt: dict[str, str | None] = {}
        for c in real.columns:
            if pd.api.types.is_datetime64_any_dtype(real[c]):
                self._date_fmt[c] = None
            elif real[c].dtype == object and self._looks_like_date(real[c]):
                self._date_fmt[c] = "%Y-%m-%d"
        for c in self._date_fmt:
            real[c] = pd.to_datetime(real[c], errors="coerce").map(lambda t: t.toordinal() if pd.notna(t) else np.nan)
        self.real = real
        n = len(real)
        self.min_leaf = self.min_leaf or max(5, n // 1000)

        p = SynthPlan(dates=list(self._date_fmt))
        p.id_like = [c for c in real.columns if c != self.target and c not in self._date_fmt
                     and (pd.api.types.is_integer_dtype(real[c]) or real[c].dtype == object)
                     and real[c].nunique() / n > 0.5]
        cand = [c for c in real.columns if c not in p.id_like]
        p.derived = self._functional_dependencies(real[cand])
        p.roots = [c for c in cand if c not in p.derived]
        if self.target in p.roots:
            p.roots.remove(self.target); p.roots.insert(0, self.target)
        p.constraints = self._inequalities(real[[c for c in cand if pd.api.types.is_numeric_dtype(real[c])]])
        # "tarihten bu yana geçen gün" kolonları: n >= (son tarih - tarih) gerçek veride hep sağlanıyorsa korunur
        for d in p.dates:
            last = real[d].max()
            for c in cand:
                if c not in p.dates and pd.api.types.is_numeric_dtype(real[c]) and real[c].nunique() > 20:
                    gap = real[c] - (last - real[d])
                    if gap.min() == 0 and (gap > 0).any():
                        p.elapsed.append((c, d, float(last)))
        self.plan = p

        self._lookup = {b: real.drop_duplicates(a).set_index(a)[b] for b, a in p.derived.items()}
        self._codes = {c: self._category_codes(real[c]) for c in p.roots if real[c].dtype == object}
        self._trees: dict[str, tuple] = {}
        X = self._encode(real[p.roots])
        for j, c in enumerate(p.roots):
            if j == 0:
                continue
            y = real[c]
            is_cat = y.dtype == object or y.nunique() <= 20
            tree = (DecisionTreeClassifier if is_cat else DecisionTreeRegressor)(min_samples_leaf=self.min_leaf, random_state=self.random_state)
            Xj = X.iloc[:, :j].to_numpy(dtype=float)
            tree.fit(Xj, self._codes[c].loc[y].to_numpy() if c in self._codes else (y.astype(str) if is_cat else y.astype(float)))
            leaves = tree.apply(Xj)
            order = np.argsort(leaves, kind="stable")
            uniq, start = np.unique(leaves[order], return_index=True)
            self._trees[c] = (tree, dict(zip(uniq, zip(start, np.append(start[1:], len(order))))), y.to_numpy()[order])
        return self

    # ── sample ─────────────────────────────────────────────────────────────
    def sample(self, n: int) -> pd.DataFrame:
        p, real = self.plan, self.real
        out: dict[str, np.ndarray] = {}
        first = p.roots[0]
        out[first] = real[first].to_numpy()[self.rng.integers(0, len(real), n)]
        enc = np.empty((n, len(p.roots)), dtype=float)
        enc[:, 0] = self._encode_col(first, out[first])
        for j, c in enumerate(p.roots[1:], start=1):
            tree, bounds, donors = self._trees[c]
            leaves = tree.apply(enc[:, :j])
            vals = np.empty(n, dtype=donors.dtype)
            smooth = pd.api.types.is_float_dtype(real[c]) and real[c].nunique() >= self.smooth_min_unique
            for leaf in np.unique(leaves):
                idx = np.where(leaves == leaf)[0]
                lo, hi = bounds[leaf]
                pick = donors[self.rng.integers(lo, hi, len(idx))]
                if smooth:
                    other = donors[self.rng.integers(lo, hi, len(idx))]
                    pick = pick + self.rng.random(len(idx)) * (other - pick)
                vals[idx] = pick
            out[c] = vals
            enc[:, j] = self._encode_col(c, vals)
        syn = pd.DataFrame(out)

        pending = dict(p.derived)
        while pending:                               # zincirli bağımlılıklar (score → segment → emoji)
            ready = [b for b, a in pending.items() if a in syn.columns]
            if not ready:
                raise RuntimeError(f"bağımlılık çözülemedi: {pending}")
            for b in ready:
                syn[b] = syn[pending.pop(b)].map(self._lookup[b]).to_numpy()
        for c, d, last in p.elapsed:
            syn[c] = np.maximum(syn[c], last - syn[d].round())
        for a, b in p.constraints:
            syn[a] = np.minimum(syn[a], syn[b])
        for c in p.id_like:
            syn[c] = self._fresh_ids(real[c], n)
        for c, fmt in self._date_fmt.items():
            d = pd.to_datetime(syn[c].round().astype("Int64").map(lambda o: pd.Timestamp.fromordinal(int(o)) if pd.notna(o) else pd.NaT))
            syn[c] = d.dt.strftime(fmt) if fmt else d
        syn = syn[self.columns]
        for c, t in self.dtypes.items():             # tamsayı kolonlar tamsayı kalsın
            if pd.api.types.is_integer_dtype(t) and c not in self._date_fmt:
                syn[c] = syn[c].astype(t)
        return syn

    # ── parçalar ───────────────────────────────────────────────────────────
    @staticmethod
    def _looks_like_date(s: pd.Series) -> bool:
        v = s.dropna().astype(str).head(200)
        if not len(v) or not v.str.match(r"^\d{4}-\d{2}-\d{2}").all():
            return False
        return pd.to_datetime(v, errors="coerce").notna().all()

    def _functional_dependencies(self, df: pd.DataFrame) -> dict[str, str]:
        """b = f(a) olan çiftler. Belirleyici az değerli olmalı (yoksa her şey 'bağımlı' görünür)."""
        n = len(df)
        nun = df.nunique()
        dets = [c for c in df.columns if 2 <= nun[c] <= n * self.fd_max_unique_ratio and n / nun[c] >= 5]
        fd: dict[str, list[str]] = {}
        for a in dets:
            g = df.groupby(a, observed=True)
            for b in df.columns:
                if b != a and nun[b] <= nun[a] and nun[b] >= 2 and g[b].nunique().max() == 1:
                    fd.setdefault(b, []).append(a)
        order = {c: i for i, c in enumerate(df.columns)}
        derived: dict[str, str] = {}
        for b, cands in fd.items():
            # karşılıklı (birebir) eşleşmede sonra gelen kolon bağımlı sayılır; hedef asla bağımlı olmaz
            cands = [a for a in cands if not (b in fd.get(a, []) and order[b] < order[a])]
            if cands and b != self.target:
                derived[b] = min(cands, key=lambda a: (nun[a], order[a]))
        # döngü kalmasın
        for b in list(derived):
            seen, cur = {b}, derived[b]
            while cur in derived:
                if cur in seen:
                    del derived[b]; break
                seen.add(cur); cur = derived[cur]
        return derived

    @staticmethod
    def _inequalities(num: pd.DataFrame) -> list[tuple[str, str]]:
        out, cols = [], [c for c in num.columns if num[c].nunique() > 20]
        for a in cols:
            for b in cols:
                if a != b and num[a].max() > num[b].min() and (num[a] <= num[b]).all() and (num[a] < num[b]).any():
                    out.append((a, b))
        return out

    @staticmethod
    def _category_codes(s: pd.Series) -> pd.Series:
        vc = s.value_counts()
        return pd.Series(np.arange(len(vc), dtype=float), index=vc.index)

    def _encode_col(self, c: str, vals: np.ndarray) -> np.ndarray:
        if c in self._codes:
            return self._codes[c].reindex(vals).to_numpy()
        return pd.to_numeric(pd.Series(vals), errors="coerce").to_numpy(dtype=float)

    def _encode(self, df: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({c: self._encode_col(c, df[c].to_numpy()) for c in df.columns})

    def _fresh_ids(self, real: pd.Series, n: int) -> np.ndarray:
        """Gerçek ID'lerle çakışmayan, benzer tekrar oranına sahip yeni kimlikler."""
        ratio = real.nunique() / len(real)
        lo, hi = 1, n * 1000
        while lo < hi:                               # m havuzundan n çekimde beklenen tekil oranı = ratio
            m = (lo + hi) // 2
            if m * (1 - np.exp(-n / m)) / n < ratio: lo = m + 1
            else: hi = m
        draws = self.rng.integers(0, lo, n)
        if pd.api.types.is_integer_dtype(real):
            return int(real.max()) + 1 + draws
        return np.array([f"SYN{d:08d}" for d in draws], dtype=object)


# ── kalite ölçümü ──────────────────────────────────────────────────────────
def quality_report(real: pd.DataFrame, syn: pd.DataFrame, target: str | None, plan: SynthPlan, random_state: int = 42) -> dict:
    """Sentetik veri gerçeğe ne kadar benziyor? Marjinaller, korelasyon, model faydası (TSTR), ayırt edilebilirlik, kopya."""
    from scipy.stats import ks_2samp
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import cross_val_predict, train_test_split

    skip = set(plan.id_like) | set(plan.dates)
    cols = [c for c in real.columns if c not in skip]
    num = [c for c in cols if pd.api.types.is_numeric_dtype(real[c])]
    cat = [c for c in cols if c not in num]
    ks = {c: float(ks_2samp(real[c].astype(float), syn[c].astype(float)).statistic) for c in num}
    tv = {}
    for c in cat:
        a, b = real[c].value_counts(normalize=True), syn[c].value_counts(normalize=True)
        tv[c] = float(a.subtract(b, fill_value=0).abs().sum() / 2)
    cr, cs = real[num].corr().to_numpy(), syn[num].corr().to_numpy()
    rep = {"rows_real": int(len(real)), "rows_synthetic": int(len(syn)),
           "ks_mean": float(np.mean(list(ks.values()))), "ks_max": max(ks.items(), key=lambda kv: kv[1]),
           "tv_mean": float(np.mean(list(tv.values()))) if tv else 0.0,
           "corr_mean_abs_diff": float(np.nanmean(np.abs(cr - cs))), "corr_max_abs_diff": float(np.nanmax(np.abs(cr - cs))),
           "derived_consistent": {b: bool(syn.groupby(a, observed=True)[b].nunique().max() == 1) for b, a in plan.derived.items()},
           "constraints_hold": {f"{a}<={b}": bool((syn[a] <= syn[b]).all()) for a, b in plan.constraints}}
    for c, d, last in plan.elapsed:
        days = pd.Timestamp.fromordinal(int(last)) - pd.to_datetime(syn[d])
        rep["constraints_hold"][f"{c}>=days_since_{d}"] = bool((syn[c] >= days.dt.days).all())

    def enc(df):
        X = df[cols].copy()
        for c in cat:
            X[c] = X[c].astype("category").cat.set_categories(sorted(real[c].dropna().unique())).cat.codes
        return X

    key_cols = [c for c in cols if c != target]
    merged = syn[key_cols].round(6).merge(real[key_cols].round(6).drop_duplicates(), how="inner", on=key_cols)
    rep["exact_copies_of_real_rows"] = int(len(merged))

    # ayırt edilebilirlik: 0.5 = ayırt edilemiyor, 1.0 = tamamen farklı
    k = min(len(real), len(syn), 10000)
    both = pd.concat([enc(real.sample(k, random_state=random_state)), enc(syn.sample(k, random_state=random_state))], ignore_index=True)
    lab = np.r_[np.zeros(k), np.ones(k)]
    pr = cross_val_predict(HistGradientBoostingClassifier(max_iter=150, random_state=random_state), both, lab, cv=3, method="predict_proba")[:, 1]
    rep["discriminator_auc"] = float(roc_auc_score(lab, pr))

    if target and target in real and real[target].nunique() == 2:
        yr = (real[target] == real[target].unique()[0]).astype(int)
        ys = (syn[target] == real[target].unique()[0]).astype(int)
        rep["target_rate"] = {"real": float(real[target].value_counts(normalize=True).iloc[0]), "synthetic": float(syn[target].value_counts(normalize=True).reindex(real[target].value_counts().index).iloc[0])}
        Xr, Xs = enc(real).drop(columns=[target]), enc(syn).drop(columns=[target])
        # hedefi tek başına neredeyse veren kolonlar (sızıntı) fayda ölçümünü anlamsızlaştırır; dışarıda tutulur
        leak = [c for c in Xr.columns if max(a := roc_auc_score(yr, Xr[c]), 1 - a) > 0.995]
        Xr, Xs = Xr.drop(columns=leak), Xs.drop(columns=leak)
        tr, te = train_test_split(np.arange(len(real)), test_size=0.2, stratify=yr, random_state=random_state)
        mk = lambda: HistGradientBoostingClassifier(max_iter=200, random_state=random_state)
        trtr = roc_auc_score(yr.iloc[te], mk().fit(Xr.iloc[tr], yr.iloc[tr]).predict_proba(Xr.iloc[te])[:, 1])
        tstr = roc_auc_score(yr.iloc[te], mk().fit(Xs, ys).predict_proba(Xr.iloc[te])[:, 1])
        rep["utility"] = {"train_real_test_real_auc": float(trtr), "train_synth_test_real_auc": float(tstr), "excluded_leakage": leak}
    return rep
