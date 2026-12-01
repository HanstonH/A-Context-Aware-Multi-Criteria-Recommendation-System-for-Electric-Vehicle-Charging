"""XGBoost + freeway traffic vs XGBoost base, at 15 / 30 / 60 min (multi-horizon row set).

Prereq:  python -m src.traffic download panel      (data/traffic/vd_panel.npz)
Run:     python -m src.run_traffic

* Same rows, same labels, same per-horizon lookback / neighbour-k as xgb_base
  (results/mh/xgb_base_choice.json): the only difference is the traffic features.
* Detector radius R is chosen on VALIDATION (15-min, 25% train rows, lr 0.1, same as phase-2 tuning).
* Outputs: results/mh/traffic_*.csv, results/mh/traffic_report.md, preds/xgb_traffic.parquet.
"""
from __future__ import annotations

import json
import os
import sys
import time

os.environ.setdefault("FLIP_HORIZONS", "15,30,60")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import log_loss  # noqa: E402

from . import xgb_model  # noqa: E402
from .config import data_dir, done, load_config, results_dir, seed_everything  # noqa: E402
from .evaluate import KEY, evaluate_all, preds_dir  # noqa: E402
from .features import tabular  # noqa: E402
from .metrics import evaluate  # noqa: E402
from .run_phase2 import load_inputs, run_xgb  # noqa: E402
from .traffic import station_features  # noqa: E402

RADII = [1.0, 2.0, 3.0, 5.0]
NAME = "xgb_traffic"


def select_radius(cfg, lab, D, C, st, gi, choice, device):
    """Validation log-loss for no-traffic vs each radius (15-min target, tune protocol of phase 2)."""
    xc = cfg["xgb"]
    L, k = int(choice["15"]["lookback"]), int(choice["15"]["k"])
    tr = lab[lab.split == "train"].sample(frac=xc["tune_row_fraction"], random_state=cfg["seed"])
    va = lab[lab.split == "val"]
    rows = []
    for R in [0.0] + RADII:
        t0 = time.time()
        if R == 0:
            se, de = None, None
        else:
            de, se, _ = station_features(cfg, gi, st, R)
        Xtr, Xva = tabular(tr, D, C, st, L, k, se, de), tabular(va, D, C, st, L, k, se, de)
        m = xgb_model.make_model(xc["params"], cfg["seed"], device, lr=0.1)
        m.fit(Xtr, tr.flip_15, eval_set=[(Xva, va.flip_15)], verbose=False)
        p = m.predict_proba(Xva)[:, 1]
        rows.append(dict(radius_km=R, val_logloss=log_loss(va.flip_15, p), val_brier=float(np.mean((p - va.flip_15) ** 2)),
                         best_iter=m.best_iteration, secs=round(time.time() - t0, 1)))
        print(f"   radius {R:>3} km: val_logloss={rows[-1]['val_logloss']:.6f} brier={rows[-1]['val_brier']:.7f} "
              f"({rows[-1]['secs']}s)", flush=True)
        del Xtr, Xva, de
    tab = pd.DataFrame(rows)
    best = tab[tab.radius_km > 0].sort_values("val_logloss").iloc[0]
    return float(best.radius_km), tab


