"""Steps 5-7: fit Bayesian MNL + Neural MNL (and baselines) on every seed, evaluate offline,
in closed loop, and for robustness.  python -m src.run_eval"""
from __future__ import annotations

import json
import sys
import time

import numpy as np
import pandas as pd
import torch

from .baselines import FixedWeights, Oracle, PopulationMNL, RegularizedMNL
from .bayes_mnl import BayesMNL
from .closed_loop import ClosedLoopData, run as run_closed
from .config import done, load_config, path, seed_everything, sim_dir
from .dataset import Sessions, load_sessions
from .evaluate import rolling
from .neural_mnl import NeuralMNL
from .simulator import context_matrix
from .utility import criteria_x, load_norm

# neural grid: probes on seed-42 val showed overfitting with weight decay 1e-4 / 600 epochs
# (val log-loss 1.14-1.48); weight decay 1e-2 / 300 epochs fixed it (1.06), so the grid is around that.
EC = {"T": 20, "neural_grid": [{"emb": e, "lam": l} for e in (2, 4, 8) for l in (3.0, 10.0, 30.0)],
      "coverage_n": [0, 3, 10, 25], "robust_n": 10, "boot": 2000}


def concat(a: Sessions, b: Sessions) -> Sessions:
    return Sessions(*(np.concatenate([getattr(a, f), getattr(b, f)]) for f in a.__dataclass_fields__))


def outlier_shift(model, ds: Sessions, n: int) -> dict:
    """How far one out-of-character choice moves w (L1), vs one genuine choice."""
    base, nxt = ds.subset(ds.rank < n), ds.subset(ds.rank == n)
    users = np.union1d(base.user, nxt.user)
    w0, _, _ = model.weights(model.fit_users(base, users), nxt.user, nxt.C)
    flipped = nxt.w_true[:, ::-1]
    u_flip = np.where(nxt.mask, np.einsum("skd,sd->sk", nxt.X, flipped), -np.inf)
    fake = Sessions(**{**nxt.__dict__, "y": u_flip.argmax(1)})
    out = {}
    for name, extra in (("genuine", nxt), ("outlier", fake)):
        w1, _, _ = model.weights(model.fit_users(concat(base, extra), users), nxt.user, nxt.C)
        out[name] = float(np.abs(w1 - w0).sum(1).mean())
    return out


