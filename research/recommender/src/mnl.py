"""MNL choice likelihood (torch).

U_ik = scale * softmax(z)^T x_ik + beta[k],  beta[last slot] = 0 (identifiability),
z = z0 + c @ Wc (+ user offset).  Loss = -log P(chosen slot).
"""
from __future__ import annotations

import numpy as np
import torch
import torch.nn.functional as F

DT = torch.float64


def t(a, dtype=DT):
    return torch.as_tensor(np.asarray(a), dtype=dtype)


def logits(X, mask, w, scale, beta):
    """X [S,K,D], mask [S,K] bool, w [S,D], scale [S] or scalar, beta [K]."""
    u = torch.as_tensor(scale, dtype=X.dtype).reshape(-1, 1) * torch.einsum("skd,sd->sk", X, w) + beta
    return u.masked_fill(~mask, float("-inf"))


def nll(lg, y):
    """Per-session negative log-likelihood."""
    return F.cross_entropy(lg, y, reduction="none")


def full_beta(beta_free):
    """K-1 free slot effects + fixed 0 for the last slot."""
    return torch.cat([beta_free, beta_free.new_zeros(1)])


def fit_lbfgs(params, closure_loss, max_iter: int = 200):
    opt = torch.optim.LBFGS(params, max_iter=max_iter, line_search_fn="strong_wolfe",
                            tolerance_grad=1e-9, tolerance_change=1e-12)

    def closure():
        opt.zero_grad()
        loss = closure_loss()
        loss.backward()
        return loss

    opt.step(closure)
    with torch.no_grad():
        return float(closure_loss())
