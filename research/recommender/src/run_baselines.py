"""Step 4: baselines on the logged sessions + simulator sanity checks.  python -m src.run_baselines"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from .baselines import FixedWeights, Oracle, PopulationMNL, RegularizedMNL
from .config import done, load_config, path, seed_everything
from .dataset import load_sessions
from .evaluate import rolling
from .simulator import context_matrix


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    seed_everything(cfg["seed"])
    res = path(cfg, "results")
    bc = cfg["baselines"]
    ds = load_sessions(cfg)
    sp = {s: ds.subset(ds.split == s) for s in ("train", "val", "test", "ood")}
    done("sessions: " + ", ".join(f"{k} {len(v):,}" for k, v in sp.items()))

    fixed = FixedWeights().fit(sp["train"])
    pop = PopulationMNL().fit(sp["train"])
    oracle = Oracle(cfg["simulator"]["slot_bias"])

    tune = []
    for lam in bc["reg_lambda_grid"]:
        r = rolling(RegularizedMNL(pop, lam), sp["val"], bc["eval_n"], bc["eval_window"])
        tune.append({"lambda": lam, "val_logloss": r.logloss.mean(), "val_hit1": r.hit1.mean()})
    tune = pd.DataFrame(tune)
    tune.to_csv(res / "baselines_reg_tuning.csv", index=False)
    lam = float(tune.loc[tune.val_logloss.idxmin(), "lambda"])
    reg = RegularizedMNL(pop, lam)
    done(f"regularized MNL lambda = {lam} (val log-loss)")

    out = []
    for split in ("test", "ood"):
        for m in (oracle, fixed, pop, reg):
            r = rolling(m, sp[split], bc["eval_n"], bc["eval_window"])
            r.insert(0, "split", split)
            out.append(r)
    out = pd.concat(out, ignore_index=True)
    out.to_csv(res / "baselines_rolling.csv", index=False)

    # --- sanity checks: if these fail, the simulator (or the code) is wrong ---
    def at(split, model, n, col):
        return float(out.query("split == @split and model == @model and n == @n")[col].iloc[0])

    nmax = max(n for n in bc["eval_n"] if n + bc["eval_window"] <= cfg["drivers"]["sessions"])
    true_beta = np.array(cfg["simulator"]["slot_bias"]) - cfg["simulator"]["slot_bias"][-1]
    fit_beta = np.r_[pop.beta.detach().numpy(), 0.0]
    E = context_matrix(cfg)
    Wc = pop.Wc.detach().numpy()
    ctx = cfg["simulator"]["context"]
    # context effect on the time-vs-cost logit difference (softmax is shift-invariant)
    eff = {c: {"true": float(E[j, 1] - E[j, 0]), "fit": float(Wc[j, 1] - Wc[j, 0])} for j, c in enumerate(ctx)}
    checks = {
        "oracle > population > fixed (test hit@1)":
            at("test", "oracle", 0, "hit1") > at("test", "population", 0, "hit1") > at("test", "fixed", 0, "hit1"),
        f"regularized improves with history (test hit@1 n=0 -> {nmax})":
            at("test", "regularized", nmax, "hit1") > at("test", "regularized", 0, "hit1"),
        f"regularized w error falls with history (test w_l1 n=0 -> {nmax})":
            at("test", "regularized", nmax, "w_l1") < at("test", "regularized", 0, "w_l1"),
        f"regularized beats population at n={nmax} (test hit@1)":
            at("test", "regularized", nmax, "hit1") > at("test", "population", nmax, "hit1"),
        "oracle stays the ceiling (test hit@1, every n)":
            bool((out.query("split=='test' and model=='oracle'").set_index("n").hit1
                  >= out.query("split=='test' and model=='regularized'").set_index("n").hit1 - 0.01).all()),
        "slot effects recovered within 0.15": bool(np.abs(fit_beta - true_beta).max() < 0.15),
        "context effects have the right sign (low_soc, urgent, topup: time up vs cost)":
            eff["low_soc"]["fit"] > 0 and eff["urgent"]["fit"] > 0 and eff["topup"]["fit"] > 0,
        "OOD is harder than test for population MNL (hit@1)":
            at("ood", "population", 0, "hit1") < at("test", "population", 0, "hit1"),
    }
    summary = {"lambda": lam, "slot_beta_true": true_beta.tolist(), "slot_beta_fit": fit_beta.round(3).tolist(),
               "population_scale": float(pop.log_s.detach().exp()), "context_time_minus_cost": eff,
               "checks": checks}
    (res / "baselines_summary.json").write_text(json.dumps(summary, indent=1))

    show = out[out.n.isin([0, 3, 10, nmax])].pivot_table(index=["split", "model"], columns="n",
                                                          values=["hit1", "w_l1"]).round(3)
    print(show.to_string())
    print(json.dumps(summary, indent=1))
    done(f"{sum(checks.values())}/{len(checks)} sanity checks passed")


if __name__ == "__main__":
    main()
