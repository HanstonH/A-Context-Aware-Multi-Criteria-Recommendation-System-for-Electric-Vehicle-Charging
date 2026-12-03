"""Card selection policies: which k Pareto trade-offs to show, in which slot order."""
from __future__ import annotations

import numpy as np


def card_pool(layer: np.ndarray, k: int) -> np.ndarray:
    """Pareto front first; add next layers until at least k stations (or none left)."""
    pool = np.array([], dtype=int)
    for L in np.unique(layer):
        if len(pool) >= k:
            break
        pool = np.concatenate([pool, np.where(layer == L)[0]])
    return pool


def farthest_point(X: np.ndarray, k: int, rng, first: int | None = None) -> np.ndarray:
    """k well-separated rows of X (greedy max-min distance)."""
    n = len(X)
    if n <= k:
        return np.arange(n)
    sel = [rng.integers(n) if first is None else first]
    d = np.linalg.norm(X - X[sel[0]], axis=1)
    while len(sel) < k:
        j = int(np.argmax(d))
        sel.append(j)
        d = np.minimum(d, np.linalg.norm(X - X[j], axis=1))
    return np.array(sel)


def random_separated(X: np.ndarray, layer: np.ndarray, k: int, rng) -> np.ndarray:
    """Logging policy: well-separated Pareto cards in random slot order (so slot bias is
    identifiable from the logs). Returns candidate row indices in slot order."""
    pool = card_pool(layer, k)
    pick = pool[farthest_point(X[pool], k, rng)]
    return rng.permutation(pick)


def greedy(X: np.ndarray, layer: np.ndarray, k: int, w: np.ndarray) -> np.ndarray:
    """Top-k Pareto pool by w^T x, best in slot 1."""
    pool = card_pool(layer, k)
    u = X[pool] @ w
    return pool[np.argsort(-u)][:k]


def thompson(X: np.ndarray, layer: np.ndarray, k: int, w_mean: np.ndarray, w_samples: np.ndarray) -> np.ndarray:
    """Slot 1 = best under the posterior mean; slots 2..k = best under successive posterior
    samples (skipping repeats), then greedy fill."""
    pool = card_pool(layer, k)
    Xp = X[pool]
    order = [int(np.argmax(Xp @ w_mean))]
    for w in w_samples:
        if len(order) >= k:
            break
        j = int(np.argmax(Xp @ w))
        if j not in order:
            order.append(j)
    for j in np.argsort(-(Xp @ w_mean)):
        if len(order) >= k:
            break
        if j not in order:
            order.append(int(j))
    return pool[np.array(order)]