def near_subset(cfg, dist, R, hs):
    """Paired comparison restricted to stations with a freeway detector within R km."""
    lab = pd.read_parquet(data_dir(cfg) / cfg["labels_file"])
    lab = lab[lab.split == "test"]
    near = pd.DataFrame({"n_idx": np.arange(len(dist)), "near": dist <= R})
    hist = pd.read_parquet(preds_dir(cfg) / "historical.parquet")
    base = pd.read_parquet(preds_dir(cfg) / "xgb_base.parquet")
    trf = pd.read_parquet(preds_dir(cfg) / f"{NAME}.parquet")
    rows = []
    for h in hs:
        c = f"p_{h}"
        z = (lab[KEY + ["ts", f"flip_{h}"]].merge(hist[KEY + [c]].rename(columns={c: "ph"}), on=KEY)
             .merge(base[KEY + [c]].rename(columns={c: "pb"}), on=KEY)
             .merge(trf[KEY + [c]].rename(columns={c: "pt"}), on=KEY).merge(near, on="n_idx"))
        z["day"] = z.ts.dt.date
        for sub, m in (("near", z.near.values), ("far", ~z.near.values)):
            zz = z[m]
            y = zz[f"flip_{h}"].values
            r_tb = evaluate(y, zz.pt.values, zz.pb.values, zz.day.values)       # traffic vs base
            r_th = evaluate(y, zz.pt.values, zz.ph.values, zz.day.values)       # traffic vs historical
            r_bh = evaluate(y, zz.pb.values, zz.ph.values, zz.day.values)       # base vs historical
            from sklearn.metrics import average_precision_score as ap
            rows.append(dict(horizon_min=h, subset=f"{sub}_{R:g}km", n=len(zz), positives=int(y.sum()),
                             bss_traffic_vs_base=r_tb["bss"], lo=r_tb["bss_lo"], hi=r_tb["bss_hi"],
                             bss_base_vs_hist=r_bh["bss"], bss_traffic_vs_hist=r_th["bss"],
                             pr_auc_base=ap(y, zz.pb.values), pr_auc_traffic=ap(y, zz.pt.values)))
    return pd.DataFrame(rows)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    assert "mh" in cfg["paths"]["results"], "multi-horizon override not active"
    seed_everything(cfg["seed"])
    out = results_dir(cfg)
    hs = list(map(int, cfg["horizons_minutes"]))
    choice = json.loads((out / "xgb_base_choice.json").read_text())
    gi, st, A, lab, D, C = load_inputs(cfg)
    device = xgb_model._device()

    sel_path = out / "traffic_radius_selection.csv"
    if sel_path.exists():
        tab = pd.read_csv(sel_path)
        R = float(tab[tab.radius_km > 0].sort_values("val_logloss").iloc[0].radius_km)
    else:
        R, tab = select_radius(cfg, lab, D, C, st, gi, choice, device)
        tab.to_csv(sel_path, index=False)
    done(f"radius chosen on validation: {R:g} km")
    print(tab.to_string(index=False))

    dyn, stat, dist = station_features(cfg, gi, st, R)
    cov = {k: float(np.isfinite(v[lab.t_idx.values, lab.n_idx.values]).mean()) for k, v in dyn.items()}
    print(f"   feature coverage on label rows: {json.dumps({k: round(v, 3) for k, v in cov.items()})}")
    if not (preds_dir(cfg) / f"{NAME}.parquet").exists():
        info = run_xgb(cfg, gi, st, lab, D, C, NAME, static_extra=stat, dyn_extra=dyn, tune=False)
        done(f"{NAME} trained per horizon: {info}")
    del D, A, dyn

    res = evaluate_all(cfg, ["historical", "xgb_base", NAME])
    res.to_csv(out / "traffic_metrics.csv", index=False)
    pw = evaluate_all(cfg, [NAME], baseline="xgb_base")
    pw.to_csv(out / "traffic_vs_base.csv", index=False)
    ns = near_subset(cfg, dist, R, hs)
    ns.to_csv(out / "traffic_near_far.csv", index=False)
    imp = {}
    for h in hs:
        s = pd.read_csv(out / f"{NAME}_importance_{h}.csv", index_col=0).iloc[:, 0]
        imp[h] = dict(share=float(s[s.index.str.startswith("fw_")].sum()),
                      top=[(i, round(float(v), 4)) for i, v in s[s.index.str.startswith("fw_")].head(5).items()],
                      rank_first=int(np.where(s.index.str.startswith("fw_"))[0][0]) + 1)
    from .traffic import snapshot_times, _url_path
    missing = [t for t in snapshot_times(cfg) if not _url_path(cfg, t)[1].exists()]
    busy = pd.read_parquet(data_dir(cfg) / "station_busy.parquet").sort_values("n_idx").busy.values
    covj = dict(radius_km=R, n_stations=int(len(dist)), n_busy=int(busy.sum()),
                within_km={str(r): dict(all=float(np.mean(dist <= r)), busiest20=float(np.mean(dist[busy] <= r)))
                           for r in (0.5, 1, 2, 3, 5)},
                snapshots=len(snapshot_times(cfg)), missing_snapshots=len(missing),
                missing_ranges=sorted({t.strftime("%Y-%m-%d") for t in missing}),
                feature_coverage_label_rows=cov)
    (out / "traffic_coverage.json").write_text(json.dumps(covj, indent=2))
    write_report(cfg, out, R, tab, res, pw, ns, imp, cov, dist, hs, missing)
    print(pw[["model", "horizon_min", "subset", "bss", "bss_lo", "bss_hi"]].round(5).to_string(index=False))
    print(ns.round(5).to_string(index=False))
    done("results/mh/traffic_report.md written")


