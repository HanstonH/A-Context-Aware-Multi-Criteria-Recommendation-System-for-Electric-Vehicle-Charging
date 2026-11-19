"""Multi-horizon extension: historical, XGBoost and the best SDGNN (POI-9) at 15 / 30 / 60 min.

Run:  python -m src.run_horizons
All outputs go to results/mh/ and data/labels_h15-30-60.parquet (see config.load_config);
the 15-min artefacts in results/ and data/labels.parquet are never touched.

  * labels are rebuilt with K = 4 steps, so all three horizons share one row set
    (a row is valid only when the full 60-min window is observable up to the event);
  * historical + XGBoost are tuned per horizon on validation (as in phase 2);
  * SDGNN-POI9 reuses the 15-min tuned config (results/sdgnn_best_config.json) and is
    retrained once with K = 4 hazard outputs -> P(flip within h) for every h from one model.
Finished steps are skipped, so the script can be re-run after an interruption.
"""
from __future__ import annotations

import json
import os
import sys

os.environ.setdefault("FLIP_HORIZONS", "15,30,60")

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import pandas as pd  # noqa: E402

from .config import ROOT, done, labels_path, load_config, max_steps, results_dir, seed_everything  # noqa: E402
from .evaluate import evaluate_all, preds_dir  # noqa: E402
from .labels import build_labels  # noqa: E402

SDGNN_RUN = "sdgnn_full_poi9"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    assert len(cfg["horizons_minutes"]) > 1 and "mh" in cfg["paths"]["results"], "multi-horizon override not active"
    seed_everything(cfg["seed"])
    out = results_dir(cfg)
    print(f"   horizons={cfg['horizons_minutes']}  K={max_steps(cfg)}  labels={labels_path(cfg).name}  out={out}")

    # 1. labels (K = 4)
    if not labels_path(cfg).exists():
        _, summ = build_labels(cfg)
        summ.to_csv(out / "label_summary.csv", index=False)
        print(summ.to_string(index=False))
    done("labels ready")

    # 2-3. historical + XGBoost (per-horizon tuning)
    from .run_phase2 import load_inputs, run_historical, run_xgb
    need_hist = not (preds_dir(cfg) / "historical.parquet").exists()
    need_xgb = not (preds_dir(cfg) / "xgb_base.parquet").exists()
    if need_hist or need_xgb:
        gi, st, A, lab, D, C = load_inputs(cfg)
        for sp in ["train", "val", "test"]:
            s = lab[lab.split == sp].ts
            print(f"   {sp:>5}: {s.min()} -> {s.max()}  rows={len(s):,}")
        if need_hist:
            best = run_historical(cfg, lab)
            (out / "historical_choice.json").write_text(json.dumps({str(k): v for k, v in best.items()}, indent=2))
        done("historical baseline (per horizon)")
        if need_xgb:
            info = run_xgb(cfg, gi, st, lab, D, C)
            done(f"XGBoost per horizon: {info}")
        del gi, st, A, lab, D, C

    # 4. SDGNN-POI9, 15-min tuned config, K = 4
    if not (out / "sdgnn_runs" / f"{SDGNN_RUN}.json").exists():
        from . import train_sdgnn as T
        from .run_phase4 import cfg_args
        best = json.loads((ROOT / "results" / "sdgnn_best_config.json").read_text())
        T.main(["--run", SDGNN_RUN, "--variant", "full", *cfg_args(best), "--epoch-fraction", "0.33",
                "--poi", "poi9"])
    done(f"{SDGNN_RUN} trained with K={max_steps(cfg)}")

    # 5. evaluation
    names = ["historical", "xgb_base", SDGNN_RUN, f"{SDGNN_RUN}_ts"]
    res = evaluate_all(cfg, names)
    res.to_csv(out / "multi_horizon_metrics.csv", index=False)
    print(res.round(5).to_string(index=False))
    done("results/mh/multi_horizon_metrics.csv written")


if __name__ == "__main__":
    main()
