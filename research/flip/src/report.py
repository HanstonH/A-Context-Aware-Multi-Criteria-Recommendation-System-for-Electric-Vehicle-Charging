"""Assemble results/REPORT.md from saved outputs only.  Run:  python -m src.report"""
from __future__ import annotations

import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from .config import data_dir, done, horizon_steps, labels_path, load_config, results_dir
from .evaluate import calibration_for, evaluate_all, preds_dir

LABELS = {
    "historical": "Historical flip rate (station × day-type × hour, shrunk)",
    "xgb_base": "XGBoost (lags, time-since-change, calendar, neighbours)",
    "xgb_poi": "XGBoost +POI", "xgb_weather": "XGBoost +weather", "xgb_both": "XGBoost +POI +weather",
    "sdgnn_nograph": "No graph (A2Unit + GRU)",
    "sdgnn_static": "SDGNN static graph only",
    "sdgnn_dynamic": "SDGNN dynamic graph only",
    "sdgnn_full": "SDGNN full (POI-8)",
    "sdgnn_full_ts": "SDGNN full (POI-8) + temperature scaling",
    "sdgnn_full_poi9": "SDGNN full (POI-9, +office)",
    "sdgnn_full_pw": "SDGNN full, class-weighted",
    "sdgnn_full_pw_ts": "SDGNN full, class-weighted + temperature scaling",
}
ORDER = list(LABELS)

# (model, reference): BSS of model with the reference as baseline, same day-block bootstrap.
# A CI that excludes 0 means the model is reliably better (>0) or worse (<0) than the reference.
PAIRS = [("sdgnn_full", "sdgnn_nograph"), ("sdgnn_static", "sdgnn_nograph"), ("sdgnn_dynamic", "sdgnn_nograph"),
         ("sdgnn_full", "sdgnn_static"), ("sdgnn_full", "sdgnn_dynamic"), ("sdgnn_full_poi9", "sdgnn_full"),
         ("sdgnn_full_ts", "sdgnn_full"), ("sdgnn_full_pw_ts", "sdgnn_full_pw"), ("sdgnn_full_pw_ts", "sdgnn_full"),
         ("xgb_base", "sdgnn_full"), ("xgb_base", "sdgnn_full_poi9"),
         ("xgb_poi", "xgb_base"), ("xgb_weather", "xgb_base"), ("xgb_both", "xgb_base")]


def pairwise(cfg, names: list[str]) -> pd.DataFrame:
    rows = []
    for m, ref in PAIRS:
        if m in names and ref in names:
            r = evaluate_all(cfg, [m], baseline=ref)
            r.insert(1, "reference", ref)
            rows.append(r)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def fmt_pairwise(pw: pd.DataFrame) -> str:
    lines = ["| model | reference | subset | BSS vs reference [95% CI] | ΔPR-AUC |", "|---|---|---|---|---:|"]
    for _, r in pw.iterrows():
        lines.append(f"| {r.model} | {r.reference} | {r.subset} | {r.bss:+.4f} [{r.bss_lo:+.4f}, {r.bss_hi:+.4f}] | "
                     f"{r.pr_auc - r.ref_pr_auc:+.4f} |")
    return "\n".join(lines)


