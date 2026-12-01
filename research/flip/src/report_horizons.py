"""Multi-horizon report (15 / 30 / 60 min): historical vs XGBoost vs SDGNN-POI9.

Run after src.run_horizons:  python -m src.report_horizons
Writes results/mh/multi_horizon.md, results/mh/pairwise_xgb_vs_sdgnn.csv and figures in results/mh/.
"""
from __future__ import annotations

import json
import os
import sys

os.environ.setdefault("FLIP_HORIZONS", "15,30,60")

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from .config import ROOT, data_dir, done, horizon_steps, labels_path, load_config, results_dir  # noqa: E402
from .evaluate import calibration_for, evaluate_all  # noqa: E402

XGB, DL, HIST = "xgb_base", "sdgnn_full_poi9", "historical"
LABEL = {XGB: "XGBoost", DL: "SDGNN-POI9", f"{DL}_ts": "SDGNN-POI9 (temp.-scaled)", HIST: "Historical rate"}
# validated categorical slots 1-3 (dataviz reference palette, light surface)
COLOR = {XGB: "#2a78d6", DL: "#eb6834", HIST: "#1baf7a"}
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
SUBSET = {"all": "All stations", "busiest20": "Busiest 20% stations"}


def style(ax):
    ax.set_facecolor(SURF)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def line_panel(ax, res, models, metric, subset, hs, with_ci=False):
    style(ax)
    for m in models:
        r = res[(res.model == m) & (res.subset == subset)].set_index("horizon_min").loc[hs]
        c = COLOR[m]
        if with_ci:
            ax.fill_between(hs, r.bss_lo, r.bss_hi, color=c, alpha=0.12, lw=0)
        ax.plot(hs, r[metric], color=c, lw=2, marker="o", ms=8, mec=SURF, mew=2)
        ax.annotate(LABEL[m], (hs[-1], r[metric].iloc[-1]), xytext=(8, 0), textcoords="offset points",
                    color=INK2, fontsize=9, va="center")
    ax.set_xticks(hs)
    ax.set_xticklabels([f"{h} min" for h in hs])
    ax.set_xlim(hs[0] - 5, hs[-1] + 22)
    ax.set_title(SUBSET[subset], color=INK, fontsize=11, loc="left")


def fig_lines(res, models, metric, ylabel, title, path, hs, with_ci=False, zero=False):
    fig, axs = plt.subplots(1, 2, figsize=(11, 4), sharey=False, facecolor=SURF)
    for ax, sub in zip(axs, SUBSET):
        line_panel(ax, res, models, metric, sub, hs, with_ci)
        if zero:
            ax.axhline(0, color=INK2, lw=1)
        ax.set_ylabel(ylabel, color=INK2, fontsize=9)
    fig.suptitle(title, color=INK, fontsize=12, x=0.01, ha="left")
    fig.legend([plt.Line2D([], [], color=COLOR[m], lw=2, marker="o") for m in models], [LABEL[m] for m in models],
               loc="upper right", frameon=False, fontsize=9, ncol=len(models))
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(path, dpi=130, facecolor=SURF)
    plt.close(fig)