def user_boot(diff: pd.Series, B: int, rng) -> dict:
    v = diff.values
    bs = np.array([v[rng.integers(len(v), size=len(v))].mean() for _ in range(B)])
    lo, hi = np.quantile(bs, [0.025, 0.975])
    return {"mean": float(v.mean()), "ci95": [float(lo), float(hi)], "units": int(len(v))}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    res = path(cfg, "results") / "eval"
    res.mkdir(exist_ok=True)
    data = path(cfg, "data")
    bc = cfg["baselines"]
    cand = pd.read_parquet(data / "candidates.parquet")
    X_all = criteria_x(cand, load_norm(data))
    req = pd.read_parquet(data / "requests.parquet")
    E = context_matrix(cfg)
    ns, win = bc["eval_n"], bc["eval_window"]

    # ---- hyper-parameters, tuned once on the main seed's validation users -------------------
    seed_everything(cfg["seed"])
    ds0 = load_sessions(cfg, cfg["seed"])
    tr0, va0 = ds0.subset(ds0.split == "train"), ds0.subset(ds0.split == "val")
    pop0 = PopulationMNL().fit(tr0)
    lam_reg = min(bc["reg_lambda_grid"],
                  key=lambda l: rolling(RegularizedMNL(pop0, l), va0, ns, win).logloss.mean())
    tune = []
    for hp in EC["neural_grid"]:
        m = NeuralMNL(seed=cfg["seed"], **hp).fit(tr0)
        r = rolling(m, va0, ns, win)
        tune.append({**hp, "val_logloss": r.logloss.mean(), "val_w_l1": r.w_l1.mean(), "val_hit1": r.hit1.mean()})
    tune = pd.DataFrame(tune)
    tune.to_csv(res / "neural_tuning.csv", index=False)
    best = tune.loc[tune.val_logloss.idxmin()]
    hp_neural = {"emb": int(best.emb), "lam": float(best.lam)}
    done(f"tuned: regularized lambda={lam_reg}; neural {hp_neural}")

    off, sess_rows, cl, cov, rob, fit_info = [], [], [], [], [], []
    for seed in cfg["seeds"]:
        rng = seed_everything(seed)
        gen = torch.Generator().manual_seed(seed)
        ds = ds0 if seed == cfg["seed"] else load_sessions(cfg, seed)
        sp = {s: ds.subset(ds.split == s) for s in ("train", "val", "test", "ood")}
        users_tbl = pd.read_parquet(sim_dir(cfg, seed) / "users_true.parquet")

        t0 = time.perf_counter(); fixed = FixedWeights().fit(sp["train"]); t_fixed = time.perf_counter() - t0
        t0 = time.perf_counter(); pop = PopulationMNL().fit(sp["train"]); t_pop = time.perf_counter() - t0
        reg = RegularizedMNL(pop, lam_reg)
        t0 = time.perf_counter(); bayes = BayesMNL().fit(sp["train"]); t_bayes = time.perf_counter() - t0
        t0 = time.perf_counter(); neural = NeuralMNL(seed=seed, **hp_neural).fit(sp["train"]); t_neural = time.perf_counter() - t0
        oracle = Oracle(cfg["simulator"]["slot_bias"])
        models = {"oracle": oracle, "fixed": fixed, "population": pop, "regularized": reg,
                  "bayes": bayes, "neural": neural}

        # per-user update time: 150 test users, 10 sessions each
        ten = sp["test"].subset(sp["test"].rank < 10)
        upd = {}
        for nm in ("regularized", "bayes", "neural"):
            t0 = time.perf_counter(); models[nm].fit_users(ten, np.unique(ten.user))
            upd[nm] = (time.perf_counter() - t0) / len(np.unique(ten.user)) * 1000
        fit_info.append({"seed": seed, "train_s": {"fixed": t_fixed, "population": t_pop, "bayes": t_bayes,
                                                    "neural": t_neural},
                         "update_ms_per_user": upd,
                         "params": {nm: m.n_params() for nm, m in models.items() if hasattr(m, "n_params")},
                         "bayes_Sigma": bayes.Sigma.numpy().round(4).tolist(), "bayes_em_iters": len(bayes.em_trace)})

        for split in ("test", "ood"):
            for nm, m in models.items():
                kw = {"gen": gen} if nm == "bayes" else {}
                agg, per = rolling(m, sp[split], ns, win, per_session=True, **kw)
                agg.insert(0, "split", split); agg.insert(0, "seed", seed)
                per.insert(0, "split", split); per.insert(0, "seed", seed)
                off.append(agg); sess_rows.append(per)
            for n in EC["coverage_n"]:
                ev = sp[split].subset((sp[split].rank >= n) & (sp[split].rank < n + win))
                cov.append({"seed": seed, "split": split, "n": n,
                            "coverage90": bayes.coverage(ev, sp[split].subset(sp[split].rank < n), gen=gen)})
            for nm in ("population", "regularized", "bayes", "neural"):
                rob.append({"seed": seed, "split": split, "model": nm,
                            **outlier_shift(models[nm], sp[split], EC["robust_n"])})

            cld = ClosedLoopData(cfg, sp[split], cand, X_all, req, EC["T"])
            W = cld.true_w(users_tbl, E)
            runs = [("oracle", None, "greedy", True), ("population", pop, "greedy", False),
                    ("regularized", reg, "greedy", False), ("bayes", bayes, "greedy", False),
                    ("bayes", bayes, "thompson", False), ("neural", neural, "greedy", False)]
            for j, (nm, m, pol, orc) in enumerate(runs):
                # same user-choice randomness stream per policy index; differs across seeds
                r = run_closed(m, cld, W, pol, np.random.default_rng([seed, j]), oracle=orc)
                r.insert(0, "policy", f"{nm}-{pol}"); r.insert(0, "split", split); r.insert(0, "seed", seed)
                cl.append(r)
        done(f"seed {seed}: train s bayes {t_bayes:.1f} neural {t_neural:.1f}; "
             f"Sigma {np.round(bayes.Sigma.numpy(), 3).tolist()}")

    off, sess_rows, cl = pd.concat(off), pd.concat(sess_rows), pd.concat(cl)
    cov, rob = pd.DataFrame(cov), pd.DataFrame(rob)
    off.to_csv(res / "offline_rolling.csv", index=False)
    cl.to_csv(res / "closed_loop.csv", index=False)
    cov.to_csv(res / "bayes_coverage.csv", index=False)
    rob.to_csv(res / "robustness.csv", index=False)
    (res / "fit_info.json").write_text(json.dumps(fit_info, indent=1))

    # ---- paired user bootstrap: Bayesian vs Neural (units = seed x user) -------------------
    brng = np.random.default_rng(0)
    boot = {}
    for split in ("test", "ood"):
        s = sess_rows[(sess_rows.split == split) & (sess_rows.n >= 1)]
        pu = s.groupby(["model", "seed", "user"])[["w_l1", "logloss", "hit1"]].mean()
        for met in ("w_l1", "logloss", "hit1"):
            boot[f"offline_{split}_{met}_bayes_minus_neural"] = user_boot(
                (pu.loc["bayes"][met] - pu.loc["neural"][met]).dropna(), EC["boot"], brng)
        c = cl[cl.split == split].groupby(["policy", "seed", "user"])[["regret", "hit1", "w_l1"]].mean()
        for a in ("bayes-greedy", "bayes-thompson"):
            for met in ("regret", "hit1", "w_l1"):
                boot[f"closed_{split}_{met}_{a}_minus_neural-greedy"] = user_boot(
                    (c.loc[a][met] - c.loc["neural-greedy"][met]).dropna(), EC["boot"], brng)
    summary = {"lambda_regularized": lam_reg, "neural_hp": hp_neural, "bootstrap": boot}
    (res / "summary.json").write_text(json.dumps(summary, indent=1))
    done("wrote results/eval/*")


if __name__ == "__main__":
    main()
