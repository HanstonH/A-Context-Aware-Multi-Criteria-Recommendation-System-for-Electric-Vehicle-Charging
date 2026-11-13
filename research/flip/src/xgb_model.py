"""XGBoost flip classifier: tuning lookback / neighbour count on validation, final fit."""
from __future__ import annotations

import itertools
import time

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import log_loss

from .features import tabular


def _device() -> str:
    try:
        xgb.XGBClassifier(n_estimators=1, device="cuda", tree_method="hist").fit(
            np.random.rand(64, 3), np.r_[np.zeros(32), np.ones(32)])
        return "cuda"
    except Exception:
        return "cpu"


def make_model(params: dict, seed: int, device: str, lr: float | None = None):
    p = dict(params)
    esr = p.pop("early_stopping_rounds")
    if lr is not None:
        p["learning_rate"] = lr
    return xgb.XGBClassifier(objective="binary:logistic", eval_metric="logloss", random_state=seed,
                             device=device, early_stopping_rounds=esr, n_jobs=16, **p)


def tune(lab, D, C, st, ycol, cfg, device, static_extra=None, dyn_extra=None):
    xc = cfg["xgb"]
    tr = lab[lab.split == "train"]
    va = lab[lab.split == "val"]
    tr_s = tr.sample(frac=xc["tune_row_fraction"], random_state=cfg["seed"])
    rows = []
    for L, k in itertools.product(xc["lookback_grid"], xc["neighbor_k_grid"]):
        t0 = time.time()
        Xtr = tabular(tr_s, D, C, st, L, k, static_extra, dyn_extra)
        Xva = tabular(va, D, C, st, L, k, static_extra, dyn_extra)
        m = make_model(xc["params"], cfg["seed"], device, lr=0.1)
        m.fit(Xtr, tr_s[ycol], eval_set=[(Xva, va[ycol])], verbose=False)
        p = m.predict_proba(Xva)[:, 1]
        rows.append(dict(lookback=L, k=k, val_logloss=log_loss(va[ycol], p), val_brier=np.mean((p - va[ycol]) ** 2),
                         best_iter=m.best_iteration, secs=round(time.time() - t0, 1)))
        print(f"   xgb tune L={L} k={k}: val_logloss={rows[-1]['val_logloss']:.6f} "
              f"brier={rows[-1]['val_brier']:.7f} it={m.best_iteration} ({rows[-1]['secs']}s)", flush=True)
    r = pd.DataFrame(rows).sort_values("val_logloss")
    return r.iloc[0].to_dict(), r


def fit_final(lab, D, C, st, ycol, cfg, device, L, k, static_extra=None, dyn_extra=None):
    tr = lab[lab.split == "train"]
    va = lab[lab.split == "val"]
    Xtr = tabular(tr, D, C, st, L, k, static_extra, dyn_extra)
    Xva = tabular(va, D, C, st, L, k, static_extra, dyn_extra)
    m = make_model(cfg["xgb"]["params"], cfg["seed"], device)
    m.fit(Xtr, tr[ycol], eval_set=[(Xva, va[ycol])], verbose=False)
    return m


def predict(m, lab, D, C, st, L, k, static_extra=None, dyn_extra=None):
    X = tabular(lab, D, C, st, L, k, static_extra, dyn_extra)
    return m.predict_proba(X)[:, 1], X.columns.tolist()
