"""Step 4 baselines: fixed weights, population MNL, regularized per-user MNL, oracle.

Every model exposes predict(ds, fit_ds=None) -> (logits [S,K], w [S,D]) as numpy.
"""
from __future__ import annotations

import numpy as np
import torch

from .dataset import Sessions
from .mnl import DT, fit_lbfgs, full_beta, logits, nll, t


def _tensors(ds: Sessions):
    return t(ds.X), torch.as_tensor(ds.mask), torch.as_tensor(ds.y), t(ds.C)


class Oracle:
    """True weights, scale and slot bias: the ceiling (choice noise + outliers remain)."""
    name = "oracle"

    def __init__(self, slot_bias):
        self.beta = np.asarray(slot_bias, float)

    def n_params(self):
        return 0

    def predict(self, ds, fit_ds=None):
        X, mask, _, _ = _tensors(ds)
        lg = logits(X, mask, t(ds.w_true), t(ds.scale_true), t(self.beta[: ds.X.shape[1]]))
        return lg.numpy(), ds.w_true


class FixedWeights:
    """Equal weights; only the scale and slot effects are fit (train users)."""
    name = "fixed"

    def fit(self, train: Sessions):
        X, mask, y, _ = _tensors(train)
        K, D = X.shape[1], X.shape[2]
        self.w = torch.full((D,), 1.0 / D, dtype=DT)
        self.log_s = torch.zeros(1, dtype=DT, requires_grad=True)
        self.beta = torch.zeros(K - 1, dtype=DT, requires_grad=True)
        fit_lbfgs([self.log_s, self.beta],
                  lambda: nll(logits(X, mask, self.w.expand(len(y), D), self.log_s.exp(), full_beta(self.beta)), y).mean())
        return self

    def predict(self, ds, fit_ds=None):
        X, mask, _, _ = _tensors(ds)
        with torch.no_grad():
            w = self.w.expand(len(ds), -1)
            lg = logits(X, mask, w, self.log_s.exp(), full_beta(self.beta))
        return lg.numpy(), w.numpy()


class PopulationMNL:
    """One preference model for everyone: z = z0 + c @ Wc, shared scale and slot effects."""
    name = "population"

    def __init__(self, l2: float = 1e-3):
        self.l2 = l2

    def z(self, C):
        return self.z0 + C @ self.Wc

    def fit(self, train: Sessions):
        X, mask, y, C = _tensors(train)
        K, D, Cd = X.shape[1], X.shape[2], C.shape[1]
        self.z0 = torch.zeros(D, dtype=DT, requires_grad=True)
        self.Wc = torch.zeros(Cd, D, dtype=DT, requires_grad=True)
        self.log_s = torch.zeros(1, dtype=DT, requires_grad=True)
        self.beta = torch.zeros(K - 1, dtype=DT, requires_grad=True)

        def loss():
            w = torch.softmax(self.z(C), -1)
            reg = self.l2 * (self.z0.pow(2).sum() + self.Wc.pow(2).sum())
            return nll(logits(X, mask, w, self.log_s.exp(), full_beta(self.beta)), y).mean() + reg

        fit_lbfgs([self.z0, self.Wc, self.log_s, self.beta], loss)
        return self

    def fit_users(self, fit_ds, users):
        return None

    def weights(self, state, users, C, n_samples: int = 0, gen=None):
        with torch.no_grad():
            w = torch.softmax(self.z(t(C)), -1)
            s = self.log_s.exp().expand(len(w))
        return w.numpy(), s.numpy(), None

    def n_params(self):
        return int(self.z0.numel() + self.Wc.numel() + 1 + self.beta.numel())

    def predict(self, ds, fit_ds=None, delta=None):
        X, mask, _, C = _tensors(ds)
        with torch.no_grad():
            z = self.z(C) if delta is None else self.z(C) + delta
            w = torch.softmax(z, -1)
            lg = logits(X, mask, w, self.log_s.exp(), full_beta(self.beta))
        return lg.numpy(), w.numpy()


class RegularizedMNL:
    """Population MNL + per-user offset delta_u on z, L2-penalised toward 0 (= the population).
    delta_u is fit on the user's sessions in fit_ds only."""
    name = "regularized"

    def __init__(self, pop: PopulationMNL, lam: float):
        self.pop, self.lam = pop, lam

    def fit_users(self, fit_ds: Sessions, users: np.ndarray) -> dict:
        D = fit_ds.X.shape[2]
        uix = {u: i for i, u in enumerate(users)}
        delta = torch.zeros(len(users), D, dtype=DT, requires_grad=True)
        if len(fit_ds):
            X, mask, y, C = _tensors(fit_ds)
            ui = torch.as_tensor([uix[u] for u in fit_ds.user])
            with torch.no_grad():
                z_pop = self.pop.z(C)
                s, b = self.pop.log_s.exp(), full_beta(self.pop.beta)

            def loss():
                w = torch.softmax(z_pop + delta[ui], -1)
                return nll(logits(X, mask, w, s, b), y).sum() + 0.5 * self.lam * delta.pow(2).sum()

            fit_lbfgs([delta], loss)
        return {u: delta[i].detach() for u, i in uix.items()}

    def weights(self, state, users, C, n_samples: int = 0, gen=None):
        delta = torch.stack([state[u] for u in users])
        with torch.no_grad():
            w = torch.softmax(self.pop.z(t(C)) + delta, -1)
            s = self.pop.log_s.exp().expand(len(w))
        return w.numpy(), s.numpy(), None

    def n_params(self):
        return self.pop.n_params()

    def predict(self, ds, fit_ds=None):
        fit_ds = fit_ds if fit_ds is not None else ds.subset(np.zeros(len(ds), bool))
        users = np.union1d(ds.user, fit_ds.user)
        d = self.fit_users(fit_ds, users)
        delta = torch.stack([d[u] for u in ds.user])
        return self.pop.predict(ds, delta=delta)
