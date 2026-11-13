"""Regular time grid [T, N] built from the long panel, plus out-of-service flags.

State per (t, n):
  free     = #connectors with ConnectorStatus 1
  charging = #connectors with ConnectorStatus 2
  fault    = #status 3, offline = #status 0
  FULL     = observed & free == 0 & charging > 0
  OOS      = observed & free == 0 & charging == 0  (every connector fault/offline)
Flags (never delete rows):
  oos         : as above (status-based, causal)
  stale       : LastUpdateTime older than flags.stale_feed_hours (causal)
  stuck_full  : FULL step belonging to a run of consecutive FULL steps longer than
                flags.stuck_full_hours (hindsight; used only for label cleaning)
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from .config import data_dir, done, load_config, path

ARRAYS = ["obs", "free", "charging", "fault", "offline", "total", "age_h", "oos", "stale", "stuck_full", "full"]


def grid_index(cfg) -> pd.DatetimeIndex:
    return pd.date_range(cfg["grid_start"], cfg["grid_end"], freq=f"{cfg['interval_minutes']}min")


def station_table(cfg, panel: pd.DataFrame) -> pd.DataFrame:
    static = pd.read_parquet(path(cfg, "static_master"))
    ids = pd.Series(sorted(panel.StationID.unique()), name="StationID")
    st = ids.to_frame().merge(static[["StationID", "station_name", "lat", "lon", "spaces",
                                      "charging_points", "cost", "parking_cost", "city"]],
                              on="StationID", how="left")
    city_live = panel.groupby("StationID").city.first()
    st["city"] = st["city"].fillna(st.StationID.map(city_live))
    st["has_coords"] = st.lat.notna() & st.lon.notna()
    return st


def _runs_longer_than(mask: np.ndarray, min_len: int) -> np.ndarray:
    """mask [T, N] bool -> bool marking cells inside runs (along T) longer than min_len."""
    T, N = mask.shape
    out = np.zeros_like(mask)
    m = np.vstack([np.zeros((1, N), bool), mask, np.zeros((1, N), bool)]).astype(np.int8)
    d = np.diff(m, axis=0)
    for n in range(N):
        starts = np.where(d[:, n] == 1)[0]
        ends = np.where(d[:, n] == -1)[0]
        for s, e in zip(starts, ends):
            if e - s > min_len:
                out[s:e, n] = True
    return out


def build_grid(cfg=None, stuck_full_hours: float | None = None, stale_feed_hours: float | None = None):
    cfg = cfg or load_config()
    stuck_full_hours = stuck_full_hours or cfg["flags"]["stuck_full_hours"]
    stale_feed_hours = stale_feed_hours or cfg["flags"]["stale_feed_hours"]
    assert stuck_full_hours and stale_feed_hours, "flag thresholds must be set (phase-1 audit)"
    panel = pd.read_parquet(data_dir(cfg) / "panel_long.parquet")
    st = station_table(cfg, panel)
    st = st[st.has_coords].reset_index(drop=True)
    gi = grid_index(cfg)
    T, N = len(gi), len(st)
    p = panel[panel.StationID.isin(st.StationID) & panel.ts.isin(gi)]
    ti = gi.get_indexer(p.ts)
    ni = pd.Index(st.StationID).get_indexer(p.StationID)
    assert (ti >= 0).all() and (ni >= 0).all()
    A = {}
    A["obs"] = np.zeros((T, N), bool)
    A["obs"][ti, ni] = True
    for name, col in [("free", "n_s1"), ("charging", "n_s2"), ("fault", "n_s3"), ("offline", "n_s0"),
                      ("total", "n_total")]:
        a = np.zeros((T, N), np.int16)
        a[ti, ni] = p[col].values
        A[name] = a
    tmin = ((p.ts - pd.Timedelta(hours=8)) - pd.Timestamp("1970-01-01")) / pd.Timedelta(minutes=1)
    age = np.full((T, N), np.nan, np.float32)
    age[ti, ni] = ((tmin - p.lut_max_min) / 60).values
    A["age_h"] = age
    obs = A["obs"]
    A["full"] = obs & (A["free"] == 0) & (A["charging"] > 0)
    A["oos"] = obs & (A["free"] == 0) & (A["charging"] == 0)
    A["stale"] = obs & (np.nan_to_num(age, nan=0.0) > stale_feed_hours)
    steps = int(round(stuck_full_hours * 60 / cfg["interval_minutes"]))
    A["stuck_full"] = _runs_longer_than(A["full"], steps)
    out = data_dir(cfg) / "grid.npz"
    np.savez_compressed(out, ts=gi.values.astype("datetime64[m]").astype(np.int64), **A)
    st.to_parquet(data_dir(cfg) / "stations.parquet", index=False)
    done(f"grid built: T={T} steps x N={N} stations ({gi[0]} -> {gi[-1]}), observed {obs.mean():.3f}")
    return gi, st, A


def load_grid(cfg):
    z = np.load(data_dir(cfg) / "grid.npz")
    gi = pd.DatetimeIndex(z["ts"].astype("datetime64[m]"))
    A = {k: z[k] for k in ARRAYS}
    st = pd.read_parquet(data_dir(cfg) / "stations.parquet")
    return gi, st, A


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    build_grid()
