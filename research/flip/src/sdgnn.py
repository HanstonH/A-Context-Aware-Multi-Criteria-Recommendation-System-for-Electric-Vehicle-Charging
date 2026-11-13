"""SDGNN in plain PyTorch (no graph libraries).

Sample = one timestamp, all N stations: x [B, L, N, F], static [N, Fs], poi [N], target
event [B, N] (0 = no event within K, k = first full at step k), mask [B, N].

  A2Unit      : concat(dynamic_t, static, POI embedding) -> Linear -> d
  per step, L graph layers:
    static    : H_s = ReLU(A_hat H W_s)  (A_hat = sym-normalised Gaussian road kernel + I)
    dynamic   : attention of each station over its top-k road-nearest stations, from the
                current hidden states (q_i . k_j / sqrt(d)), H_d = ReLU(sum_j a_ij V_j W_o)
    fusion    : g = sigmoid(W_g [H, H_s, H_d]);  H = LayerNorm(H + g*H_s + (1-g)*H_d)
  temporal    : GRU shared across stations over the L steps; last hidden state
  hazard head : K sigmoids h_k = P(full at slot k | still free);  P(flip<=k) = 1 - prod(1-h_i)
Variants: full | static | dynamic | nograph (ablations).
"""
from __future__ import annotations

import math

import torch
import torch.nn as nn
import torch.nn.functional as F


def normalized_adjacency(W: torch.Tensor) -> torch.Tensor:
    """Sparse D^-1/2 (W + I) D^-1/2."""
    N = W.shape[0]
    W = W.clone()
    W.fill_diagonal_(0)
    W = W + torch.eye(N)
    d = W.sum(1)
    dinv = d.pow(-0.5)
    A = dinv[:, None] * W * dinv[None, :]
    return A.to_sparse_csr()


class GraphLayer(nn.Module):
    def __init__(self, d: int, variant: str, dropout: float):
        super().__init__()
        self.variant = variant
        self.use_s = variant in ("full", "static")
        self.use_d = variant in ("full", "dynamic")
        if self.use_s:
            self.Ws = nn.Linear(d, d)
        if self.use_d:
            self.q = nn.Linear(d, d)
            self.k = nn.Linear(d, d)
            self.v = nn.Linear(d, d)
            self.o = nn.Linear(d, d)
        if self.use_s and self.use_d:
            self.gate = nn.Linear(3 * d, d)
        self.norm = nn.LayerNorm(d)
        self.drop = nn.Dropout(dropout)
        self.last_attn = None

    def forward(self, H, A, nbr, keep_attn=False):
        # H [M, N, d] with M = B*L
        M, N, d = H.shape
        out = H
        if self.use_s:
            Hs = H.permute(1, 0, 2).reshape(N, M * d)
            Hs = torch.sparse.mm(A, Hs).reshape(N, M, d).permute(1, 0, 2)
            Hs = F.relu(self.Ws(Hs))
        if self.use_d:
            # q_i.(W_k h_j + b_k) = (W_k^T q_i).h_j + const_i (const cancels in softmax) and
            # sum_j a_ij (W_v h_j + b_v) = W_v (sum_j a_ij h_j) + b_v  (sum_j a_ij = 1):
            # mathematically identical to standard attention, but gathers neighbours once.
            q = self.q(H) @ self.k.weight                   # [M, N, d]
            hh = H[:, nbr]                                  # [M, N, k, d]
            score = torch.einsum("mnd,mnkd->mnk", q, hh) / math.sqrt(d)
            a = torch.softmax(score, dim=-1)
            if keep_attn:
                self.last_attn = a.detach()
            Hd = F.relu(self.o(self.v(torch.einsum("mnk,mnkd->mnd", a, hh))))
        if self.use_s and self.use_d:
            g = torch.sigmoid(self.gate(torch.cat([H, Hs, Hd], -1)))
            out = H + self.drop(g * Hs + (1 - g) * Hd)
        elif self.use_s:
            out = H + self.drop(Hs)
        elif self.use_d:
            out = H + self.drop(Hd)
        return self.norm(out)


class SDGNN(nn.Module):
    def __init__(self, f_dyn: int, f_static: int, n_poi: int, d: int = 64, layers: int = 2, K: int = 1,
                 variant: str = "full", dropout: float = 0.1, poi_dim: int = 8):
        super().__init__()
        self.variant = variant
        self.poi_emb = nn.Embedding(n_poi, poi_dim)
        self.a2 = nn.Linear(f_dyn + f_static + poi_dim, d)        # A2Unit projection
        self.layers = nn.ModuleList([GraphLayer(d, variant, dropout) for _ in range(layers)]) \
            if variant != "nograph" else nn.ModuleList()
        self.gru = nn.GRU(d, d, batch_first=True)
        self.head = nn.Linear(d, K)

    def forward(self, x, static, poi, A, nbr, keep_attn=False):
        B, L, N, F_ = x.shape
        s = torch.cat([static, self.poi_emb(poi)], -1)            # [N, Fs+pe]
        s = s.unsqueeze(0).unsqueeze(0).expand(B, L, N, s.shape[-1])
        H = F.relu(self.a2(torch.cat([x, s], -1)))                 # [B, L, N, d]
        d = H.shape[-1]
        H = H.reshape(B * L, N, d)
        for layer in self.layers:
            H = layer(H, A, nbr, keep_attn)
        H = H.reshape(B, L, N, d).permute(0, 2, 1, 3).reshape(B * N, L, d)
        _, h = self.gru(H)
        logits = self.head(h[-1]).reshape(B, N, -1)                # hazard logits [B, N, K]
        return logits


def survival_nll(logits, event, mask, pos_weight: float = 1.0):
    """Masked discrete-time survival NLL. event in 0..K (0 = survived all K slots).
    Equals masked BCE when K = 1. pos_weight multiplies the event term."""
    B, N, K = logits.shape
    log_h = F.logsigmoid(logits)
    log_1mh = F.logsigmoid(-logits)
    ks = torch.arange(1, K + 1, device=logits.device).view(1, 1, K)
    e = event.unsqueeze(-1).long()
    before = (ks < e) | (e == 0)                                   # survived these slots
    at = ks == e
    ll = (log_1mh * before).sum(-1) + pos_weight * (log_h * at).sum(-1)
    m = mask.float()
    return -(ll * m).sum() / m.sum().clamp(min=1)


def flip_prob(logits, steps: int, temperature: float = 1.0):
    h = torch.sigmoid(logits[..., :steps] / temperature)
    return 1 - torch.prod(1 - h, dim=-1)