def write_report(cfg, out, R, tab, res, pw, ns, imp, cov, dist, hs, missing):
    def g(m, h, s, c):
        return res[(res.model == m) & (res.horizon_min == h) & (res.subset == s)][c].iloc[0]

    main_rows = ["| horizon | subset | PR-AUC base → traffic | BSS vs historical: base → traffic | **BSS traffic vs base** [95% CI] | verdict |",
                 "|---|---|---|---|---|---|"]
    for _, r in pw.iterrows():
        h, s = int(r.horizon_min), r.subset
        sig = "better" if r.bss_lo > 0 else ("worse" if r.bss_hi < 0 else "no significant difference")
        main_rows.append(f"| {h} min | {s} | {g('xgb_base', h, s, 'pr_auc'):.4f} → {g('xgb_traffic', h, s, 'pr_auc'):.4f} | "
                         f"{g('xgb_base', h, s, 'bss'):+.4f} → {g('xgb_traffic', h, s, 'bss'):+.4f} | "
                         f"{r.bss:+.4f} [{r.bss_lo:+.4f}, {r.bss_hi:+.4f}] | {sig} |")
    ns_rows = ["| horizon | stations | rows | BSS traffic vs base [95% CI] | PR-AUC base → traffic |", "|---|---|---:|---|---|"]
    for _, r in ns.iterrows():
        ns_rows.append(f"| {r.horizon_min} min | {r.subset} | {r.n:,} | {r.bss_traffic_vs_base:+.4f} [{r.lo:+.4f}, {r.hi:+.4f}] | "
                       f"{r.pr_auc_base:.4f} → {r.pr_auc_traffic:.4f} |")
    sel_rows = ["| radius | val log-loss | val Brier |", "|---|---:|---:|"]
    for _, r in tab.iterrows():
        sel_rows.append(f"| {'no traffic' if r.radius_km == 0 else f'{r.radius_km:g} km'} | {r.val_logloss:.6f} | {r.val_brier:.7f} |")
    imp_rows = ["| horizon | traffic share of total gain | best traffic feature rank | top traffic features |", "|---|---:|---:|---|"]
    for h in hs:
        imp_rows.append(f"| {h} min | {imp[h]['share']:.1%} | {imp[h]['rank_first']} | "
                        + ", ".join(f"{a} ({b:.3f})" for a, b in imp[h]["top"]) + " |")
    md = f"""# Freeway traffic features — XGBoost with vs without traffic

*Generated by `python -m src.run_traffic`. Test period {cfg['split']['test'][0]} → {cfg['split']['test'][1]}, multi-horizon (K = 4) row set.*

## Data source
- **Freeway Bureau traffic archive** (public, no login): `https://tisvcloud.freeway.gov.tw/history/motc20/VD/YYYYMMDD/VDLive_HHMM.xml.gz`.
  These are 1-minute vehicle-detector snapshots: lane speed, occupancy, and volume by vehicle class. Detector locations come from `.../motc20/VD.xml`.
- Every 5th minute was downloaded for 2026-07-11 → 2026-08-25 and stored in `data/traffic/` (git-ignored).
- **City-road traffic is not included.** The TDX historical detector API returns no data for about 2026-06-17 → 2026-08-30, which covers the whole study window.

## Features (all strictly before the prediction time t)
- For each station, the detectors within **R = {R:g} km**, up to 8 of them. Both directions are averaged. R was chosen on validation (table below).
- At time t the features use the mean of the snapshots at t−5, t−10 and t−15 min:
  `fw_speed` (volume-weighted), `fw_speed_min`, `fw_vol` (vehicles/min), `fw_occ` (%). Also included:
  - the change over the last hour (`*_d1h`);
  - the difference from that station's **training-period** average for the same weekday/weekend and 15-min slot (`*_anom`);
  - static `fw_dist_km` (distance to the nearest detector) and `fw_n_vd` (number of detectors within R).
- Stations with no detector within R get NaN, which XGBoost handles natively.
  {np.mean(dist <= R):.1%} of all stations have a detector within R. On the test label rows, `fw_speed` is available for {cov['fw_speed']:.1%} and `fw_occ` for {cov['fw_occ']:.1%}.
- XGBoost uses the same lookback, neighbour count and hyper-parameters per horizon as `xgb_base`, so traffic is the only difference.

### Radius selection (validation, 15 min)
{chr(10).join(sel_rows)}

## Result — test period, paired against `xgb_base` on identical rows
BSS of the traffic model with `xgb_base` as the reference. Values above 0 mean traffic helps. The CI is a day-block bootstrap; "better"/"worse" requires the CI to exclude 0.

{chr(10).join(main_rows)}

### Stations near vs far from a freeway detector
{chr(10).join(ns_rows)}

### How much the model uses traffic
{chr(10).join(imp_rows)}

## Conclusion
{conclusion(tab, pw, ns, imp, dist, R, hs)}

**Data gaps:** {len(missing)} five-minute snapshots are missing in the archive itself (HTTP 404), on {", ".join(sorted({t.strftime("%Y-%m-%d") for t in missing}))}. Those times are NaN.
"""
    (out / "traffic_report.md").write_text(md, encoding="utf-8")


