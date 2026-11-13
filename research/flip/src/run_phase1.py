"""Phase 1 — data audit and labels.  Run:  python -m src.run_phase1"""
from __future__ import annotations

import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from . import audit
from .config import data_dir, done, load_config, results_dir, seed_everything
from .grid import build_grid
from .labels import build_labels
from .panel import build_panel


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    seed_everything(cfg["seed"])
    out = results_dir(cfg) / "audit"
    out.mkdir(exist_ok=True)
    pp = data_dir(cfg) / "panel_long.parquet"
    panel = pd.read_parquet(pp) if pp.exists() else build_panel(cfg)

    sch = audit.schema_report(cfg, panel)
    sch.to_csv(out / "schema.csv", index=False)
    spd = audit.slots_per_day(panel)
    spd.to_csv(out / "slots_per_day.csv")
    print(sch.to_string(index=False))
    done("1.1a schema report written (results/audit/schema.csv, slots_per_day.csv)")

    gi, st, A = build_grid(cfg)
    gaps = audit.gap_analysis(gi, st, A)
    gaps.to_csv(out / "gaps_per_station.csv", index=False)
    print(gaps.describe().T.round(3).to_string())
    done("1.1b per-station gap analysis written (results/audit/gaps_per_station.csv)")

    runs = audit.state_runs(A)
    rs = audit.run_summary(runs)
    rs.to_csv(out / "run_lengths.csv")
    runs.groupby(["state"]).hours.describe().to_csv(out / "run_lengths_describe.csv")
    sd = audit.state_distribution(A)
    sd.to_csv(out / "state_distribution.csv", index=False)
    so = audit.staleness_by_operator(st, A)
    so.to_csv(out / "staleness_by_operator.csv", index=False)
    print(rs.round(2).to_string())
    print(sd.round(4).to_string(index=False))

    fig, ax = plt.subplots(1, 3, figsize=(15, 4))
    spd.slots.plot(kind="bar", ax=ax[0], width=0.9)
    ax[0].set_title("snapshots per day")
    ax[0].tick_params(axis="x", labelsize=6)
    for s, c in [("FULL", "C3"), ("OOS", "C7"), ("HAS_FREE", "C2")]:
        h = runs[runs.state == s].hours
        ax[1].hist(h.clip(upper=200), bins=100, histtype="step", label=s, color=c, density=True)
    ax[1].axvline(cfg["flags"]["stuck_full_hours"], ls="--", c="k")
    ax[1].set_yscale("log")
    ax[1].set_xlabel("run length (h, clipped at 200)")
    ax[1].legend()
    ax[1].set_title("state run lengths")
    a = A["age_h"][A["obs"]]
    ax[2].hist(pd.Series(a).clip(-1, 2000), bins=200)
    ax[2].axvline(cfg["flags"]["stale_feed_hours"], ls="--", c="k")
    ax[2].set_yscale("log")
    ax[2].set_title("LastUpdateTime age at snapshot (h)")
    fig.tight_layout()
    fig.savefig(out / "audit_overview.png", dpi=120)
    done("1.2 out-of-service analysis: status-based OOS flag + stale-feed + stuck-full flags "
         "(results/audit/run_lengths.csv, state_distribution.csv, staleness_by_operator.csv)")

    lab, summ = build_labels(cfg)
    summ.to_csv(out / "label_stats.csv", index=False)
    print(summ.to_string(index=False))
    done("1.3 labels saved to data/labels.parquet")
    for _, r in summ[summ.version == "flagged"].iterrows():
        print(f"   {r.split:>5} h={r.horizon_min}: rows={r.rows:,} positives={r.positives:,} rate={r.pos_rate:.5f}")
    done("1.4 positive rate reported (results/audit/label_stats.csv)")


if __name__ == "__main__":
    main()
