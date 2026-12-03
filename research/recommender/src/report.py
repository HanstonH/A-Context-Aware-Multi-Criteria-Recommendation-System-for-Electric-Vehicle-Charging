"""Tables for results/REPORT.md from results/eval/*.  python -m src.report"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from .config import load_config, path

ORDER = ["oracle", "fixed", "population", "regularized", "bayes", "neural"]
POL = ["oracle-greedy", "population-greedy", "regularized-greedy", "bayes-greedy", "bayes-thompson", "neural-greedy"]


def pm(s: pd.Series, d: int = 3) -> str:
    return f"{s.mean():.{d}f} ± {s.std(ddof=1):.{d}f}" if len(s) > 1 else f"{s.mean():.{d}f}"


def offline_table(off, split, metric, ns):
    o = off[off.split == split]
    rows = []
    for m in ORDER:
        r = {"model": m}
        for n in ns:
            r[f"n={n}"] = pm(o[(o.model == m) & (o.n == n)][metric])
        rows.append(r)
    return pd.DataFrame(rows).to_markdown(index=False)


def closed_table(cl, split):
    c = cl[cl.split == split]
    per_seed = c.groupby(["policy", "seed"]).agg(
        cum_regret=("regret", lambda s: s.sum() / c.user.nunique()), hit1=("hit1", "mean")).reset_index()
    early = c[c.step < 5].groupby(["policy", "seed"]).hit1.mean().rename("hit1_s1_5")
    late = c[c.step >= 15].groupby(["policy", "seed"]).hit1.mean().rename("hit1_s16_20")
    w0 = c[c.step == 0].groupby(["policy", "seed"]).w_l1.mean().rename("w_l1_s1")
    w9 = c[c.step == 9].groupby(["policy", "seed"]).w_l1.mean().rename("w_l1_s10")
    w19 = c[c.step == c.step.max()].groupby(["policy", "seed"]).w_l1.mean().rename("w_l1_s20")
    per_seed = per_seed.join(early, on=["policy", "seed"]).join(late, on=["policy", "seed"]) \
        .join(w0, on=["policy", "seed"]).join(w9, on=["policy", "seed"]).join(w19, on=["policy", "seed"])
    rows = []
    for p in POL:
        s = per_seed[per_seed.policy == p]
        rows.append({"policy": p, "cumulative regret (20 sessions)": pm(s.cum_regret, 2),
                     "hit@1 sessions 1-5": pm(s.hit1_s1_5), "hit@1 sessions 16-20": pm(s.hit1_s16_20),
                     "w error s1": pm(s.w_l1_s1), "w error s10": pm(s.w_l1_s10), "w error s20": pm(s.w_l1_s20)})
    return pd.DataFrame(rows).to_markdown(index=False)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    ev = path(cfg, "results") / "eval"
    off = pd.read_csv(ev / "offline_rolling.csv")
    cl = pd.read_csv(ev / "closed_loop.csv")
    cov = pd.read_csv(ev / "bayes_coverage.csv")
    rob = pd.read_csv(ev / "robustness.csv")
    info = json.loads((ev / "fit_info.json").read_text())
    summ = json.loads((ev / "summary.json").read_text())
    tune = pd.read_csv(ev / "neural_tuning.csv")
    ns = [0, 3, 10, 25]
    out = []
    for split in ("test", "ood"):
        for met, lab in (("w_l1", "w error (L1, lower = better)"), ("logloss", "log-loss (lower = better)"),
                         ("hit1", "hit@1 (higher = better)")):
            out.append(f"### Offline, {split}: {lab}\n\n{offline_table(off, split, met, ns)}\n")
    for split in ("test", "ood"):
        out.append(f"### Closed loop, {split} (20 sessions, regret in z-units)\n\n{closed_table(cl, split)}\n")
    cv = cov.groupby(["split", "n"]).coverage90.agg(["mean", "std"]).round(3).reset_index()
    out.append("### Bayesian 90% interval coverage of the true w (target 0.90)\n\n" + cv.to_markdown(index=False) + "\n")
    rb = rob.groupby(["split", "model"])[["genuine", "outlier"]].agg(["mean", "std"]).round(3)
    rb.columns = [f"{a} {b}" for a, b in rb.columns]
    out.append("### Robustness: w shift (L1) from one extra choice after 10 sessions\n\n" + rb.reset_index().to_markdown(index=False) + "\n")
    tr = pd.DataFrame([{**{f"train_s {k}": v for k, v in i["train_s"].items()},
                        **{f"update_ms/user {k}": v for k, v in i["update_ms_per_user"].items()}} for i in info])
    p = info[0]["params"]
    out.append("### Size and speed (mean over seeds)\n\n" + tr.mean().round(2).to_frame("value").to_markdown() +
               "\n\nParameters: " + ", ".join(f"{k} {v}" for k, v in p.items()) + "\n")
    out.append("### Neural tuning (seed 42, val users)\n\n" + tune.round(3).to_markdown(index=False) + "\n")
    bt = pd.DataFrame([{"comparison": k, "mean": round(v["mean"], 4), "95% CI": f"[{v['ci95'][0]:.4f}, {v['ci95'][1]:.4f}]",
                        "units": v["units"]} for k, v in summ["bootstrap"].items()])
    out.append("### Paired bootstrap, Bayesian − Neural (units = seed × user; negative = Bayesian lower)\n\n"
               + bt.to_markdown(index=False) + "\n")
    out.append(f"Tuned: regularized λ = {summ['lambda_regularized']}; neural {summ['neural_hp']}. "
               f"Bayesian Σ (seed 42): {info[0]['bayes_Sigma']}.\n")
    (ev / "tables.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
