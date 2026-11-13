"""Flip labels: for stations with >=1 free connector at t, did availability reach 0
within the horizon?

Two versions:
  flagged (used downstream): row eligible iff observed, free>0, not OOS, not stale at t.
      Event = first step k in 1..K with FULL (free==0 & charging>0) and not stuck_full.
      Valid iff every step 1..min(event, K) is observed and is neither OOS, stale nor
      stuck_full (otherwise the outcome is unknowable -> excluded, not labelled 0).
  naive   (for comparison): processed-parquet semantics. Eligible iff observed & free>0.
      Event = first step with free==0 for any reason. Valid iff steps 1..K observed.
A label is never built from a missing future step: validity requires the steps exist.
Rows are assigned to a split by t; t + K must stay inside the same split (purge gap).
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from .config import data_dir, done, horizon_steps, load_config, max_steps
from .grid import load_grid


def split_masks(cfg, gi: pd.DatetimeIndex, K: int) -> dict[str, np.ndarray]:
    """Bool [T] per split for prediction times t whose label window stays inside the split."""
    out = {}
    step = pd.Timedelta(minutes=cfg["interval_minutes"])
    for name, (a, b) in cfg["split"].items():
        a, b = pd.Timestamp(a), pd.Timestamp(b)
        out[name] = np.asarray((gi >= a) & (gi + K * step <= b))
    tr, va, te = (gi[out[k]] for k in ("train", "val", "test"))
    assert tr.max() < va.min() and va.max() < te.min(), "splits must be strictly chronological"
    return out


def compute_events(A: dict, K: int, flagged: bool = True):
    """Return (eligible [T,N], event_step [T,N] in 0..K (0 = no event), valid [T,N])."""
    obs, free = A["obs"], A["free"]
    T, N = obs.shape
    if flagged:
        elig = obs & (free > 0) & ~A["oos"] & ~A["stale"]
        hit = A["full"] & ~A["stuck_full"]
        bad = ~obs | A["oos"] | A["stale"] | A["stuck_full"]
    else:
        elig = obs & (free > 0)
        hit = obs & (free == 0)
        bad = ~obs
    event = np.zeros((T, N), np.int8)
    valid = elig.copy()
    alive = np.ones((T, N), bool)          # no event yet
    for k in range(1, K + 1):
        h = np.zeros((T, N), bool)
        b = np.ones((T, N), bool)
        h[:-k] = hit[k:]
        b[:-k] = bad[k:]
        # window step k must exist and be clean while still alive (up to the event)
        valid &= ~(alive & b)
        newly = alive & h & ~b
        event[newly & (event == 0)] = k
        alive &= ~newly
    valid &= elig
    return elig, event, valid


def build_labels(cfg=None) -> pd.DataFrame:
    cfg = cfg or load_config()
    gi, st, A = load_grid(cfg)
    K = max_steps(cfg)
    hs = horizon_steps(cfg)
    sm = split_masks(cfg, gi, K)
    split = np.full(len(gi), "", dtype=object)
    for k, m in sm.items():
        split[m] = k
    elig, event, valid = compute_events(A, K, flagged=True)
    _, event_n, valid_n = compute_events(A, K, flagged=False)
    ti, ni = np.where(valid & (split != "")[:, None])
    df = pd.DataFrame({
        "t_idx": ti.astype(np.int32), "n_idx": ni.astype(np.int32),
        "ts": gi[ti], "StationID": st.StationID.values[ni], "split": split[ti],
        "event_step": event[ti, ni],
    })
    for h, s in hs.items():
        df[f"flip_{h}"] = ((df.event_step >= 1) & (df.event_step <= s)).astype(np.int8)
    out = data_dir(cfg) / "labels.parquet"
    df.to_parquet(out, index=False)
    # summary with and without flags
    rows = []
    for name, (ev, va) in {"flagged": (event, valid), "naive_unflagged": (event_n, valid_n)}.items():
        for sp, m in sm.items():
            vv = va & m[:, None]
            for h, s in hs.items():
                y = (ev[vv] >= 1) & (ev[vv] <= s)
                rows.append(dict(version=name, split=sp, horizon_min=h, rows=int(vv.sum()),
                                 positives=int(y.sum()), pos_rate=float(y.mean()) if vv.any() else np.nan))
    summ = pd.DataFrame(rows)
    done(f"labels saved -> {out} ({len(df):,} valid rows, K={K})")
    return df, summ


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    _, s = build_labels()
    print(s.to_string())
