"""Load the Paris Belib' V1 release (Zenodo 10.5281/zenodo.8280566) into the same [T, N]
array layout the Taiwan flip pipeline uses, plus hourly per-arc traffic and METAR weather.

Status mapping (3 plugs per station):
  free     = Available
  charging = Charging + Passive      (a plug with a car connected, finished or not, is not free)
  fault    = Other                   (reserved / offline / out of order, lumped by the source)
  full     = Available == 0 and Charging + Passive > 0     (real congestion)
  oos      = Other == 3                                     (whole station out)
  stuck_full = a FULL run longer than 24 h (same rule as Taiwan: not a plausible session)
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadr

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "data" / "V1"
CACHE = ROOT / "data" / "cache"
STEP = pd.Timedelta(minutes=15)

SPLITS = {
    "train": ("2020-07-03 00:00", "2020-12-31 23:45"),
    "val": ("2021-01-01 00:00", "2021-01-24 23:45"),
    "test": ("2021-01-25 00:00", "2021-02-18 23:45"),
}


def _rds(rel: str) -> pd.DataFrame:
    return next(iter(pyreadr.read_r(str(RAW / rel)).values()))


def _stuck(full: np.ndarray, max_steps: int) -> np.ndarray:
    """Mark every step of a consecutive FULL run longer than max_steps (per column)."""
    T, N = full.shape
    out = np.zeros_like(full)
    for n in range(N):
        f = full[:, n]
        t = 0
        while t < T:
            if f[t]:
                s = t
                while t < T and f[t]:
                    t += 1
                if t - s > max_steps:
                    out[s:t, n] = True
            else:
                t += 1
    return out


@lru_cache(maxsize=1)
def load_grid():
    o = _rds("occupancy/train.rds")
    o["date"] = pd.to_datetime(o["date"])
    gi = pd.date_range(o.date.min(), o.date.max(), freq="15min")
    st = (o.groupby("Station").agg(lat=("Latitude", "mean"), lon=("Longitude", "mean"),
                                   area=("area", "first"), postcode=("Postcode", "first"))
          .reset_index().rename(columns={"Station": "StationID"}))
    st["spaces"], st["cost"], st["parking_cost"] = 3.0, 0.0, 0.0
    st["city"] = st["area"]
    T, N = len(gi), len(st)
    ti = gi.get_indexer(o.date)
    ni = pd.Index(st.StationID).get_indexer(o.Station)
    def mat(col, fill=0):
        a = np.full((T, N), fill, np.int16)
        a[ti, ni] = o[col].values
        return a
    obs = np.zeros((T, N), bool)
    obs[ti, ni] = True
    avail, chg, pas, oth = mat("Available"), mat("Charging"), mat("Passive"), mat("Other")
    full = obs & (avail == 0) & ((chg + pas) > 0)
    A = {
        "obs": obs, "free": avail, "charging": chg + pas, "passive": pas, "fault": oth,
        "offline": np.zeros((T, N), np.int16), "total": np.where(obs, 3, 0).astype(np.int16),
        "full": full, "oos": obs & (oth == 3), "stale": np.zeros((T, N), bool),
        "stuck_full": _stuck(full, 24 * 4), "age_h": np.zeros((T, N), np.float32),
    }
    return gi, st, A


def split_masks(gi: pd.DatetimeIndex, K: int) -> dict[str, np.ndarray]:
    out = {}
    for k, (a, b) in SPLITS.items():
        out[k] = np.asarray((gi >= pd.Timestamp(a)) & (gi + K * STEP <= pd.Timestamp(b)))
    return out


@lru_cache(maxsize=1)
def load_traffic():
    """Hourly per-arc flow q (veh/h) and loop occupancy k (%) as [H, A] matrices.
    t_1h is the END of the counting hour, so the value stamped H covers (H-1h, H]."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / "traffic_v1.parquet"
    if f.exists():
        t = pd.read_parquet(f)
    else:
        t = pd.concat([_rds("traffic/trafic_train.rds"), _rds("traffic/trafic_test.rds")])
        t["t_1h"] = pd.to_datetime(t.t_1h.astype(str))
        t = t.drop_duplicates(["iu_ac", "t_1h"])
        t.to_parquet(f)
    arcs = t.groupby("iu_ac")[["Latitude", "Longitude"]].first().reset_index()
    hours = pd.DatetimeIndex(sorted(t.t_1h.unique()))
    hi = hours.get_indexer(t.t_1h)
    ai = pd.Index(arcs.iu_ac).get_indexer(t.iu_ac)
    Q = np.full((len(hours), len(arcs)), np.nan, np.float32)
    Kk = Q.copy()
    E = Q.copy()
    Q[hi, ai] = t.q.values
    Kk[hi, ai] = t.k.values
    e = t.etat_trafic.values.astype(np.float32)
    e[e == 0] = np.nan                                  # 0 = unknown state
    E[hi, ai] = e
    return hours, arcs, Q, Kk, E


@lru_cache(maxsize=1)
def load_weather():
    w = pd.concat([_rds("weather/meteo_train.rds"), _rds("weather/meteo_test.rds")])
    w["valid"] = pd.to_datetime(w["valid"])
    return (w.groupby("valid")[["tmpf", "relh", "sknt", "vsby"]].mean().sort_index())