def fig_calibration(cfg, hs, path):
    fig, axs = plt.subplots(1, len(hs), figsize=(4 * len(hs), 4), facecolor=SURF)
    for ax, h in zip(axs, hs):
        style(ax)
        hi = 0
        for m in (XGB, DL):
            t = calibration_for(cfg, m, h)
            ax.plot(t.p_mean, t.y_rate, color=COLOR[m], lw=2, marker="o", ms=5, label=LABEL[m])
            hi = max(hi, t.p_mean.max(), t.y_rate.max())
        ax.plot([0, hi], [0, hi], color=INK2, lw=1, ls="--", label="perfect")
        ax.set_xscale("symlog", linthresh=1e-3)
        ax.set_yscale("symlog", linthresh=1e-3)
        ax.set_title(f"{h}-min horizon", color=INK, fontsize=11, loc="left")
        ax.set_xlabel("mean predicted probability", color=INK2, fontsize=9)
    axs[0].set_ylabel("observed flip rate", color=INK2, fontsize=9)
    axs[0].legend(frameon=False, fontsize=9)
    fig.suptitle("Test calibration (15 equal-count bins)", color=INK, fontsize=12, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(path, dpi=130, facecolor=SURF)
    plt.close(fig)


def table(res, hs):
    lines = ["| horizon | subset | model | positives (rate) | PR-AUC | ROC-AUC | Brier | BSS vs historical [95% CI] | ECE |",
             "|---|---|---|---:|---:|---:|---:|---|---:|"]
    for h in hs:
        for sub in SUBSET:
            for m in (HIST, XGB, DL, f"{DL}_ts"):
                r = res[(res.model == m) & (res.subset == sub) & (res.horizon_min == h)].iloc[0]
                lines.append(f"| {h} min | {sub} | {LABEL[m]} | {r.positives:,} ({r.pos_rate:.3%}) | {r.pr_auc:.4f} | "
                             f"{r.roc_auc:.4f} | {r.brier:.6f} | {r.bss:+.4f} [{r.bss_lo:+.4f}, {r.bss_hi:+.4f}] | "
                             f"{r.ece:.5f} |")
    return "\n".join(lines)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    out = results_dir(cfg)
    hs = list(horizon_steps(cfg))
    res = pd.read_csv(out / "multi_horizon_metrics.csv")

    # XGBoost scored against SDGNN (paired, same rows, day-block bootstrap)
    pw = evaluate_all(cfg, [XGB], baseline=DL)
    pw.to_csv(out / "pairwise_xgb_vs_sdgnn.csv", index=False)
    pw_lines = ["| horizon | subset | BSS of XGBoost vs SDGNN-POI9 [95% CI] | ΔPR-AUC (XGB − SDGNN) |", "|---|---|---|---:|"]
    for _, r in pw.iterrows():
        d = res[(res.model == DL) & (res.subset == r.subset) & (res.horizon_min == r.horizon_min)].pr_auc.iloc[0]
        pw_lines.append(f"| {r.horizon_min} min | {r.subset} | {r.bss:+.4f} [{r.bss_lo:+.4f}, {r.bss_hi:+.4f}] | "
                        f"{r.pr_auc - d:+.4f} |")

    sd = json.loads((out / "sdgnn_runs" / f"{DL}.json").read_text())
    # sanity: 15-min on the K=4 row set vs the original 15-min run
    old = pd.read_csv(ROOT / "results" / "final_metrics.csv")
    san = ["| model | subset | n (orig → K=4) | BSS orig | BSS K=4 | PR-AUC orig | PR-AUC K=4 |", "|---|---|---|---:|---:|---:|---:|"]
    for m in (XGB, DL):
        for sub in SUBSET:
            o = old[(old.model == m) & (old.subset == sub) & (old.horizon_min == 15)].iloc[0]
            n = res[(res.model == m) & (res.subset == sub) & (res.horizon_min == 15)].iloc[0]
            san.append(f"| {LABEL[m]} | {sub} | {o.n:,} → {n.n:,} | {o.bss:+.4f} | {n.bss:+.4f} | {o.pr_auc:.4f} | {n.pr_auc:.4f} |")
    # original K=1 models re-scored on the K=4 rows (a strict subset): row-set effect vs K=4 training effect
    from .evaluate import KEY
    from .metrics import evaluate
    lab = pd.read_parquet(labels_path(cfg))
    lab = lab[lab.split == "test"]
    busy = pd.read_parquet(data_dir(cfg) / "station_busy.parquet")
    hb = pd.read_parquet(out / "preds" / f"{HIST}.parquet")[KEY + ["p_15"]].rename(columns={"p_15": "pb"})
    y = lab[KEY + ["ts", "flip_15"]].merge(hb, on=KEY).merge(busy[["n_idx", "busy"]], on="n_idx")
    y["day"] = y.ts.dt.date
    rsc = []
    rs = ["| model (15 min, K=4 rows) | subset | PR-AUC | BSS vs historical [95% CI] |", "|---|---|---:|---|"]
    for lbl, src in [("XGBoost — original K=1 run", ROOT / "results" / "preds" / f"{XGB}.parquet"),
                     ("XGBoost — K=4 rows (this run)", out / "preds" / f"{XGB}.parquet"),
                     ("SDGNN-POI9 — original K=1 run", ROOT / "results" / "preds" / f"{DL}.parquet"),
                     ("SDGNN-POI9 — K=4 survival (this run)", out / "preds" / f"{DL}.parquet")]:
        z = y.merge(pd.read_parquet(src)[KEY + ["p_15"]], on=KEY)
        assert len(z) == len(y), f"{src} does not cover the K=4 rows"
        for sub, msk in (("all", np.ones(len(z), bool)), ("busiest20", z.busy.values)):
            r = evaluate(z.flip_15[msk].values, z.p_15[msk].values, z.pb[msk].values, z.day[msk].values)
            rsc.append(dict(model=lbl, subset=sub, pr_auc=r["pr_auc"], bss=r["bss"], bss_lo=r["bss_lo"], bss_hi=r["bss_hi"]))
            rs.append(f"| {lbl} | {sub} | {r['pr_auc']:.4f} | {r['bss']:+.4f} [{r['bss_lo']:+.4f}, {r['bss_hi']:+.4f}] |")
    pd.DataFrame(rsc).to_csv(out / "rescore_15_k4rows.csv", index=False)
    san += ["", "Original 15-min models re-scored on exactly the K=4 test rows (the same rows and historical reference):", "",
            *rs, "",
            "The original K=1 SDGNN keeps its skill on these rows, so the lower 15-min SDGNN score in this run comes from "
            "the **K=4 survival training**, not from the row set. One 4-step NLL is shared across horizons, and early stopping "
            "on it (best epoch "
            f"{sd['best_epoch']} vs 24 originally) trades away some 15-min accuracy. The 30/60-min SDGNN numbers may be "
            "similarly conservative. XGBoost trains a separate model for each horizon and does not have this coupling."]

    fig_lines(res, [XGB, DL], "bss", "BSS vs historical rate", "Brier skill vs historical baseline, by horizon "
              "(shaded: 95% day-block bootstrap CI)", out / "bss_by_horizon.png", hs, with_ci=True, zero=True)
    fig_lines(res, [XGB, DL, HIST], "pr_auc", "PR-AUC", "PR-AUC by horizon", out / "prauc_by_horizon.png", hs)
    fig_calibration(cfg, hs, out / "calibration_by_horizon.png")

    xgb_info = json.loads((out / "xgb_base_choice.json").read_text())
    hist_info = json.loads((out / "historical_choice.json").read_text())
    imp = {h: pd.read_csv(out / f"xgb_base_importance_{h}.csv", index_col=0).iloc[:, 0] for h in hs}
    imp_lines = ["| rank | " + " | ".join(f"{h} min" for h in hs) + " |", "|---|" + "---|" * len(hs)]
    for i in range(10):
        imp_lines.append(f"| {i + 1} | " + " | ".join(f"{imp[h].index[i]} ({imp[h].iloc[i]:.3f})" for h in hs) + " |")
    lsum = pd.read_csv(out / "label_summary.csv")
    lsum = lsum[lsum.version == "flagged"]
    lab_lines = ["| split | horizon | rows | positives | rate |", "|---|---|---:|---:|---:|"]
    for _, r in lsum.iterrows():
        lab_lines.append(f"| {r.split} | {r.horizon_min} min | {r.rows:,} | {r.positives:,} | {r.pos_rate:.3%} |")

    md = f"""# Flip prediction at 15 / 30 / 60 minutes — XGBoost vs SDGNN-POI9

*Generated by `python -m src.report_horizons` from `results/mh/`. Test period {cfg['split']['test'][0]} → {cfg['split']['test'][1]}.*

## Setup
- **Labels** rebuilt with K = 4 steps (`data/labels_h15-30-60.parquet`). All three horizons use **one shared row set**:
  a row is valid only if the 60-min window can be observed up to the event, and each split loses its last hour.
  So the 15-min numbers here differ a little from the original 15-min run (see sanity check).
- **Historical rate** (BSS reference): granularity and prior strength tuned per horizon on validation: `{hist_info}`.
- **XGBoost**: lookback × neighbour-k tuned per horizon on validation, one model per horizon: `{xgb_info}`.
- **SDGNN-POI9**: one survival model with 4 hazard outputs, P(flip ≤ h) = 1 − ∏(1 − hₖ).
  Uses the 15-min tuned config (`{json.dumps({k: sd['args'][k] for k in ('lookback', 'hidden', 'layers', 'topk', 'poi')})}`); **not re-tuned per horizon**.
  Best epoch {sd['best_epoch']}, temperature {sd['temperature']:.3f} (fit on validation).
  This setup favours XGBoost, which is tuned per horizon.

## Labels
{chr(10).join(lab_lines)}

## Results — test period
{table(res, hs)}

![BSS by horizon](bss_by_horizon.png)

![PR-AUC by horizon](prauc_by_horizon.png)

## XGBoost vs SDGNN-POI9 (paired, same rows)
BSS of XGBoost with SDGNN-POI9 as the reference. Values above 0 mean XGBoost has the lower Brier score. The CI is a day-block bootstrap.

{chr(10).join(pw_lines)}

## Calibration
![Calibration by horizon](calibration_by_horizon.png)

## XGBoost top-10 feature importance (gain share) per horizon
{chr(10).join(imp_lines)}

## Sanity check — 15 min, original row set vs K = 4 row set
{chr(10).join(san)}
"""
    (out / "multi_horizon.md").write_text(md, encoding="utf-8")
    print(pw.round(5).to_string(index=False))
    done(f"report written -> {out / 'multi_horizon.md'}")


if __name__ == "__main__":
    main()
