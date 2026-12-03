"""Step 7 closed loop: the learner picks the cards, the simulated user chooses, the learner updates.

Per step t (all users in parallel):
  1. refit every user's posterior / embedding on their own closed-loop history (t sessions)
  2. pick k cards from the request's Pareto pool (greedy: slot 1 = best under the model;
     thompson: slot 1 = best under the posterior mean, slots 2..k from posterior samples)
  3. the user chooses with the simulator's rules (true w, scale, slot bias, outlier trips)
Metrics per step: hit@1 (user takes slot 1), regret of slot 1 vs the best candidate under the
true w (z-units, no slot bias), w error of the model.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import torch

from .cards import card_pool, greedy, thompson
from .dataset import Sessions
from .utility import softmax


class ClosedLoopData:
    """First T requests (with candidate sets) of each user, with true preferences."""

    def __init__(self, cfg, ds_split: Sessions, cand: pd.DataFrame, X_all: np.ndarray, req: pd.DataFrame,
                 T: int):
        self.k = cfg["cards"]["k"]
        self.beta = np.array(cfg["simulator"]["slot_bias"], float)
        self.outlier_prob = cfg["simulator"]["outlier_prob"]
        starts = np.r_[0, np.flatnonzero(np.diff(cand.request_id.values)) + 1, len(cand)]
        self.block = {cand.request_id.values[s]: (s, e) for s, e in zip(starts[:-1], starts[1:])}
        self.X_all, self.layer = X_all, cand.layer.values
        ctx_cols = [f"c_{c}" for c in cfg["simulator"]["context"]]
        r = req[req.has_set & req.driver_id.isin(np.unique(ds_split.user))].sort_values(["driver_id", "session"])
        r = r.groupby("driver_id").head(T)
        counts = r.groupby("driver_id").size()
        keep = counts.index[counts == T]
        r = r[r.driver_id.isin(keep)]
        self.users = keep.values
        self.T = T
        self.rid = r.request_id.values.reshape(len(keep), T)
        self.C = r[ctx_cols].values.reshape(len(keep), T, -1).astype(float)
        # true w per (user, step) and true scale: taken from the logged dataset's user table
        u_first = pd.Series(np.arange(len(ds_split.user)), index=ds_split.user).groupby(level=0).first()
        self.scale = ds_split.scale_true[u_first.loc[self.users].values]
        self._ds = ds_split

    def true_w(self, users_tbl, E):
        zc = [c for c in users_tbl.columns if c.startswith("z_")]
        z = users_tbl.set_index("driver_id").loc[self.users, zc].values          # [U, D]
        return softmax(z[:, None, :] + self.C @ E)                               # [U, T, D]


def run(learner, data: ClosedLoopData, W_true: np.ndarray, policy: str, rng, n_ts: int = 16,
        oracle: bool = False) -> pd.DataFrame:
    U, T, k, D = len(data.users), data.T, data.k, W_true.shape[-1]
    hist = {f: [] for f in ("X", "mask", "y", "C", "user", "rank", "w_true", "scale", "outlier")}
    rows = []
    gen = torch.Generator().manual_seed(int(rng.integers(1 << 31)))
    for step in range(T):
        Ct = data.C[:, step]
        if oracle:
            w_mean, w_samp = W_true[:, step], None
        else:
            hds = Sessions(*(np.asarray(hist[f]) if hist["y"] else _empty(f, k, D, Ct.shape[1])
                             for f in ("X", "mask", "y", "C", "user", "rank")),
                           split=np.array(["cl"] * len(hist["y"])),
                           w_true=np.asarray(hist["w_true"]).reshape(-1, D),
                           scale_true=np.asarray(hist["scale"]), outlier=np.asarray(hist["outlier"]))
            state = learner.fit_users(hds, data.users)
            n = n_ts if policy == "thompson" else 0
            w_mean, _, w_samp = learner.weights(state, data.users, Ct, n_samples=n, gen=gen)
        for i, u in enumerate(data.users):
            s, e = data.block[data.rid[i, step]]
            X, L = data.X_all[s:e], data.layer[s:e]
            if policy == "thompson" and w_samp is not None:
                cards = thompson(X, L, k, w_mean[i], w_samp[i])
            else:
                cards = greedy(X, L, k, w_mean[i])
            wt = W_true[i, step]
            out = rng.random() < data.outlier_prob
            w_c = rng.dirichlet(np.ones(D)) if out else wt
            p = softmax(data.scale[i] * X[cards] @ w_c + data.beta[: len(cards)])
            ch = int(rng.choice(len(cards), p=p))
            ut = X @ wt
            rows.append((u, step, ch == 0, float(ut.max() - ut[cards[0]]),
                         float(np.abs(w_mean[i] - wt).sum()), len(card_pool(L, k))))
            Xp = np.zeros((k, D))
            m = np.zeros(k, bool)
            Xp[: len(cards)], m[: len(cards)] = X[cards], True
            for f, v in (("X", Xp), ("mask", m), ("y", ch), ("C", Ct[i]), ("user", u), ("rank", step),
                         ("w_true", wt), ("scale", data.scale[i]), ("outlier", out)):
                hist[f].append(v)
    return pd.DataFrame(rows, columns=["user", "step", "hit1", "regret", "w_l1", "pool"])


def _empty(f, k, D, Cd):
    return {"X": np.zeros((0, k, D)), "mask": np.zeros((0, k), bool), "y": np.zeros(0, int),
            "C": np.zeros((0, Cd)), "user": np.zeros(0, int), "rank": np.zeros(0, int)}[f]
