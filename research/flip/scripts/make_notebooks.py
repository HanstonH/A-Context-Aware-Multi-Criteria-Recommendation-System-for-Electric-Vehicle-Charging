"""Generate the four phase notebooks (display only; all logic lives in src/).
Usage:  python scripts/make_notebooks.py [01 02 03 04]"""
from __future__ import annotations

import sys
from pathlib import Path

import nbformat as nbf

NB = Path(__file__).resolve().parents[1] / "notebooks"
SETUP = """import sys, json, pathlib
ROOT = pathlib.Path.cwd().parent
sys.path.insert(0, str(ROOT))
import pandas as pd, numpy as np, matplotlib.pyplot as plt
from IPython.display import Image, display, Markdown
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 40)
R = ROOT / "results"
"""


def nb(cells):
    n = nbf.v4.new_notebook()
    n.metadata["kernelspec"] = {"name": "flip-venv", "display_name": "flip (.venv)", "language": "python"}
    n.cells = [nbf.v4.new_markdown_cell(c[3:]) if c.startswith("md:") else nbf.v4.new_code_cell(c) for c in cells]
    return n


NOTEBOOKS = {
    "01_audit": [
        "md:# Phase 1 — Data audit and labels\nAll numbers come from `python -m src.run_phase1` (log: `results/phase1_log.txt`).",
        SETUP,
        "md:## Schema and coverage",
        'display(pd.read_csv(R / "audit/schema.csv"))',
        'spd = pd.read_csv(R / "audit/slots_per_day.csv"); display(spd.T)',
        "md:## Per-station gap analysis (regular 15-min grid)",
        'gaps = pd.read_csv(R / "audit/gaps_per_station.csv"); display(gaps.describe().T.round(3))',
        'display(gaps.groupby("city")[["observed_frac","frac_oos","frac_full","frac_stale"]].mean().round(3))',
        "md:## Out-of-service vs full\nConnectorStatus is available, so OOS is status-based (all connectors fault/offline). "
        "Stale feeds and implausibly long FULL runs are flagged from the distributions below.",
        'display(pd.read_csv(R / "audit/state_distribution.csv"))',
        'display(pd.read_csv(R / "audit/run_lengths.csv"))',
        'display(pd.read_csv(R / "audit/staleness_by_operator.csv").head(15).round(3))',
        'display(Image(filename=str(R / "audit/audit_overview.png")))',
        "md:## Labels — with and without the flags",
        'ls = pd.read_csv(R / "audit/label_stats.csv"); display(ls)',
        'from src.config import load_config\ncfg = load_config()\nlab = pd.read_parquet(ROOT / "data/labels.parquet")\n'
        'for sp in ["train","val","test"]:\n    s = lab[lab.split==sp].ts\n    print(f"{sp:>5}: {s.min()} -> {s.max()}  rows={len(s):,}")',
        'h = cfg["horizons_minutes"][0]\nax = lab[lab.split=="train"].groupby(lab.ts.dt.hour)[f"flip_{h}"].mean().plot(kind="bar", figsize=(10,3))\n'
        'ax.set_title(f"train flip rate by hour (h={h} min)"); plt.show()',
    ],
    "02_baselines": [
        "md:# Phase 2 — Baselines\nHistorical flip rate (hierarchical shrinkage) and XGBoost. Run: `python -m src.run_phase2`.",
        SETUP,
        'print(open(R / "phase2_log.txt", encoding="utf-8").read()[:3000])',
        "md:## Historical baseline tuning (validation Brier)",
        'h = 15\ndisplay(pd.read_csv(R / f"historical_tuning_{h}.csv").head(10))',
        "md:## XGBoost tuning: lookback window and neighbour count (validation)",
        'display(pd.read_csv(R / f"xgb_base_tuning_{h}.csv"))',
        'imp = pd.read_csv(R / f"xgb_base_importance_{h}.csv", index_col=0).iloc[:20, 0]\n'
        'imp[::-1].plot(kind="barh", figsize=(7,6), title="XGBoost feature importance (gain)"); plt.show()',
        "md:## Test metrics (pooled over stations; BSS vs historical, day-block bootstrap 95% CI)",
        'm = pd.read_csv(R / "phase2_metrics.csv"); display(m.round(5))',
        "md:## Calibration (test)",
        'from src.config import load_config\nfrom src.evaluate import calibration_for\ncfg = load_config()\n'
        'fig, ax = plt.subplots(figsize=(5,5))\nfor n in ["historical","xgb_base"]:\n    c = calibration_for(cfg, n, h)\n'
        '    ax.plot(c.p_mean, c.y_rate, "o-", label=n)\nmx = ax.get_xlim()[1]; ax.plot([0,mx],[0,mx],"k--",lw=.8)\n'
        'ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("predicted"); ax.set_ylabel("observed"); ax.legend(); plt.show()',
    ],
    "03_weather_poi": [
        "md:# Phase 3 — Weather (CODiS) and POI / road graph (OSM)\nRun: `python -m src.run_phase3`.",
        SETUP,
        'print(open(R / "phase3_log.txt", encoding="utf-8").read()[-3000:])',
        "md:## Weather station assignment and coverage",
        'display(pd.read_csv(R / "phase3_weather_assignment_summary.csv", index_col=0).round(2))',
        'print(json.dumps(json.load(open(R / "phase3_cwa_live_check.json", encoding="utf-8")), indent=1, ensure_ascii=False))',
        'w = np.load(ROOT / "data/weather_grid.npz")\nfrom src.grid import load_grid\nfrom src.config import load_config\n'
        'cfg = load_config(); gi, st, A = load_grid(cfg)\n'
        'fig, ax = plt.subplots(2, 1, figsize=(12,5), sharex=True)\nax[0].plot(gi, np.nanmean(w["temp"], 1)); ax[0].set_ylabel("mean temp (°C)")\n'
        'ax[1].plot(gi, np.nanmean(w["rain"], 1)); ax[1].set_ylabel("mean hourly rain (mm)"); plt.show()',
        "md:## POI: radius from station density, dominant category (8 and 9 classes)",
        'display(pd.read_csv(R / "phase3_station_nn_distance.csv"))\ndisplay(pd.read_csv(R / "phase3_poi_distribution.csv", index_col=0))',
        'ss = pd.read_parquet(ROOT / "data/station_static.parquet").merge(st, on="StationID")\n'
        'fig, ax = plt.subplots(figsize=(7,9))\nfor c, g in ss.groupby("poi8"):\n    ax.scatter(g.lon, g.lat, s=4, label=c)\n'
        'ax.legend(markerscale=3); ax.set_title("dominant POI category (8 classes)"); plt.show()',
        "md:## Road-distance graph",
        'print(json.dumps(json.load(open(R / "phase3_graph_stats.json")), indent=1))\ng = np.load(ROOT / "data/graph.npz")\n'
        'deg = (g["W"] > 0).sum(1); pd.Series(deg).hist(bins=50, figsize=(6,3)); plt.title("kernel degree"); plt.show()',
    ],
    "04_sdgnn": [
        "md:# Phase 4 — SDGNN\nTrained by `python -m src.run_phase4` (→ `src/train_sdgnn.py`; checkpoints every epoch in "
        "`results/checkpoints/`, metrics in `results/sdgnn_log.csv`).",
        SETUP,
        "md:## Hyper-parameter tuning on validation",
        'display(pd.read_csv(R / "sdgnn_tuning.csv"))\nprint(open(R / "sdgnn_best_config.json").read())',
        "md:## Learning curves (from results/sdgnn_log.csv)",
        'log = pd.read_csv(R / "sdgnn_log.csv")\nruns = [r for r in log.run.unique() if not r.startswith("tune")]\n'
        'fig, ax = plt.subplots(1, 3, figsize=(16,4))\nfor r in runs:\n    g = log[log.run==r]\n'
        '    ax[0].plot(g.epoch, g.train_loss, label=r); ax[1].plot(g.epoch, g.val_loss, label=r); ax[2].plot(g.epoch, g.val_pr_auc, label=r)\n'
        'for a, t in zip(ax, ["train loss","val loss","val PR-AUC"]): a.set_title(t)\nax[0].legend(fontsize=7); plt.show()',
        "md:## Checkpoints: best epoch per run (loaded from disk)",
        'import torch\nrows = []\nfor r in runs:\n    s = json.load(open(R / "sdgnn_runs" / f"{r}.json"))\n'
        '    ck = torch.load(R / "checkpoints" / r / f"epoch_{s[\'best_epoch\']:03d}.pt", weights_only=False, map_location="cpu")\n'
        '    rows.append(dict(run=r, best_epoch=ck["epoch"], val_loss=ck["val_loss"], temperature=s.get("temperature"), '
        'n_params=sum(v.numel() for v in ck["model"].values())))\ndisplay(pd.DataFrame(rows))',
        "md:## Test results (all stations and busiest 20%)",
        'm = pd.read_csv(R / "phase4_metrics.csv"); display(m.round(5))',
        "md:## Calibration (test)",
        'from src.config import load_config\nfrom src.evaluate import calibration_for\ncfg = load_config(); h = cfg["horizons_minutes"][0]\n'
        'fig, ax = plt.subplots(figsize=(6,6))\nfor n in ["historical","xgb_base","sdgnn_nograph","sdgnn_full","sdgnn_full_ts","sdgnn_full_pw_ts"]:\n'
        '    c = calibration_for(cfg, n, h); ax.plot(c.p_mean, c.y_rate, "o-", ms=3, label=n)\n'
        'ax.plot([1e-5,1],[1e-5,1],"k--",lw=.8); ax.set_xscale("log"); ax.set_yscale("log"); ax.legend(fontsize=8)\n'
        'ax.set_xlabel("predicted"); ax.set_ylabel("observed"); plt.show()',
        "md:## Learned dynamic attention: morning vs evening peak",
        'print(open(R / "attention_stats.json", encoding="utf-8").read())\ndisplay(Image(filename=str(R / "attention_morning_vs_evening.png")))',
    ],
}


def main(which):
    NB.mkdir(exist_ok=True)
    for name, cells in NOTEBOOKS.items():
        if which and name[:2] not in which:
            continue
        p = NB / f"{name}.ipynb"
        nbf.write(nb(cells), p)
        print("wrote", p)


if __name__ == "__main__":
    main(sys.argv[1:])
