"""Step 5: Bayesian MNL with an empirical-Bayes population prior and a per-user Laplace posterior.

  z(c)      = [0, z0 + c @ Wc]                (first criterion fixed at 0: softmax is shift-invariant)
  theta_u   = [delta_u (D-1), ls_u (1)]       user offset on z and on log-scale
  w         = softmax(z(c) + [0, delta_u]),  scale = exp(log_s0 + ls_u)
  U_ik      = scale * w^T x_ik + beta[k]
  prior     theta_u ~ N(0, Sigma)             Sigma fit on train users (empirical Bayes, Laplace-EM)
  posterior N(theta_map, H^-1)                Laplace, H = Hessian of the user's negative log posterior
"""
from __future__ import annotations

import numpy as np
import torch

from .dataset import Sessions
from .mnl import DT, fit_lbfgs, full_beta, logits, nll, t


def _tens(ds: Sessions):
    return t(ds.X), torch.as_tensor(ds.mask), torch.as_tensor(ds.y), t(ds.C)


class BayesMNL:
    name = "bayes"

    def __init__(self, n_em: int = 6, n_mc: int = 64):
        self.n_em, self.n_mc = n_em, n_mc

    # ---- model pieces ---------------------------------------------------------------------
    def _w_scale(self, C, theta):
        """C [S,Cd], theta [S,P] (or [S,M,P] for samples) -> w [S,(M),D], scale [S,(M)]."""
        zf = self.z0 + C @ self.Wc                                   # [S, D-1]
        if theta.dim() == 3:
            zf = zf[:, None, :]
        zf = zf + theta[..., :-1]
        z = torch.cat([torch.zeros_like(zf[..., :1]), zf], -1)
        return torch.softmax(z, -1), torch.exp(self.log_s0 + theta[..., -1])

    def _user_nll(self, X, mask, y, C, theta_rows):
        w, s = self._w_scale(C, theta_rows)
        return nll(logits(X, mask, w, s, full_beta(self.beta)), y)

    def _map_and_hessian(self, ds: Sessions, users: np.ndarray, prior_prec, fit_pop: bool = False):
        """MAP theta for every user in `users` (rows with no sessions stay at 0), and the per-user
        Hessian of the negative log posterior. Returns theta [U,P], H [U,P,P]."""
        U, P = len(users), self.P
        theta = torch.zeros(U, P, dtype=DT, requires_grad=True)
        uix = {u: i for i, u in enumerate(users)}
        if len(ds):
            X, mask, y, C = _tens(ds)
            ui = torch.as_tensor([uix[u] for u in ds.user])
            pop = [self.z0, self.Wc, self.log_s0, self.beta] if fit_pop else []
            for p in pop:
                p.requires_grad_(True)

            def loss():
                prior = 0.5 * torch.einsum("up,pq,uq->", theta, prior_prec, theta)
                return self._user_nll(X, mask, y, C, theta[ui]).sum() + prior

            fit_lbfgs([theta] + pop, loss, max_iter=300)
            for p in pop:
                p.requires_grad_(False)
            # per-user Hessian: the loss is separable over users, so d/dtheta of sum_u g[u, j]
            # gives row j of every user's Hessian at once.
            th = theta.detach().clone().requires_grad_(True)
            f = self._user_nll(X, mask, y, C, th[ui]).sum()
            g = torch.autograd.grad(f, th, create_graph=True)[0]
            H = torch.stack([torch.autograd.grad(g[:, j].sum(), th, retain_graph=True)[0] for j in range(P)], 1)
            H = H.detach()
        else:
            H = torch.zeros(U, P, P, dtype=DT)
        H = H + prior_prec
        return theta.detach(), H

    # ---- fit on train users (empirical Bayes) ------------------------------------------------
    def fit(self, train: Sessions):
        K, D, Cd = train.X.shape[1], train.X.shape[2], train.C.shape[1]
        self.P = D
        self.z0 = torch.zeros(D - 1, dtype=DT)
        self.Wc = torch.zeros(Cd, D - 1, dtype=DT)
        self.log_s0 = torch.zeros((), dtype=DT)
        self.beta = torch.zeros(K - 1, dtype=DT)
        self.Sigma = 0.5 * torch.eye(D, dtype=DT)
        users = np.unique(train.user)
        self.em_trace = []
        for _ in range(self.n_em):
            prec = torch.linalg.inv(self.Sigma)
            theta, H = self._map_and_hessian(train, users, prec, fit_pop=True)
            cov = torch.linalg.inv(H)
            Sigma = (theta[:, :, None] * theta[:, None, :] + cov).mean(0)
            self.em_trace.append(Sigma.numpy().round(4).tolist())
            if torch.allclose(Sigma, self.Sigma, atol=1e-3):
                self.Sigma = Sigma
                break
            self.Sigma = Sigma
        self.prec = torch.linalg.inv(self.Sigma)
        return self

    # ---- per-user posterior + prediction -------------------------------------------------------
    def fit_users(self, fit_ds: Sessions, users: np.ndarray):
        theta, H = self._map_and_hessian(fit_ds, users, self.prec)
        cov = torch.linalg.inv(H)
        return {"users": {u: i for i, u in enumerate(users)}, "theta": theta, "cov": cov,
                "chol": torch.linalg.cholesky(cov)}

    def weights(self, state, users, C, n_samples: int = 0, gen=None):
        """Posterior-mean (MAP) w [S,D] and, if n_samples, posterior samples [S,n,D]."""
        ui = torch.as_tensor([state["users"][u] for u in users])
        Ct = t(C)
        th = state["theta"][ui]
        w, s = self._w_scale(Ct, th)
        if not n_samples:
            return w.numpy(), s.numpy(), None
        eps = torch.randn(len(ui), n_samples, self.P, dtype=DT, generator=gen)
        ths = th[:, None, :] + torch.einsum("upq,unq->unp", state["chol"][ui], eps)
        ws, _ = self._w_scale(Ct, ths)
        return w.numpy(), s.numpy(), ws.numpy()

    def predict(self, ds: Sessions, fit_ds: Sessions | None = None, gen=None):
        """Posterior-predictive logits (Monte-Carlo average of choice probabilities) and MAP w."""
        fit_ds = fit_ds if fit_ds is not None else ds.subset(np.zeros(len(ds), bool))
        st = self.fit_users(fit_ds, np.union1d(ds.user, fit_ds.user))
        ui = torch.as_tensor([st["users"][u] for u in ds.user])
        X, mask, _, C = _tens(ds)
        th = st["theta"][ui]
        eps = torch.randn(len(ui), self.n_mc, self.P, dtype=DT, generator=gen)
        ths = th[:, None, :] + torch.einsum("upq,unq->unp", st["chol"][ui], eps)    # [S,M,P]
        ws, ss = self._w_scale(C, ths)                                               # [S,M,D], [S,M]
        u = ss[..., None] * torch.einsum("skd,smd->smk", X, ws) + full_beta(self.beta)
        u = u.masked_fill(~mask[:, None, :], float("-inf"))
        p = torch.softmax(u, -1).mean(1)
        lg = torch.log(p.clamp_min(1e-300)).masked_fill(~mask, float("-inf"))
        w_map, _ = self._w_scale(C, th)
        return lg.numpy(), w_map.numpy()

    def coverage(self, ds: Sessions, fit_ds: Sessions, level: float = 0.9, n: int = 400, gen=None):
        """Share of sessions whose true w (each component) falls inside the posterior interval."""
        st = self.fit_users(fit_ds, np.union1d(ds.user, fit_ds.user))
        _, _, ws = self.weights(st, ds.user, ds.C, n_samples=n, gen=gen)
        lo, hi = np.quantile(ws, [(1 - level) / 2, (1 + level) / 2], axis=1)
        return float(((ds.w_true >= lo) & (ds.w_true <= hi)).all(1).mean())

    def n_params(self):
        return int(self.z0.numel() + self.Wc.numel() + 1 + self.beta.numel() + self.Sigma.numel())