def fmt_table(res: pd.DataFrame) -> str:
    lines = ["| model | subset | n | positives | PR-AUC | ROC-AUC | Brier | BSS vs historical [95% CI] | ECE |",
             "|---|---|---:|---:|---:|---:|---:|---|---:|"]
    res = res.copy()
    res["o"] = res.model.map({m: i for i, m in enumerate(ORDER)})
    for _, r in res.sort_values(["subset", "o"]).iterrows():
        lines.append(f"| {LABELS.get(r.model, r.model)} | {r.subset} | {r.n:,} | {r.positives:,} | {r.pr_auc:.4f} | "
                     f"{r.roc_auc:.4f} | {r.brier:.6f} | {r.bss:+.4f} [{r.bss_lo:+.4f}, {r.bss_hi:+.4f}] | {r.ece:.5f} |")
    return "\n".join(lines)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    out = results_dir(cfg)
    names = [n for n in ORDER if (preds_dir(cfg) / f"{n}.parquet").exists()]
    res = evaluate_all(cfg, names)
    res.to_csv(out / "final_metrics.csv", index=False)
    pw = pairwise(cfg, names)
    ap = res.set_index(["model", "subset"]).pr_auc
    pw["ref_pr_auc"] = [ap[(r, s)] for r, s in zip(pw.reference, pw.subset)]
    pw.to_csv(out / "pairwise_bss.csv", index=False)
    h = list(horizon_steps(cfg))[0]
    # calibration plots
    fig, axes = plt.subplots(1, 2, figsize=(13, 6))
    groups = [["historical", "xgb_base", "sdgnn_nograph", "sdgnn_full"],
              ["sdgnn_full", "sdgnn_full_ts", "sdgnn_full_pw", "sdgnn_full_pw_ts"]]
    for ax, g in zip(axes, groups):
        for n in g:
            if n in names:
                c = calibration_for(cfg, n, h)
                ax.plot(c.p_mean, c.y_rate, "o-", ms=3, label=LABELS[n])
        ax.plot([1e-5, 1], [1e-5, 1], "k--", lw=.8)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("mean predicted P(flip)")
        ax.set_ylabel("observed flip rate")
        ax.legend(fontsize=7)
        ax.set_title(f"Test calibration, {h}-min horizon (15 equal-count bins)")
    fig.tight_layout()
    fig.savefig(out / "calibration_test.png", dpi=120)
    ls = pd.read_csv(out / "audit" / "label_stats.csv")
    lab = pd.read_parquet(labels_path(cfg))
    split_lines = []
    for sp in ["train", "val", "test"]:
        s = lab[lab.split == sp].ts
        split_lines.append(f"| {sp} | {s.min()} | {s.max()} | {len(s):,} |")
    notes = (out / "report_notes.md").read_text(encoding="utf-8") if (out / "report_notes.md").exists() else ""
    conclusion = (out / "report_conclusion.md").read_text(encoding="utf-8")         if (out / "report_conclusion.md").exists() else ""
    blocked = (out / "report_blocked.md").read_text(encoding="utf-8") if (out / "report_blocked.md").exists() else ""
    att = json.loads((out / "attention_stats.json").read_text(encoding="utf-8")) \
        if (out / "attention_stats.json").exists() else {}
    md = f"""# Flip prediction: will a station with free chargers become full within {h} minutes?

All numbers below are produced by the scripts in `src/` in this session (`final_metrics.csv`).
Metrics are pooled across every station-time in the test period (never averaged per station).
BSS = 1 − Brier_model / Brier_historical; 95% CI from a 1,000-draw day-block bootstrap over test days.
"Busiest 20%" = stations in the top quintile of **training-period** occupancy.

## Split (chronological, printed from the label file)
| split | first t | last t | label rows |
|---|---|---|---:|
{chr(10).join(split_lines)}

## Labels (positive rate)
{ls.to_markdown(index=False)}

## Results — test period, {h}-minute horizon
{fmt_table(res)}

## Paired comparisons — test period (`pairwise_bss.csv`)
BSS of each model using another model as the reference (same day-block bootstrap); a CI excluding 0 is a reliable difference.

{fmt_pairwise(pw)}

{notes}

## Calibration
![calibration](calibration_test.png)

## Learned dynamic attention (morning vs evening peak)
![attention](attention_morning_vs_evening.png)

`attention_stats.json`: {json.dumps(att, ensure_ascii=False)}

{conclusion}

## Blocked / skipped / deferred items
{blocked}
"""
    (out / "REPORT.md").write_text(md, encoding="utf-8")
    done("REPORT.md written (results/REPORT.md)")


if __name__ == "__main__":
    main()
