"""Step 3: synthetic users with hidden preferences, and their logged choices.

w_true(c) = softmax(log(base_w[type]) + c @ E + eta_user)
P(choose card i) ~ exp(scale_user * w^T x_i + slot_bias[slot_i]); outlier trips use w ~ Dirichlet(1).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .cards import random_separated
from .utility import softmax

DIST = {"train": "in_dist", "val": "in_dist", "test": "in_dist", "ood": "ood"}


def context_matrix(cfg) -> np.ndarray:
    sc = cfg["simulator"]
    return np.array([sc["context_effect"][c] for c in sc["context"]], float)      # [C, D]


def sample_users(cfg, drivers: pd.DataFrame, rng) -> pd.DataFrame:
    sc = cfg["simulator"]
    types = sc["types"]
    rows = []
    for d in drivers.itertuples(index=False):
        dist = DIST[d.split]
        t = rng.choice(len(types), p=sc["type_mix"][dist])
        base = np.log(np.array(sc["base_weights"][types[t]]))
        z = base + rng.normal(0, sc["user_noise_sd"][dist], len(base))
        scale = sc["scale_median"] * sc["scale_mult"][dist] * np.exp(rng.normal(0, sc["scale_log_sd"][dist]))
        rows.append((d.driver_id, d.split, types[t], *z, scale))
    zc = [f"z_{c}" for c in cfg["criteria"]]
    return pd.DataFrame(rows, columns=["driver_id", "split", "type", *zc, "scale"])


def true_weights(users: pd.DataFrame, C: np.ndarray, E: np.ndarray, driver_ids: np.ndarray) -> np.ndarray:
    """w_true per session (without outliers) [S, D]."""
    zc = [c for c in users.columns if c.startswith("z_")]
    z = users.set_index("driver_id").loc[driver_ids, zc].values
    return softmax(z + C @ E)


def simulate_choices(cfg, users, req, cand, X_all, rng) -> pd.DataFrame:
    """Log one session per request with the random well-separated card policy."""
    sc = cfg["simulator"]
    k = cfg["cards"]["k"]
    E = context_matrix(cfg)
    ctx_cols = [f"c_{c}" for c in sc["context"]]
    beta = np.array(sc["slot_bias"], float)
    req = req[req.has_set].sort_values("request_id")
    C = req[ctx_cols].values
    W = true_weights(users, C, E, req.driver_id.values)
    scale = users.set_index("driver_id").loc[req.driver_id.values, "scale"].values

    starts = np.r_[0, np.flatnonzero(np.diff(cand.request_id.values)) + 1, len(cand)]
    rid_to_block = {cand.request_id.values[s]: (s, e) for s, e in zip(starts[:-1], starts[1:])}
    layer = cand.layer.values
    out = []
    for i, r in enumerate(req.itertuples(index=False)):
        s, e = rid_to_block[r.request_id]
        X, L = X_all[s:e], layer[s:e]
        cards = random_separated(X, L, k, rng)
        outlier = rng.random() < sc["outlier_prob"]
        w = rng.dirichlet(np.ones(W.shape[1])) if outlier else W[i]
        u = scale[i] * X[cards] @ w + beta[: len(cards)]
        p = softmax(u)
        ch = rng.choice(len(cards), p=p)
        out.append(pd.DataFrame({
            "request_id": r.request_id, "driver_id": r.driver_id, "split": r.split, "session": r.session,
            "slot": np.arange(len(cards)), "cand_row": s + cards, "station": cand.station.values[s + cards],
            "chosen": np.arange(len(cards)) == ch, "outlier": outlier,
        }))
    return pd.concat(out, ignore_index=True)
