"""Probabilistic metrics, pooled across all stations (never averaged per station).

BSS = 1 - Brier_model / Brier_baseline, baseline = historical flip-rate model.
95% CI by a day-block bootstrap over test days (rows within a day stay together, which
respects temporal and cross-station correlation).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score


def brier(y, p) -> float:
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    return float(np.mean((p - y) ** 2))


def bss_ci(y, p, p_base, day, n_boot: int = 1000, seed: int = 42):
    y = np.asarray(y, float)
    se_m = (np.asarray(p, float) - y) ** 2
    se_b = (np.asarray(p_base, float) - y) ** 2
    d = pd.DataFrame({"day": np.asarray(day), "m": se_m, "b": se_b})
    g = d.groupby("day").agg(m=("m", "sum"), b=("b", "sum"))
    M, B = g.m.values, g.b.values
    point = 1 - M.sum() / B.sum()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(M), size=(n_boot, len(M)))
    boots = 1 - M[idx].sum(1) / B[idx].sum(1)
    lo, hi = np.quantile(boots, [0.025, 0.975])
    return float(point), float(lo), float(hi)


def evaluate(y, p, p_base, day) -> dict:
    y = np.asarray(y)
    out = {"n": int(len(y)), "positives": int(y.sum()), "pos_rate": float(y.mean())}
    if y.sum() == 0 or y.sum() == len(y):
        out.update(pr_auc=np.nan, roc_auc=np.nan)
    else:
        out["pr_auc"] = float(average_precision_score(y, p))
        out["roc_auc"] = float(roc_auc_score(y, p))
    out["brier"] = brier(y, p)
    out["brier_base"] = brier(y, p_base)
    b, lo, hi = bss_ci(y, p, p_base, day)
    out.update(bss=b, bss_lo=lo, bss_hi=hi)
    return out


def calibration_table(y, p, n_bins: int = 15) -> pd.DataFrame:
    """Quantile-binned reliability table (bins with equal counts; positives are rare)."""
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    q = np.unique(np.quantile(p, np.linspace(0, 1, n_bins + 1)))
    b = np.clip(np.searchsorted(q, p, side="right") - 1, 0, len(q) - 2)
    df = pd.DataFrame({"b": b, "y": y, "p": p})
    return df.groupby("b").agg(p_mean=("p", "mean"), y_rate=("y", "mean"), n=("y", "size")).reset_index(drop=True)


def ece(y, p, n_bins: int = 15) -> float:
    t = calibration_table(y, p, n_bins)
    return float(np.sum(t.n * np.abs(t.p_mean - t.y_rate)) / t.n.sum())
