"""
DataVisualizer – jenerik EDA grafikleri (rollere göre; rol yoksa grafik atlanır).
Çıktı: artifacts/reports/figures/<dataset>/eda_*.png
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from ..core.constants import Roles
from ..schemas import DatasetSchema
from .profiler import ProfileResult

sns.set_theme(style="whitegrid", font_scale=0.9)


class DataVisualizer:
    def __init__(self, schema: DatasetSchema, out_dir: Path) -> None:
        self.s, self.out = schema, Path(out_dir)
        self.out.mkdir(parents=True, exist_ok=True)

    def run(self, df: pd.DataFrame, profile: ProfileResult) -> list[Path]:
        figs = [self.signal_ranking(profile), self.numeric_distributions(df, profile), self.categorical_rates(df, profile),
                self.correlation(df), self.decision_surface(df), self.interaction_heatmap(df), self.demographics(df), self.time(df)]
        return [f for f in figs if f]

    def _save(self, name: str) -> Path:
        p = self.out / name; plt.tight_layout(); plt.savefig(p, dpi=150); plt.close(); return p

    def signal_ranking(self, pr: ProfileResult) -> Path | None:
        ft = pr.feature_tests
        if ft.empty: return None
        top = ft.head(25).iloc[::-1]
        plt.figure(figsize=(8, 8))
        plt.barh(top["feature"], top["mutual_info"], color=["#EF4444" if s else "#94A3B8" for s in top["significant_bonferroni"]])
        plt.xlabel("Mutual information with target (bits)"); plt.title("Feature signal ranking (red = significant after Bonferroni)")
        return self._save("eda_signal_ranking.png")

    def numeric_distributions(self, df: pd.DataFrame, pr: ProfileResult, n: int = 6) -> Path | None:
        cols = pr.feature_tests[pr.feature_tests["type"] == "numeric"].head(n)["feature"].tolist()
        if not cols: return None
        fig, axes = plt.subplots(2, 3, figsize=(13, 7)); axes = axes.ravel()
        for ax, c in zip(axes, cols):
            for val, lab, col in [(0, "stay", "#3B82F6"), (1, "positive", "#EF4444")]:
                sns.kdeplot(df.loc[df[self.s.target] == val, c].astype(float), ax=ax, label=lab, color=col, fill=True, alpha=.3, warn_singular=False)
            ax.set_title(c); ax.legend()
        for ax in axes[len(cols):]: ax.axis("off")
        plt.suptitle("Top numeric features: distribution by target")
        return self._save("eda_numeric_distributions.png")

    def categorical_rates(self, df: pd.DataFrame, pr: ProfileResult, n: int = 9) -> Path | None:
        cols = pr.feature_tests[pr.feature_tests["type"] != "numeric"].head(n)["feature"].tolist()
        if not cols: return None
        fig, axes = plt.subplots(3, 3, figsize=(14, 11)); axes = axes.ravel(); base = df[self.s.target].mean()
        eff = pr.feature_tests.set_index("feature")["effect"]
        for ax, c in zip(axes, cols):
            g = df.groupby(c, observed=True)[self.s.target].mean().reset_index()
            g[c] = g[c].astype(str).str.slice(0, 14)
            sns.barplot(data=g, x=c, y=self.s.target, ax=ax, color="#F59E0B"); ax.axhline(base, ls="--", color="#64748B", lw=1)
            ax.set_ylabel("positive rate"); ax.set_title(f"{c}  (Cramér's V={eff[c]:.2f})"); ax.tick_params(axis="x", rotation=35)
        for ax in axes[len(cols):]: ax.axis("off")
        plt.suptitle("Target rate by category (dashed = overall)")
        return self._save("eda_categorical_rates.png")

    def correlation(self, df: pd.DataFrame) -> Path | None:
        num = df.select_dtypes("number")
        if num.shape[1] < 3: return None
        plt.figure(figsize=(16, 13)); sns.heatmap(num.corr(), cmap="coolwarm", center=0, vmin=-1, vmax=1, square=True, cbar_kws={"shrink": .6})
        plt.title("Correlation matrix – multicollinearity check")
        return self._save("eda_correlation_heatmap.png")

    def decision_surface(self, df: pd.DataFrame) -> Path | None:
        x, y = self.s.col(Roles.MONETARY), self.s.col(Roles.DATA_USAGE)
        if not (x in df and y in df): return None
        smp = df.sample(n=min(3000, len(df)), random_state=42)
        plt.figure(figsize=(8, 6)); sns.scatterplot(data=smp, x=x, y=y, hue=self.s.target, palette={0: "#3B82F6", 1: "#EF4444"}, alpha=.5, s=14)
        plt.title(f"{x} × {y}, coloured by target")
        return self._save("eda_decision_surface.png")

    def interaction_heatmap(self, df: pd.DataFrame) -> Path | None:
        x, y = self.s.col(Roles.MONETARY), self.s.col(Roles.DATA_USAGE)
        if not (x in df and y in df): return None
        try:
            qx = pd.qcut(df[x], 8, labels=[f"m{i}" for i in range(8)], duplicates="drop"); qy = pd.qcut(df[y], 8, labels=[f"u{i}" for i in range(8)], duplicates="drop")
        except ValueError:
            return None
        pv = df.groupby([qy, qx], observed=True)[self.s.target].mean().unstack()
        plt.figure(figsize=(8, 6)); sns.heatmap(pv, cmap="Reds", annot=True, fmt=".2f", cbar_kws={"label": "positive rate"})
        plt.xlabel(f"{x} octile (low → high)"); plt.ylabel(f"{y} octile (low → high)"); plt.title("Target rate: interaction")
        return self._save("eda_interaction.png")

    def demographics(self, df: pd.DataFrame) -> Path | None:
        age, occ, ctype = self.s.col(Roles.AGE), self.s.col(Roles.OCCUPATION), self.s.col(Roles.CUSTOMER_TYPE)
        pairs = [(a, b) for a, b in [(age, ctype), (occ, ctype), (age, occ)] if a in df and b in df and a != b]
        if not pairs: return None
        d = df.copy()
        if age in d: d[age] = pd.cut(d[age], [0, 25, 35, 45, 55, 200], labels=["<=25", "26-35", "36-45", "46-55", "56+"])
        fig, axes = plt.subplots(1, len(pairs), figsize=(5 * len(pairs), 4.5)); axes = np.atleast_1d(axes)
        for ax, (a, b) in zip(axes, pairs):
            pv = d.pivot_table(index=a, columns=b, values=self.s.target, aggfunc="mean", observed=True)
            sns.heatmap(pv, annot=True, fmt=".2f", cmap="Reds", ax=ax, cbar=False); ax.set_title(f"rate: {a} × {b}")
        return self._save("eda_demographics.png")

    def time(self, df: pd.DataFrame) -> Path | None:
        c = self.s.col(Roles.SIGNUP_DATE)
        if not (c in df and pd.api.types.is_datetime64_any_dtype(df[c])): return None
        g = df.groupby(df[c].dt.to_period("M"))[self.s.target].agg(["mean", "size"])
        fig, ax1 = plt.subplots(figsize=(10, 4)); ax1.bar(g.index.astype(str), g["size"], color="#CBD5E1")
        ax2 = ax1.twinx(); ax2.plot(g.index.astype(str), g["mean"], color="#EF4444", marker="o"); ax1.tick_params(axis="x", rotation=45)
        plt.title("Volume and target rate by month")
        return self._save("eda_time.png")
