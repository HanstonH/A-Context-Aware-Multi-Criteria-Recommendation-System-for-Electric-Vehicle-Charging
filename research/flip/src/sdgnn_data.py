"""Tensors for SDGNN: dynamic features [T, N, F] (normalised on TRAIN only), static
features, POI index, survival targets and per-split loss masks."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import torch

from .config import data_dir, max_steps
from .features import calendar_arrays, dynamic_arrays
from .grid import load_grid
from .osm import CATS8, CATS9

DYN = ["free_ratio", "charging_ratio", "broken_ratio", "free", "observed", "full", "oos",
       "tsc_log", "tsf_log", "age_h_log", "delta1",
       "tod_sin", "tod_cos", "dow_sin", "dow_cos", "weekend", "holiday"]
WEATHER = ["temp", "rain_log", "temp_missing", "rain_missing"]


@dataclass
class Bundle:
    gi: pd.DatetimeIndex
    st: pd.DataFrame
    X: torch.Tensor          # [T, N, F]
    static: torch.Tensor     # [N, Fs]
    poi: torch.Tensor        # [N] long
    n_poi: int
    event: torch.Tensor      # [T, N] int8
    mask: dict               # split -> [T, N] bool
    W: np.ndarray            # [N, N] kernel
    nbr_order: np.ndarray    # [N, 64]
    feat_names: list
    norm: dict


def build(cfg, poi_variant: str = "poi8", use_weather: bool = True) -> Bundle:
    gi, st, A = load_grid(cfg)
    T, N = A["obs"].shape
    D = dynamic_arrays(A)
    C = calendar_arrays(gi)
    feats = {
        "free_ratio": D["free_ratio"], "charging_ratio": D["charging_ratio"], "broken_ratio": D["broken_ratio"],
        "free": D["free"], "observed": D["observed"], "full": D["full"], "oos": D["oos"],
        "tsc_log": np.log1p(D["time_since_change"]), "tsf_log": np.log1p(D["time_since_full"]),
        "age_h_log": D["age_h_log"],
    }
    prev = np.vstack([np.full((1, N), np.nan, np.float32), D["free"][:-1]])
    feats["delta1"] = np.clip(D["free"] - prev, -5, 5)
    for c in ["tod_sin", "tod_cos", "dow_sin", "dow_cos", "weekend", "holiday"]:
        feats[c] = np.broadcast_to(C[c][:, None], (T, N))
    names = list(DYN)
    wpath = data_dir(cfg) / "weather_grid.npz"
    if use_weather and wpath.exists():
        w = np.load(wpath)
        feats["temp"] = w["temp"]
        feats["rain_log"] = np.log1p(np.clip(w["rain"], 0, None))
        feats["temp_missing"] = (~np.isfinite(w["temp"])).astype(np.float32)
        feats["rain_missing"] = (~np.isfinite(w["rain"])).astype(np.float32)
        names += WEATHER
    # normalisation statistics from TRAIN timestamps only
    a, b = (pd.Timestamp(x) for x in cfg["split"]["train"])
    tr = np.asarray((gi >= a) & (gi <= b))
    assert gi[tr].max() < pd.Timestamp(cfg["split"]["val"][0])
    norm = {}
    X = np.zeros((T, N, len(names)), np.float32)
    binary = {"observed", "full", "oos", "weekend", "holiday", "temp_missing", "rain_missing",
              "tod_sin", "tod_cos", "dow_sin", "dow_cos"}
    for j, n in enumerate(names):
        v = np.asarray(feats[n], np.float32)
        if n in binary:
            mu, sd = 0.0, 1.0
        else:
            vt = v[tr]
            mu, sd = float(np.nanmean(vt)), float(np.nanstd(vt) + 1e-6)
        norm[n] = (mu, sd)
        X[:, :, j] = np.nan_to_num((v - mu) / sd, nan=0.0)
    # static
    ss = pd.read_parquet(data_dir(cfg) / "station_static.parquet").set_index("StationID").reindex(st.StationID)
    tot = np.where(A["obs"][tr], A["total"][tr], np.nan)
    with np.errstate(all="ignore"):
        tot_med = np.nan_to_num(np.nanmedian(tot, axis=0), nan=1.0)
    sc = [np.log1p(tot_med), np.log1p(st.spaces.fillna(0).values), st.cost.fillna(0).values,
          st.parking_cost.fillna(0).values] + [ss[c].values for c in ss.columns if c.startswith("ctype_")]
    S = np.column_stack(sc).astype(np.float32)
    S = (S - S.mean(0)) / (S.std(0) + 1e-6)
    cats = CATS8 if poi_variant == "poi8" else CATS9
    poi = ss[poi_variant].map({c: i for i, c in enumerate(cats)}).fillna(len(cats) - 1).astype(int).values
    # targets / masks from the saved labels
    lab = pd.read_parquet(data_dir(cfg) / "labels.parquet")
    event = np.zeros((T, N), np.int8)
    event[lab.t_idx.values, lab.n_idx.values] = lab.event_step.values
    mask = {}
    for sp in ("train", "val", "test"):
        m = np.zeros((T, N), bool)
        l = lab[lab.split == sp]
        m[l.t_idx.values, l.n_idx.values] = True
        mask[sp] = torch.from_numpy(m)
    g = np.load(data_dir(cfg) / "graph.npz")
    return Bundle(gi, st, torch.from_numpy(X), torch.from_numpy(S), torch.from_numpy(poi).long(), len(cats),
                  torch.from_numpy(event), mask, g["W"], g["nbr_order"], names, norm)


def windows(t_idx: np.ndarray, lookback: int) -> torch.Tensor:
    """[B, L] grid indices t-L+1..t (clamped at 0)."""
    off = np.arange(-lookback + 1, 1)
    return torch.from_numpy(np.clip(t_idx[:, None] + off[None, :], 0, None))


def split_times(bundle: Bundle, split: str, lookback: int) -> np.ndarray:
    m = bundle.mask[split].any(1).numpy()
    t = np.where(m)[0]
    return t[t >= lookback - 1]
