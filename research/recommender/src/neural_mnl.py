"""Step 6: Neural MNL.

  [z_free (D-1), ls] = MLP([c, e_u])          e_u = user embedding, prior N(0, I / lam)
  w = softmax([0, z_free]),  scale = exp(log_s0 + ls)
  U_ik = scale * w^T x_ik + beta[k]           same choice model and slot term as the MNL baselines

Train users: embeddings + MLP fit jointly (Adam). New user: e starts at 0 (the mean); after each
choice the embedding alone is re-fit (MAP with the same prior), the MLP stays frozen.
"""
from __future__ import annotations

import numpy as np
import torch
from torch import nn

from .dataset import Sessions
from .mnl import DT, fit_lbfgs, full_beta, logits, nll, t


class NeuralMNL:
    name = "neural"

    def __init__(self, emb: int = 8, hidden: int = 32, lam: float = 10.0, epochs: int = 300,
                 lr: float = 1e-2, weight_decay: float = 1e-2, seed: int = 0):
        self.emb, self.hidden, self.lam = emb, hidden, lam
        self.epochs, self.lr, self.wd, self.seed = epochs, lr, weight_decay, seed
        self.max_ls = 1.5                      # user scale within exp(+-1.5) of the population scale

    def _out(self, C, e):
        h = self.net(torch.cat([C, e], -1))
        zf, ls = h[..., :-1], self.max_ls * torch.tanh(h[..., -1] / self.max_ls)   # bounded user scale
        z = torch.cat([torch.zeros_like(zf[..., :1]), zf], -1)
        return torch.softmax(z, -1), torch.exp(self.log_s0 + ls)

    def fit(self, train: Sessions):
        g = torch.Generator().manual_seed(self.seed)
        torch.manual_seed(self.seed)
        K, D, Cd = train.X.shape[1], train.X.shape[2], train.C.shape[1]
        self.net = nn.Sequential(nn.Linear(Cd + self.emb, self.hidden), nn.Tanh(),
                                 nn.Linear(self.hidden, self.hidden), nn.Tanh(),
                                 nn.Linear(self.hidden, D)).to(DT)
        users = np.unique(train.user)
        uix = {u: i for i, u in enumerate(users)}
        E = nn.Parameter(0.01 * torch.randn(len(users), self.emb, dtype=DT, generator=g))
        self.log_s0 = nn.Parameter(torch.zeros((), dtype=DT))
        self.beta = nn.Parameter(torch.zeros(K - 1, dtype=DT))
        X, mask, y, C = t(train.X), torch.as_tensor(train.mask), torch.as_tensor(train.y), t(train.C)
        ui = torch.as_tensor([uix[u] for u in train.user])
        opt = torch.optim.Adam([{"params": self.net.parameters(), "weight_decay": self.wd},
                                {"params": [E, self.log_s0, self.beta], "weight_decay": 0.0}], lr=self.lr)
        S = len(y)
        self.trace = []
        for ep in range(self.epochs):
            opt.zero_grad()
            w, s = self._out(C, E[ui])
            loss = nll(logits(X, mask, w, s, full_beta(self.beta)), y).sum() + 0.5 * self.lam * E.pow(2).sum()
            (loss / S).backward()
            opt.step()
            if ep % 100 == 0 or ep == self.epochs - 1:
                self.trace.append((ep, float(loss.detach()) / S))
        for p in self.net.parameters():
            p.requires_grad_(False)
        self.log_s0.requires_grad_(False)
        self.beta.requires_grad_(False)
        return self

    def fit_users(self, fit_ds: Sessions, users: np.ndarray):
        uix = {u: i for i, u in enumerate(users)}
        e = torch.zeros(len(users), self.emb, dtype=DT, requires_grad=True)
        if len(fit_ds):
            X, mask, y, C = t(fit_ds.X), torch.as_tensor(fit_ds.mask), torch.as_tensor(fit_ds.y), t(fit_ds.C)
            ui = torch.as_tensor([uix[u] for u in fit_ds.user])
            b = full_beta(self.beta)

            def loss():
                w, s = self._out(C, e[ui])
                return nll(logits(X, mask, w, s, b), y).sum() + 0.5 * self.lam * e.pow(2).sum()

            fit_lbfgs([e], loss, max_iter=200)
        return {"users": uix, "e": e.detach()}

    def weights(self, state, users, C, n_samples: int = 0, gen=None):
        ui = torch.as_tensor([state["users"][u] for u in users])
        with torch.no_grad():
            w, s = self._out(t(C), state["e"][ui])
        return w.numpy(), s.numpy(), None

    def predict(self, ds: Sessions, fit_ds: Sessions | None = None, gen=None):
        fit_ds = fit_ds if fit_ds is not None else ds.subset(np.zeros(len(ds), bool))
        st = self.fit_users(fit_ds, np.union1d(ds.user, fit_ds.user))
        ui = torch.as_tensor([st["users"][u] for u in ds.user])
        with torch.no_grad():
            w, s = self._out(t(ds.C), st["e"][ui])
            lg = logits(t(ds.X), torch.as_tensor(ds.mask), w, s, full_beta(self.beta))
        return lg.numpy(), w.numpy()

    def n_params(self):
        return int(sum(p.numel() for p in self.net.parameters()) + 1 + self.beta.numel())