def conclusion(tab, pw, ns, imp, dist, R, hs):
    base = tab[tab.radius_km == 0].val_logloss.iloc[0]
    all_worse = bool((tab[tab.radius_km > 0].val_logloss > base).all())
    a = pw[pw.subset == "all"].set_index("horizon_min")
    worse = [h for h in hs if a.loc[h, "bss_hi"] < 0]
    better = [h for h in hs if a.loc[h, "bss_lo"] > 0]
    ns_sig = ns[(ns.lo > 0)]
    helps = len(better) > 0
    lines = [f"**Freeway traffic {'improves' if helps else 'does not improve'} XGBoost overall.**",
             f"- **Validation:** {'every' if all_worse else 'not every'} radius scored a worse log-loss than no traffic.",
             f"- **Test, all stations:** significantly worse at {', '.join(f'{h} min' for h in worse) or 'no horizon'}; "
             f"significantly better at {', '.join(f'{h} min' for h in better) or 'no horizon'}; otherwise no significant difference."]
    for _, r in ns_sig.iterrows():
        lines.append(f"- **Positive subset:** {r.subset} at {r.horizon_min} min, {r.bss_traffic_vs_base:+.4f} "
                     f"[{r.lo:+.4f}, {r.hi:+.4f}]. Treat it with caution: it is 1 of {len(ns)} near/far × horizon tests.")
    top = {h: imp[h]["top"][0][0] for h in hs}
    lines.append(f"- **Most-used traffic feature per horizon:** {top}. Static `fw_n_vd` / `fw_dist_km` work as station-location "
                 "markers rather than live traffic.")
    lines.append(f"- **Likely reasons:** only {np.mean(dist <= R):.0%} of stations have a freeway detector within {R:g} km; "
                 "freeway flow is a weak signal for chargers reached from city streets; the station's own recent occupancy "
                 "already captures the demand. City-road traffic is not available historically for this window (TDX gap).")
    return chr(10).join(lines)


if __name__ == "__main__":
    main()
