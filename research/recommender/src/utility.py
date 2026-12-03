"""Criteria vector and utility (numpy). Utility U_i = scale * w^T x_i + beta_slot[slot_i]."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

CRIT_COLS = ("cost_ntd", "total_min", "p_free")
SIGN = np.array([-1.0, -1.0, 1.0])          # higher x = better


def load_norm(data_dir) -> dict:
    return json.loads((data_dir / "norm.json").read_text())


def criteria_x(df: pd.DataFrame, norm: dict) -> np.ndarray:
    """[n, 3] z-scored criteria oriented so higher is better: [-cost, -time, p_free]."""
    mu = np.array([norm[c][0] for c in CRIT_COLS])
    sd = np.array([norm[c][1] for c in CRIT_COLS])
    return SIGN * (df[list(CRIT_COLS)].values - mu) / sd


def softmax(z: np.ndarray, axis: int = -1) -> np.ndarray:
    e = np.exp(z - z.max(axis=axis, keepdims=True))
    return e / e.sum(axis=axis, keepdims=True)


def utility(X: np.ndarray, w: np.ndarray, scale, beta_slot=None) -> np.ndarray:
    """X [..., K, D], w [..., D], scale scalar or [...]. Slot k = position k along K."""
    u = np.asarray(scale)[..., None] * np.einsum("...kd,...d->...k", X, w)
    if beta_slot is not None:
        u = u + np.asarray(beta_slot)[: X.shape[-2]]
    return u
