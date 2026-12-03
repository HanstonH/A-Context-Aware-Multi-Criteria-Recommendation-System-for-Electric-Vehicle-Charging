"""Choice metrics. Inputs are numpy: logits [S,K] (-inf for missing cards), y [S]."""
from __future__ import annotations

import numpy as np


def _logp(lg):
    m = lg.max(1, keepdims=True)
    return lg - m - np.log(np.exp(lg - m).sum(1, keepdims=True))


def hit1(lg, y):
    return float((lg.argmax(1) == y).mean())


def ndcg(lg, y):
    """One relevant card: 1 / log2(2 + 0-based rank of the chosen card)."""
    rank = (lg > lg[np.arange(len(y)), y][:, None]).sum(1)
    return float((1 / np.log2(2 + rank)).mean())


def logloss(lg, y):
    return float(-_logp(lg)[np.arange(len(y)), y].mean())


def w_l1(w_pred, w_true):
    return float(np.abs(w_pred - w_true).sum(1).mean())


def w_cos(w_pred, w_true):
    num = (w_pred * w_true).sum(1)
    return float((num / (np.linalg.norm(w_pred, axis=1) * np.linalg.norm(w_true, axis=1))).mean())


def regret(X, mask, w_true, w_pred):
    """True-utility gap (z-units) between the best shown card and the model's top card,
    ignoring slot bias."""
    ut = np.where(mask, np.einsum("skd,sd->sk", X, w_true), -np.inf)
    up = np.where(mask, np.einsum("skd,sd->sk", X, w_pred), -np.inf)
    return float((ut.max(1) - ut[np.arange(len(X)), up.argmax(1)]).mean())


def all_metrics(lg, y, X, mask, w_pred, w_true) -> dict:
    return {"hit1": hit1(lg, y), "ndcg": ndcg(lg, y), "logloss": logloss(lg, y),
            "w_l1": w_l1(w_pred, w_true), "w_cos": w_cos(w_pred, w_true),
            "regret": regret(X, mask, w_true, w_pred)}
