"""Phase 2 — baselines (historical flip rate, XGBoost).  Run:  python -m src.run_phase2"""
from __future__ import annotations

import json
import sys

import matplotlib

matplotlib.use("Agg")
import numpy as np
import pandas as pd

from . import historical, xgb_model
from .config import data_dir, done, horizon_steps, load_config, results_dir, seed_everything
from .evaluate import busy_stations, evaluate_all, save_preds
from .features import calendar_arrays, dynamic_arrays
from .grid import load_grid


def load_inputs(cfg):
    gi, st, A = load_grid(cfg)
    lab = pd.read_parquet(data_dir(cfg) / "labels.parquet")
    D = dynamic_arrays(A)
    C = calendar_arrays(gi)
    return gi, st, A, lab, D, C


def run_historical(cfg, lab):
    out = results_dir(cfg)
    test_start = pd.Timestamp(cfg["split"]["test"][0])
    val_start = pd.Timestamp(cfg["split"]["val"][0])
    train_end = pd.Timestamp(cfg["split"]["train"][1])
    val_end = pd.Timestamp(cfg["split"]["val"][1])
    assert train_end < val_start and val_end < test_start
    tr, va = lab[lab.split == "train"], lab[lab.split == "val"]
    probs_val, probs_test, best_all = {}, {}, {}
    ev = lab[lab.split.isin(["val", "test"])]
    for h in horizon_steps(cfg):
        y = f"flip_{h}"
        best, table = historical.tune(tr, va, y, train_end, cfg["historical"]["prior_strength_grid"])
        table.to_csv(out / f"historical_tuning_{h}.csv", index=False)
        best_all[h] = best
        print(table.head(8).to_string(index=False))
        h_tr = historical.HistoricalRate(best["daytype"], best["tod"], best["m"]).fit(tr, y, train_end)
        trva = lab[lab.split.isin(["train", "val"])]
        h_tv = historical.HistoricalRate(best["daytype"], best["tod"], best["m"]).fit(trva, y, val_end)
        assert h_tv.fit_end < test_start, "historical baseline saw test data"
        probs_val[h] = h_tr.predict(ev[ev.split == "val"])
        probs_test[h] = h_tv.predict(ev[ev.split == "test"])
    rows = pd.concat([ev[ev.split == "val"], ev[ev.split == "test"]])
    save_preds(cfg, "historical", rows, {h: np.r_[probs_val[h], probs_test[h]] for h in probs_val})
    return best_all


def run_xgb(cfg, gi, st, lab, D, C, name="xgb_base", static_extra=None, dyn_extra=None, tune=True):
    out = results_dir(cfg)
    device = xgb_model._device()
    print(f"   xgboost device: {device}", flush=True)
    ev = lab[lab.split.isin(["val", "test"])]
    probs, info = {}, {}
    for h in horizon_steps(cfg):
        y = f"flip_{h}"
        if tune:
            best, table = xgb_model.tune(lab, D, C, st, y, cfg, device, static_extra, dyn_extra)
            table.to_csv(out / f"{name}_tuning_{h}.csv", index=False)
        else:
            best = json.loads((out / "xgb_base_choice.json").read_text())[str(h)]
        L, k = int(best["lookback"]), int(best["k"])
        m = xgb_model.fit_final(lab, D, C, st, y, cfg, device, L, k, static_extra, dyn_extra)
        p, cols = xgb_model.predict(m, ev, D, C, st, L, k, static_extra, dyn_extra)
        probs[h] = p
        imp = pd.Series(m.feature_importances_, index=cols).sort_values(ascending=False)
        imp.to_csv(out / f"{name}_importance_{h}.csv")
        info[str(h)] = dict(lookback=L, k=k, best_iteration=int(m.best_iteration), device=device)
        m.save_model(str(out / f"{name}_{h}.json"))
    save_preds(cfg, name, ev, probs)
    (out / f"{name}_choice.json").write_text(json.dumps(info, indent=2))
    return info


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    seed_everything(cfg["seed"])
    gi, st, A, lab, D, C = load_inputs(cfg)
    for sp in ["train", "val", "test"]:
        s = lab[lab.split == sp].ts
        print(f"   {sp:>5}: {s.min()} -> {s.max()}  rows={len(s):,}")
    busy = busy_stations(cfg, A, st, gi)
    print(f"   busiest 20%: {busy.busy.sum()} stations, train occupancy >= {busy[busy.busy].train_occupancy.min():.3f}")
    best = run_historical(cfg, lab)
    done(f"2.1 historical flip-rate baseline (best: {best})")
    info = run_xgb(cfg, gi, st, lab, D, C)
    done(f"2.2 XGBoost baseline trained ({info})")
    res = evaluate_all(cfg, ["historical", "xgb_base"])
    res.to_csv(results_dir(cfg) / "phase2_metrics.csv", index=False)
    print(res.round(5).to_string(index=False))
    done("2.3 phase-2 test metrics written (results/phase2_metrics.csv)")


if __name__ == "__main__":
    main()
