"""Evaluator – çapraz doğrulama, kilitli test metrikleri, iş metrikleri ve grafik verileri."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score, roc_curve)
from sklearn.model_selection import StratifiedKFold, cross_validate


class Evaluator:
    CV_SCORING = {"roc_auc": "roc_auc", "pr_auc": "average_precision", "f1": "f1",
                  "recall": "recall", "precision": "precision", "accuracy": "accuracy"}

    def __init__(self, cv_folds: int = 5, random_state: int = 42) -> None:
        self.cv = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=random_state)

    def cross_validate(self, pipe, X: pd.DataFrame, y: np.ndarray) -> dict:
        cv = cross_validate(pipe, X, y, cv=self.cv, scoring=self.CV_SCORING, n_jobs=1)
        return {k: {"mean": float(np.mean(cv[f"test_{k}"])), "std": float(np.std(cv[f"test_{k}"]))} for k in self.CV_SCORING}

    # ── holdout ────────────────────────────────────────────────────────────
    @staticmethod
    def precision_at_top(y: np.ndarray, p: np.ndarray, frac: float = 0.2) -> float:
        k = max(1, int(len(p) * frac)); idx = np.argsort(-p)[:k]
        return float(y[idx].mean())

    @staticmethod
    def recall_at_top(y: np.ndarray, p: np.ndarray, frac: float = 0.2) -> float:
        k = max(1, int(len(p) * frac)); idx = np.argsort(-p)[:k]
        return float(y[idx].sum() / max(1, y.sum()))

    def holdout(self, y: np.ndarray, p: np.ndarray, threshold: float = 0.5) -> dict:
        pred = (p >= threshold).astype(int)
        return {"roc_auc": float(roc_auc_score(y, p)), "pr_auc": float(average_precision_score(y, p)),
                "accuracy": float(accuracy_score(y, pred)), "precision": float(precision_score(y, pred, zero_division=0)),
                "recall": float(recall_score(y, pred)), "f1": float(f1_score(y, pred)),
                "precision_at_top20": self.precision_at_top(y, p), "recall_at_top20": self.recall_at_top(y, p)}

    def curves(self, y: np.ndarray, p: np.ndarray) -> dict:
        fpr, tpr, _ = roc_curve(y, p)
        idx = np.linspace(0, len(fpr) - 1, min(50, len(fpr))).astype(int)
        frac_pos, mean_pred = calibration_curve(y, p, n_bins=10, strategy="quantile")
        tn, fp, fn, tp = confusion_matrix(y, (p >= 0.5).astype(int)).ravel()
        sweep = []
        for t in np.round(np.arange(0.10, 0.91, 0.05), 2):
            pred = (p >= t).astype(int)
            sweep.append({"threshold": float(t), "flagged": int(pred.sum()),
                          "precision": float(precision_score(y, pred, zero_division=0)),
                          "recall": float(recall_score(y, pred)), "f1": float(f1_score(y, pred))})
        return {"roc_curve": [{"fpr": float(fpr[i]), "tpr": float(tpr[i])} for i in idx],
                "calibration": [{"predicted": float(a), "actual": float(b)} for a, b in zip(mean_pred, frac_pos)],
                "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
                "threshold_sweep": sweep}
