"""Causal feature arrays on the [T, N] grid. Every feature at t uses data at <= t only.

Missing steps: values are NaN in lag features; 'last known' (forward-filled) state is
used where a running quantity is needed (time since change). Nothing is back-filled.
"""
from __future__ import annotations

import holidays
import numpy as np
import pandas as pd

from .geo import haversine_matrix


def _ffill(a: np.ndarray, obs: np.ndarray) -> np.ndarray:
    out = a.astype(np.float32).copy()
    out[~obs] = np.nan
    df = pd.DataFrame(out)
    return df.ffill().values.astype(np.float32)


def dynamic_arrays(A: dict) -> dict[str, np.ndarray]:
    obs = A["obs"]
    tot = np.maximum(A["total"].astype(np.float32), 1)
    D = {}
    free = np.where(obs, A["free"], np.nan).astype(np.float32)
    D["free"] = free
    D["free_ratio"] = free / tot
    D["charging_ratio"] = np.where(obs, A["charging"] / tot, np.nan).astype(np.float32)
    D["broken_ratio"] = np.where(obs, (A["fault"] + A["offline"]) / tot, np.nan).astype(np.float32)
    D["total"] = np.where(obs, A["total"], np.nan).astype(np.float32)
    D["oos"] = np.where(obs, A["oos"], np.nan).astype(np.float32)
    D["full"] = np.where(obs, A["full"], np.nan).astype(np.float32)
    D["observed"] = obs.astype(np.float32)
    D["age_h_log"] = np.where(obs, np.log1p(np.clip(np.nan_to_num(A["age_h"]), 0, None)), np.nan).astype(np.float32)
    # time since last change of free count and since last FULL, in steps (causal)
    ff = _ffill(A["free"], obs)
    T, N = ff.shape
    tsc = np.zeros((T, N), np.float32)
    tsf = np.full((T, N), np.nan, np.float32)
    last_full = np.full(N, -10 ** 6)
    for t in range(T):
        if t > 0:
            chg = (ff[t] != ff[t - 1]) & ~np.isnan(ff[t - 1])
            tsc[t] = np.where(chg, 0, tsc[t - 1] + 1)
        f = A["full"][t]
        last_full = np.where(f, t, last_full)
        tsf[t] = t - last_full
    cap = 96 * 7
    D["time_since_change"] = np.minimum(tsc, cap)
    D["time_since_full"] = np.minimum(tsf, cap)
    return D


def calendar_arrays(gi: pd.DatetimeIndex) -> dict[str, np.ndarray]:
    years = sorted(set(gi.year))
    tw = holidays.TW(years=years)
    hol = np.array([d in tw for d in gi.date], dtype=np.float32)
    tod = (gi.hour * 60 + gi.minute).values / 1440.0
    dow = gi.dayofweek.values
    return {
        "tod_sin": np.sin(2 * np.pi * tod).astype(np.float32),
        "tod_cos": np.cos(2 * np.pi * tod).astype(np.float32),
        "dow_sin": np.sin(2 * np.pi * dow / 7).astype(np.float32),
        "dow_cos": np.cos(2 * np.pi * dow / 7).astype(np.float32),
        "weekend": (dow >= 5).astype(np.float32),
        "holiday": hol,
        "hour": gi.hour.values.astype(np.float32),
        "dow": dow.astype(np.float32),
    }


def knn_haversine(st: pd.DataFrame, k: int) -> tuple[np.ndarray, np.ndarray]:
    D = haversine_matrix(st.lat.values, st.lon.values, st.lat.values, st.lon.values)
    np.fill_diagonal(D, np.inf)
    idx = np.argsort(D, axis=1)[:, :k]
    return idx, np.take_along_axis(D, idx, axis=1)


def tabular(lab: pd.DataFrame, D: dict, C: dict, st: pd.DataFrame, lookback: int, k: int,
            static_extra: pd.DataFrame | None = None, dyn_extra: dict | None = None) -> pd.DataFrame:
    """Feature table for the label rows (t_idx, n_idx)."""
    ti = lab.t_idx.values
    ni = lab.n_idx.values
    X = {}
    for name in ["free", "free_ratio", "charging_ratio", "broken_ratio", "total", "age_h_log",
                 "time_since_change", "time_since_full"]:
        X[name] = D[name][ti, ni]
    fr = D["free"]
    for l in range(1, lookback + 1):
        tl = np.maximum(ti - l, 0)
        v = fr[tl, ni].copy()
        v[ti - l < 0] = np.nan
        X[f"free_lag{l}"] = v
        X[f"full_lag{l}"] = np.where(ti - l >= 0, D["full"][tl, ni], np.nan)
    X["delta1"] = X["free"] - X["free_lag1"]
    X[f"delta{lookback}"] = X["free"] - X[f"free_lag{lookback}"]
    lags = np.column_stack([X[f"free_lag{l}"] for l in range(1, lookback + 1)] + [X["free"]])
    with np.errstate(all="ignore"):
        X["win_min_free"] = np.nanmin(lags, axis=1)
        X["win_n_changes"] = np.nansum(np.abs(np.diff(lags, axis=1)) > 0, axis=1).astype(np.float32)
        X["win_frac_full"] = np.nanmean(np.column_stack([X[f"full_lag{l}"] for l in range(1, lookback + 1)]), axis=1)
    for name in ["tod_sin", "tod_cos", "dow_sin", "dow_cos", "weekend", "holiday", "hour", "dow"]:
        X[name] = C[name][ti]
    X["spaces"] = st.spaces.values[ni]
    X["cost"] = st.cost.values[ni]
    X["parking_cost"] = st.parking_cost.values[ni]
    X["city_code"] = pd.Categorical(st.city).codes[ni].astype(np.float32)
    if k > 0:
        nb, nbd = knn_haversine(st, k)
        nbi = nb[ni]                                  # [R, k]
        fr_nb = D["free_ratio"][ti[:, None], nbi]
        full_nb = D["full"][ti[:, None], nbi]
        f1 = D["free"][np.maximum(ti - 1, 0)[:, None], nbi]
        d1 = D["free"][ti[:, None], nbi] - f1
        with np.errstate(all="ignore"):
            X["nb_mean_free_ratio"] = np.nanmean(fr_nb, axis=1)
            X["nb_min_free_ratio"] = np.nanmin(fr_nb, axis=1)
            X["nb_frac_full"] = np.nanmean(full_nb, axis=1)
            X["nb_mean_delta1"] = np.nanmean(d1, axis=1)
            X["nb1_free_ratio"] = fr_nb[:, 0]
            X["nb1_dist_km"] = nbd[ni, 0]
            X["nb_mean_dist_km"] = nbd[ni].mean(axis=1)
    if static_extra is not None:
        se = static_extra.set_index("StationID").reindex(st.StationID)
        for c in se.columns:
            X[c] = se[c].values[ni].astype(np.float32)
    if dyn_extra:
        for name, arr in dyn_extra.items():
            X[name] = arr[ti, ni]
    return pd.DataFrame(X).astype(np.float32)
