"""Station table for the recommender: location, plugs + power class, price, parking,
and historical P(free) per station x day-type x hour.

Station universe = the 2,837 flip stations (they have coordinates and availability history).
"""
from __future__ import annotations

import glob
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from .config import path

RATE_FREE, RATE_PER_KWH = 1, 2


def _latest_jsons(root: Path) -> list[Path]:
    out = []
    for city in sorted(p for p in root.iterdir() if p.is_dir()):
        files = sorted(city.glob("*.json"))
        if files:
            out.append(files[-1])
    return out


def _load(p: Path):
    with p.open(encoding="utf-8") as f:
        return json.load(f)


def connectors(cfg) -> pd.DataFrame:
    """One row per (station, connector type, power class) with quantity."""
    rows = []
    for p in _latest_jsons(path(cfg, "station_json")):
        for s in _load(p).get("Stations", []):
            for c in s.get("Connectors") or []:
                rows.append((s["StationID"], c.get("Type"), c.get("Power"), c.get("Quantity") or 1))
    df = pd.DataFrame(rows, columns=["StationID", "ctype", "power", "qty"])
    return df.groupby(["StationID", "ctype", "power"], as_index=False).qty.sum()


def prices(cfg) -> pd.DataFrame:
    """Median NT$/kWh per station from per-kWh and free rates (same rule as AI/Algorithm/logic.py).
    Time-based rates are not converted (units unclear in TDX); those stations get a fill value."""
    vals = defaultdict(list)
    for p in _latest_jsons(path(cfg, "rate_json")):
        for r in _load(p).get("ChargingRates", []):
            for x in r.get("Rates") or []:
                if x.get("RateType") == RATE_FREE:
                    vals[r["StationID"]].append(0.0)
                elif x.get("RateType") == RATE_PER_KWH and x.get("RatePrice") is not None:
                    vals[r["StationID"]].append(float(x["RatePrice"]))
    return pd.DataFrame([(k, float(np.median(v))) for k, v in vals.items()],
                        columns=["StationID", "price_kwh"])


def p_free_table(cfg, n_stations: int) -> np.ndarray:
    """P(at least one free connector) [N, 2 (weekday/weekend), 24 hours], fit on the flip
    train window only. Hierarchical shrinkage: global -> station -> station x daytype x hour."""
    g = np.load(path(cfg, "flip_data") / "grid.npz")
    ts = pd.DatetimeIndex(g["ts"].astype("datetime64[m]"))   # stored as minutes since epoch
    lo, hi = (pd.Timestamp(t) for t in cfg["availability"]["fit_window"])
    keep = (ts >= lo) & (ts <= hi)
    ts = ts[keep]
    ok = g["obs"][keep] & ~g["oos"][keep] & ~g["stale"][keep]          # [T, N]
    free = (g["free"][keep] > 0) & ok
    assert ok.shape[1] == n_stations
    m = float(cfg["availability"]["prior_strength"])
    p_glob = free.sum() / ok.sum()
    p_st = (free.sum(0) + m * p_glob) / (ok.sum(0) + m)                 # [N]
    d = (ts.dayofweek >= 5).astype(int)
    h = ts.hour
    out = np.empty((n_stations, 2, 24))
    for di in (0, 1):
        for hi_ in range(24):
            sel = (d == di) & (h == hi_)
            out[:, di, hi_] = (free[sel].sum(0) + m * p_st) / (ok[sel].sum(0) + m)
    return out


def build_stations(cfg) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    fd = path(cfg, "flip_data")
    st = pd.read_parquet(fd / "stations.parquet")[["StationID", "lat", "lon", "city", "parking_cost"]]
    busy = pd.read_parquet(fd / "station_busy.parquet")
    assert (busy.StationID.values == st.StationID.values).all() and (busy.n_idx.values == np.arange(len(st))).all(), \
        "stations.parquet order must match the grid columns"
    st = st.reset_index(drop=True)
    st["idx"] = np.arange(len(st))

    pr = prices(cfg)
    st = st.merge(pr, on="StationID", how="left")
    con = connectors(cfg)
    con = con[con.StationID.isin(st.StationID)]
    has_dc = con[con.power == 2].StationID.unique()
    st["has_dc"] = st.StationID.isin(has_dc)
    st["price_known"] = st.price_kwh.notna()
    for flag in (False, True):          # fill unknown price with the median of known AC-only / DC stations
        sel = st.has_dc == flag
        st.loc[sel & ~st.price_known, "price_kwh"] = st.loc[sel & st.price_known, "price_kwh"].median()

    cap = cfg["trip"]["parking_max_per_h"]
    park = st.parking_cost.where(st.parking_cost <= cap)
    st["parking_known"] = park.notna()
    st["parking_per_h"] = park.fillna(park.median())
    st = st.drop(columns="parking_cost").sort_values("idx").reset_index(drop=True)

    pf = p_free_table(cfg, len(st))
    return st, con, pf
