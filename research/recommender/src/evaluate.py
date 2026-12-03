"""Rolling offline evaluation: fit on each user's first n sessions, predict sessions n..n+window-1."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .dataset import Sessions
from .metrics import _logp, all_metrics


def rolling(model, ds: Sessions, ns, window: int, per_session: bool = False, **kw):
    """Aggregated metrics per n; with per_session=True also a per-session frame for bootstrap."""
    rows, sess_rows = [], []
    for n in ns:
        fit = ds.subset(ds.rank < n)
        ev = ds.subset((ds.rank >= n) & (ds.rank < n + window))
        if not len(ev):
            continue
        lg, w = model.predict(ev, fit_ds=fit, **kw)
        m = all_metrics(lg, ev.y, ev.X, ev.mask, w, ev.w_true)
        rows.append({"model": model.name, "n": n, "sessions": len(ev), **m})
        if per_session:
            sess_rows.append(pd.DataFrame({
                "model": model.name, "n": n, "user": ev.user,
                "hit1": lg.argmax(1) == ev.y,
                "logloss": -_logp(lg)[np.arange(len(ev)), ev.y],
                "w_l1": np.abs(w - ev.w_true).sum(1)}))
    agg = pd.DataFrame(rows)
    return (agg, pd.concat(sess_rows, ignore_index=True)) if per_session else agg
