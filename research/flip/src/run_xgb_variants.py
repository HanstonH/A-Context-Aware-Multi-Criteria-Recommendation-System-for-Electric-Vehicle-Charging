"""DEFERRED (per user): XGBoost +POI / +weather / +both.  Run:  python -m src.run_xgb_variants

Reuses the base model's tuned lookback and neighbour count (results/xgb_base_choice.json)
so the only difference between variants is the added feature group.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from .config import data_dir, done, load_config, results_dir, seed_everything
from .evaluate import evaluate_all
from .osm import CATS8
from .run_phase2 import load_inputs, run_xgb


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    seed_everything(cfg["seed"])
    gi, st, A, lab, D, C = load_inputs(cfg)
    ss = pd.read_parquet(data_dir(cfg) / "station_static.parquet")
    poi = ss[["StationID"] + [c for c in ss.columns if c.startswith("n_")]].copy()
    poi["poi8_code"] = ss.poi8.map({c: i for i, c in enumerate(CATS8)}).astype(float)
    w = np.load(data_dir(cfg) / "weather_grid.npz")
    wx = {"temp": w["temp"], "rain": w["rain"]}
    run_xgb(cfg, gi, st, lab, D, C, "xgb_poi", static_extra=poi, tune=False)
    done("XGBoost +POI")
    run_xgb(cfg, gi, st, lab, D, C, "xgb_weather", dyn_extra=wx, tune=False)
    done("XGBoost +weather")
    run_xgb(cfg, gi, st, lab, D, C, "xgb_both", static_extra=poi, dyn_extra=wx, tune=False)
    done("XGBoost +both")
    res = evaluate_all(cfg, ["historical", "xgb_base", "xgb_poi", "xgb_weather", "xgb_both"])
    res.to_csv(results_dir(cfg) / "xgb_variants_metrics.csv", index=False)
    print(res.round(5).to_string(index=False))


if __name__ == "__main__":
    main()
