"""Rolling offline evaluation: fit on each user's first n sessions, predict sessions n..n+window-1."""
from __future__ import annotations

import pandas as pd

from .dataset import Sessions
from .metrics import all_metrics


def rolling(model, ds: Sessions, ns, window: int) -> pd.DataFrame:
    rows = []
    for n in ns:
        fit = ds.subset(ds.rank < n)
        ev = ds.subset((ds.rank >= n) & (ds.rank < n + window))
        if not len(ev):
            continue
        lg, w = model.predict(ev, fit_ds=fit)
        m = all_metrics(lg, ev.y, ev.X, ev.mask, w, ev.w_true)
        rows.append({"model": model.name, "n": n, "sessions": len(ev), **m})
    return pd.DataFrame(rows)
