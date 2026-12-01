"""Paris Belib' flip experiment: does road traffic help predict 'becomes full within h minutes'?

Reuses the Taiwan pipeline's label rule, feature builder, historical baseline, XGBoost setup and
metrics (research/flip/src) unchanged, so the two studies are directly comparable.

Usage:  python -m pflip.run            (from research/paris)
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import holidays
import numpy as np
import pandas as pd
from sklearn.metrics import log_loss

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "flip"))
from src.features import dynamic_arrays, tabular          # noqa: E402
from src.historical import HistoricalRate, tune as htune  # noqa: E402
from src.labels import compute_events                     # noqa: E402
from src.metrics import bss_ci, ece, evaluate             # noqa: E402
from src.xgb_model import _device, make_model             # noqa: E402

from .context import traffic_features, traffic_leaky, weather_features  # noqa: E402
from .prep import load_grid, split_masks                                  # noqa: E402

OUT = ROOT / "results"
SEED = 42
HORIZONS = [15, 30, 60]
RADII = [0.3, 0.5, 1.0]
XGB = dict(n_estimators=2000, learning_rate=0.05, max_depth=7, min_child_weight=20, subsample=0.8,
           colsample_bytree=0.8, tree_method="hist", early_stopping_rounds=100)


def log(msg):
    print(msg, flush=True)
    with open(OUT / "log.txt", "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def calendar_fr(gi):
    fr = holidays.FR(years=sorted(set(gi.year)))
    tod = (gi.hour * 60 + gi.minute).values / 1440.0
    dow = gi.dayofweek.values
    return {"tod_sin": np.sin(2 * np.pi * tod), "tod_cos": np.cos(2 * np.pi * tod),
            "dow_sin": np.sin(2 * np.pi * dow / 7), "dow_cos": np.cos(2 * np.pi * dow / 7),
            "weekend": (dow >= 5).astype(float), "holiday": np.array([d in fr for d in gi.date], float),
            "hour": gi.hour.values.astype(float), "dow": dow.astype(float)}


def labels(gi, st, A, h):
    K = h // 15
    _, event, valid = compute_events(A, K, flagged=True)
    sm = split_masks(gi, K)
    split = np.full(len(gi), "", dtype=object)
    for k, m in sm.items():
        split[m] = k
    ti, ni = np.where(valid & (split != "")[:, None])
    return pd.DataFrame({"t_idx": ti.astype(np.int32), "n_idx": ni.astype(np.int32), "ts": gi[ti],
                         "StationID": st.StationID.values[ni], "split": split[ti],
                         "y": (event[ti, ni] > 0).astype(np.int8)})


def fit(lab, D, C, st, L, k, extra, lr=None, frac=1.0):
    tr, va = lab[lab.split == "train"], lab[lab.split == "val"]
    if frac < 1:
        tr = tr.sample(frac=frac, random_state=SEED)
    Xtr, Xva = (tabular(d, D, C, st, L, k, None, extra) for d in (tr, va))
    m = make_model(XGB, SEED, DEVICE, lr=lr)
    m.fit(Xtr, tr.y, eval_set=[(Xva, va.y)], verbose=False)
    pva = m.predict_proba(Xva)[:, 1]
    return m, log_loss(va.y, pva, labels=[0, 1]), float(np.mean((pva - va.y) ** 2))


def main():
    global DEVICE
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "log.txt").write_text("", encoding="utf-8")
    DEVICE = _device()
    t0 = time.time()
    gi, st, A = load_grid()
    D, C = dynamic_arrays(A), calendar_fr(gi)
    D_extra = {"passive_ratio": np.where(A["obs"], A["passive"] / 3, np.nan).astype(np.float32)}
    log(f"grid {len(gi)} x {len(st)}  device={DEVICE}")
    TR = {r: traffic_features(gi, st, r) for r in RADII}
    WX = weather_features(gi, len(st))
    LK = traffic_leaky(gi, st)
    for r in RADII:
        cov = np.mean(~np.isnan(TR[r]["tr_q"]))
        log(f"traffic radius {r} km: station-time coverage {cov:.3f}, "
            f"median arcs used {np.nanmedian(TR[r]['tr_n_arcs']):.0f}")
    trm = (gi <= pd.Timestamp("2020-12-31 23:45"))
    occ = np.nanmean(np.where(A["obs"][trm], A["charging"][trm] / 3, np.nan), axis=0)
    busy = set(st.StationID[occ >= np.quantile(occ, 0.8)])

    metrics, pairs, sel_rows, imp_rows = [], [], [], []
    L, k = None, None
    for h in HORIZONS:
        lab = labels(gi, st, A, h)
        for s in ["train", "val", "test"]:
            d = lab[lab.split == s]
            log(f"[h={h}] {s}: rows {len(d):,} positives {int(d.y.sum()):,} rate {d.y.mean():.5f} "
                f"({d.ts.min()} -> {d.ts.max()})")
        tr, va, te = (lab[lab.split == s] for s in ("train", "val", "test"))

        # historical baseline: tuned on val, refit on train+val
        best, _ = htune(tr, va, "y", tr.ts.max(), [0, 1, 5, 20, 50, 200])
        hist = HistoricalRate(best["daytype"], best["tod"], best["m"]).fit(
            pd.concat([tr, va]), "y", va.ts.max())
        p_hist = hist.predict(te)
        log(f"[h={h}] historical: {best}")

        if L is None:   # lookback / neighbour count tuned once, at 15 min
            rows = []
            for LL in [4, 8, 16]:
                for kk in [0, 3, 5, 10]:
                    _, ll, _ = fit(lab, D, C, st, LL, kk, D_extra, lr=0.1)
                    rows.append((ll, LL, kk))
                    log(f"   tune L={LL} k={kk}: val_logloss={ll:.6f}")
            _, L, k = min(rows)
            log(f"[tune] chosen L={L} k={k}")

        variants = {"xgb_base": D_extra, "xgb_weather": {**D_extra, **WX},
                    "xgb_traffic_leaky": {**D_extra, **LK}}
        for r in RADII:
            variants[f"xgb_traffic_{r}km"] = {**D_extra, **TR[r]}
        preds, vals = {}, {}
        for name, extra in variants.items():
            m, ll, vb = fit(lab, D, C, st, L, k, extra)
            Xte = tabular(te, D, C, st, L, k, None, extra)
            preds[name] = m.predict_proba(Xte)[:, 1]
            vals[name] = ll
            sel_rows.append(dict(horizon=h, model=name, val_logloss=ll, val_brier=vb, best_iter=m.best_iteration))
            log(f"[h={h}] {name}: val_logloss={ll:.6f} val_brier={vb:.7f} it={m.best_iteration} "
                f"({time.time() - t0:.0f}s)")
            g = m.get_booster().get_score(importance_type="gain")
            tot = sum(g.values())
            for f_, v in g.items():
                if f_.startswith(("tr_", "lk_", "wx_")):
                    imp_rows.append(dict(horizon=h, model=name, feature=f_, gain_share=v / tot))
        # traffic radius chosen on validation; the no-traffic model is a legal winner
        cand = ["xgb_base"] + [f"xgb_traffic_{r}km" for r in RADII]
        chosen = min(cand, key=lambda c: vals[c])
        log(f"[h={h}] validation pick among base/traffic radii: {chosen}")
        r_best = min(RADII, key=lambda r: vals[f"xgb_traffic_{r}km"])
        m, ll, vb = fit(lab, D, C, st, L, k, {**D_extra, **WX, **TR[r_best]})
        preds[f"xgb_traffic_{r_best}km_weather"] = m.predict_proba(
            tabular(te, D, C, st, L, k, None, {**D_extra, **WX, **TR[r_best]}))[:, 1]
        sel_rows.append(dict(horizon=h, model=f"xgb_traffic_{r_best}km_weather", val_logloss=ll, val_brier=vb,
                             best_iter=m.best_iteration))
        log(f"[h={h}] xgb_traffic_{r_best}km_weather: val_logloss={ll:.6f}")

        day = te.ts.dt.date.values
        for subset, mask in (("all", np.ones(len(te), bool)), ("busiest20", te.StationID.isin(busy).values)):
            y, dd = te.y.values[mask], day[mask]
            metrics.append(dict(horizon=h, model="historical", subset=subset,
                                **evaluate(y, p_hist[mask], p_hist[mask], dd), ece=ece(y, p_hist[mask])))
            for name, p in preds.items():
                metrics.append(dict(horizon=h, model=name, subset=subset,
                                    **evaluate(y, p[mask], p_hist[mask], dd), ece=ece(y, p[mask]),
                                    val_pick=(name == chosen)))
                if name != "xgb_base":
                    b, lo, hi = bss_ci(y, p[mask], preds["xgb_base"][mask], dd)
                    pairs.append(dict(horizon=h, model=name, reference="xgb_base", subset=subset,
                                      bss=b, lo=lo, hi=hi))
        pd.DataFrame(metrics).to_csv(OUT / "metrics.csv", index=False)
        pd.DataFrame(pairs).to_csv(OUT / "pairwise_vs_base.csv", index=False)
        pd.DataFrame(sel_rows).to_csv(OUT / "validation.csv", index=False)
        pd.DataFrame(imp_rows).to_csv(OUT / "context_importance.csv", index=False)
    json.dump(dict(L=int(L), k=int(k), radii=RADII, horizons=HORIZONS), open(OUT / "config_used.json", "w"))
    log(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
