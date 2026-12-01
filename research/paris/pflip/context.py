"""Causal traffic and weather features on the [T, N] grid.

Traffic (causal): at grid time t only hourly values whose counting hour has ENDED by t are
used, i.e. t_1h <= t. Per station, arcs within radius_km (at most max_arcs nearest) are averaged.
Anomalies are relative to an arc x (weekday/weekend) x hour profile fitted on the TRAIN period only.

Leaky diagnostic: reproduces the original release's join (single nearest arc, joined on
t == t_1h and linearly interpolated between hour stamps). Between stamps it mixes in the next
stamp, i.e. traffic from up to 45 min in the future. Reported only to show the effect of the leak.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .prep import SPLITS, load_traffic, load_weather


def _hav_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def _arc_dist(st):
    hours, arcs, *_ = load_traffic()
    return _hav_km(st.lat.values[:, None], st.lon.values[:, None],
                   arcs.Latitude.values[None, :], arcs.Longitude.values[None, :])


def _profile(hours, M):
    """Mean per (arc, weekend, hour) over train hours -> [H, A] expected values."""
    tr_end = pd.Timestamp(SPLITS["train"][1])
    key = (hours.dayofweek >= 5).astype(int) * 24 + hours.hour
    prof = np.full((48, M.shape[1]), np.nan, np.float32)
    trm = np.asarray(hours <= tr_end)
    for k in range(48):
        sel = trm & (key == k)
        if sel.any():
            with np.errstate(all="ignore"):
                prof[k] = np.nanmean(M[sel], axis=0)
    return prof[key]


def traffic_features(gi: pd.DatetimeIndex, st: pd.DataFrame, radius_km: float, max_arcs: int = 8):
    hours, arcs, Q, K, E = load_traffic()
    D = _arc_dist(st)
    order = np.argsort(D, axis=1)[:, :max_arcs]
    dsel = np.take_along_axis(D, order, axis=1)
    use = dsel <= radius_km                                              # [N, max_arcs]
    # last completed hour at t: stamp = floor(t to hour) (covers the hour that ended at that stamp)
    hidx = hours.get_indexer(gi.floor("h"))
    ok = hidx >= 0
    hprev = hours.get_indexer(gi.floor("h") - pd.Timedelta(hours=1))
    pq, pk = _profile(hours, Q), _profile(hours, K)
    out = {}
    T, N = len(gi), len(st)

    def agg(M, h):
        hh = np.where(h >= 0, h, 0)
        v = M[:, order][hh].astype(np.float32)                           # [T, N, max_arcs]
        v[h < 0] = np.nan
        v[:, ~use] = np.nan
        with np.errstate(all="ignore"):
            return np.nanmean(v, axis=2), v

    q, qv = agg(Q, hidx)
    k, kv = agg(K, hidx)
    q1, _ = agg(Q, hprev)
    k1, _ = agg(K, hprev)
    qa, _ = agg(Q - pq, hidx)
    ka, _ = agg(K - pk, hidx)
    e, ev = agg(E, hidx)
    with np.errstate(all="ignore"):
        out["tr_q"] = q
        out["tr_k"] = k
        out["tr_k_max"] = np.nanmax(kv, axis=2)
        out["tr_q_d1h"] = q - q1
        out["tr_k_d1h"] = k - k1
        out["tr_q_anom"] = qa
        out["tr_k_anom"] = ka
        out["tr_state"] = e
        out["tr_frac_sat"] = np.nanmean(np.where(np.isnan(ev), np.nan, (ev >= 3).astype(np.float32)), axis=2)
        out["tr_n_arcs"] = np.sum(~np.isnan(qv), axis=2).astype(np.float32)
    return {kk: v.astype(np.float32) for kk, v in out.items()}


def traffic_leaky(gi: pd.DatetimeIndex, st: pd.DataFrame):
    """Original-release style: nearest arc, linear interpolation between hourly stamps."""
    hours, arcs, Q, K, E = load_traffic()
    nn = np.argmin(_arc_dist(st), axis=1)
    out = {}
    for name, M in (("lk_q", Q), ("lk_k", K)):
        s = pd.DataFrame(M[:, nn], index=hours)
        s = s.reindex(s.index.union(gi)).interpolate(limit_area="inside").reindex(gi)
        out[name] = s.values.astype(np.float32)
    return out


def weather_features(gi: pd.DatetimeIndex, N: int, lag_min: int = 30):
    """METAR (Le Bourget, half-hourly): last report valid at or before t - lag."""
    w = load_weather()
    w = w.reindex(w.index.union(gi - pd.Timedelta(minutes=lag_min))).ffill()
    w = w.reindex(gi - pd.Timedelta(minutes=lag_min))
    return {f"wx_{c}": np.repeat(w[c].values.astype(np.float32)[:, None], N, axis=1) for c in w.columns}
