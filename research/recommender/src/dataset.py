"""Logged sessions -> padded arrays [S, K, D] shared by every learner."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import path, sim_dir
from .simulator import context_matrix, true_weights
from .utility import criteria_x, load_norm


@dataclass
class Sessions:
    X: np.ndarray          # [S, K, D] criteria of shown cards, slot order
    mask: np.ndarray       # [S, K] card present
    y: np.ndarray          # [S] chosen slot
    C: np.ndarray          # [S, Cd] context
    user: np.ndarray       # [S] driver_id
    rank: np.ndarray       # [S] 0-based order of the session within its user
    split: np.ndarray      # [S]
    w_true: np.ndarray     # [S, D] true weights (no outlier)
    scale_true: np.ndarray  # [S]
    outlier: np.ndarray    # [S]

    def subset(self, sel) -> "Sessions":
        return Sessions(*(getattr(self, f)[sel] for f in self.__dataclass_fields__))

    def __len__(self):
        return len(self.y)


def load_sessions(cfg, seed: int | None = None) -> Sessions:
    data = path(cfg, "data")
    sd = sim_dir(cfg, cfg["seed"] if seed is None else seed)
    cand = pd.read_parquet(data / "candidates.parquet")
    sess = pd.read_parquet(sd / "sessions.parquet").sort_values(["driver_id", "session", "slot"])
    req = pd.read_parquet(data / "requests.parquet").set_index("request_id")
    users = pd.read_parquet(sd / "users_true.parquet")
    k = cfg["cards"]["k"]
    Xc = criteria_x(cand, load_norm(data))

    rid = sess.request_id.drop_duplicates().values
    S, D = len(rid), Xc.shape[1]
    row = pd.Series(np.arange(S), index=rid)
    si = row.loc[sess.request_id.values].values
    X = np.zeros((S, k, D))
    mask = np.zeros((S, k), bool)
    X[si, sess.slot.values] = Xc[sess.cand_row.values]
    mask[si, sess.slot.values] = True
    ch = sess[sess.chosen]
    y = np.zeros(S, int)
    y[row.loc[ch.request_id.values].values] = ch.slot.values

    r = req.loc[rid]
    ctx_cols = [f"c_{c}" for c in cfg["simulator"]["context"]]
    C = r[ctx_cols].values.astype(float)
    user = r.driver_id.values
    rank = r.groupby("driver_id").cumcount().values       # rid is sorted by (driver, session)
    w_true = true_weights(users, C, context_matrix(cfg), user)
    scale = users.set_index("driver_id").loc[user, "scale"].values
    outl = sess.drop_duplicates("request_id").outlier.values
    return Sessions(X, mask, y, C, user, rank, r.split.values, w_true, scale, outl)
