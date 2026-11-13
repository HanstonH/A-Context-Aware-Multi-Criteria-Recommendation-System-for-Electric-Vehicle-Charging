"""Uniform evaluation of saved predictions (results/preds/<model>.parquet).

Every prediction file has t_idx, n_idx, split, ts, StationID and p_<h> for each horizon.
All models are scored on exactly the same test rows (asserted), pooled across stations.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import data_dir, horizon_steps, results_dir
from .metrics import calibration_table, ece, evaluate

KEY = ["t_idx", "n_idx"]


def preds_dir(cfg):
    d = results_dir(cfg) / "preds"
    d.mkdir(exist_ok=True)
    return d


def save_preds(cfg, name: str, lab_rows: pd.DataFrame, probs: dict[int, np.ndarray]):
    df = lab_rows[KEY + ["split", "ts", "StationID"]].copy()
    for h, p in probs.items():
        df[f"p_{h}"] = p.astype(np.float32)
    df.to_parquet(preds_dir(cfg) / f"{name}.parquet", index=False)


def busy_stations(cfg, A, st, gi) -> pd.DataFrame:
    """Busiest stations by TRAINING-period occupancy (charging / total over observed, non-OOS steps)."""
    a, b = (pd.Timestamp(x) for x in cfg["split"]["train"])
    tm = np.asarray((gi >= a) & (gi <= b))
    ok = A["obs"][tm] & ~A["oos"][tm]
    occ = np.where(ok, A["charging"][tm] / np.maximum(A["total"][tm], 1), np.nan)
    with np.errstate(all="ignore"):
        m = np.nanmean(occ, axis=0)
    df = pd.DataFrame({"StationID": st.StationID, "n_idx": np.arange(len(st)), "train_occupancy": m})
    thr = df.train_occupancy.quantile(1 - cfg["busiest_fraction"])
    df["busy"] = df.train_occupancy >= thr
    df.to_parquet(data_dir(cfg) / "station_busy.parquet", index=False)
    return df


def evaluate_all(cfg, names: list[str], split: str = "test", baseline: str = "historical") -> pd.DataFrame:
    lab = pd.read_parquet(data_dir(cfg) / "labels.parquet")
    lab = lab[lab.split == split]
    busy = pd.read_parquet(data_dir(cfg) / "station_busy.parquet")
    base = pd.read_parquet(preds_dir(cfg) / f"{baseline}.parquet")
    base = base[base.split == split]
    rows = []
    for h in horizon_steps(cfg):
        y = lab[KEY + ["ts", f"flip_{h}"]].merge(base[KEY + [f"p_{h}"]].rename(columns={f"p_{h}": "pb"}), on=KEY)
        assert len(y) == len(lab), "baseline must cover every evaluation row"
        y = y.merge(busy[["n_idx", "busy"]], on="n_idx")
        y["day"] = y.ts.dt.date
        for name in names:
            p = pd.read_parquet(preds_dir(cfg) / f"{name}.parquet")
            p = p[p.split == split][KEY + [f"p_{h}"]]
            z = y.merge(p, on=KEY)
            assert len(z) == len(y), f"{name}: prediction rows differ from evaluation rows"
            for subset, mask in [("all", np.ones(len(z), bool)), ("busiest20", z.busy.values)]:
                zz = z[mask]
                r = evaluate(zz[f"flip_{h}"].values, zz[f"p_{h}"].values, zz.pb.values, zz.day.values)
                r["ece"] = ece(zz[f"flip_{h}"].values, zz[f"p_{h}"].values)
                rows.append(dict(model=name, horizon_min=h, subset=subset, **r))
    return pd.DataFrame(rows)


def calibration_for(cfg, name: str, h: int, split: str = "test", n_bins: int = 15) -> pd.DataFrame:
    lab = pd.read_parquet(data_dir(cfg) / "labels.parquet")
    lab = lab[lab.split == split]
    p = pd.read_parquet(preds_dir(cfg) / f"{name}.parquet")
    z = lab[KEY + [f"flip_{h}"]].merge(p[p.split == split][KEY + [f"p_{h}"]], on=KEY)
    return calibration_table(z[f"flip_{h}"].values, z[f"p_{h}"].values, n_bins)
