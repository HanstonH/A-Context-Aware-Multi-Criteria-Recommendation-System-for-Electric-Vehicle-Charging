"""Train one SDGNN configuration.

  python -m src.train_sdgnn --run full_L8_d64 --variant full --lookback 8 --hidden 64 --layers 2 --topk 8

Saves a checkpoint every epoch (results/checkpoints/<run>/epoch_XXX.pt), appends metrics to
results/sdgnn_log.csv, early-stops on validation loss, then temperature-scales on
validation and writes predictions (results/preds/<run>.parquet and <run>_ts.parquet).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import average_precision_score

from .config import done, horizon_steps, load_config, max_steps, results_dir, seed_everything
from .evaluate import save_preds
from .sdgnn import SDGNN, flip_prob, normalized_adjacency, survival_nll
from .sdgnn_data import build, split_times, windows

_BUNDLE_CACHE = {}


def get_bundle(cfg, poi_variant, use_weather):
    key = (poi_variant, use_weather)
    if key not in _BUNDLE_CACHE:
        _BUNDLE_CACHE[key] = build(cfg, poi_variant, use_weather)
    return _BUNDLE_CACHE[key]


@torch.no_grad()
def predict_logits(model, b, t_idx, args, A, nbr, dev, keep_attn=False):
    model.eval()
    out = []
    for i in range(0, len(t_idx), args.batch_size):
        tt = t_idx[i:i + args.batch_size]
        x = b.X[windows(tt, args.lookback)].to(dev)
        out.append(model(x, b.static.to(dev), b.poi.to(dev), A, nbr, keep_attn).cpu())
    return torch.cat(out)        # [len(t_idx), N, K]


def eval_split(model, b, split, args, A, nbr, dev, pos_weight=1.0):
    t = split_times(b, split, args.lookback)
    lg = predict_logits(model, b, t, args, A, nbr, dev)
    ev, m = b.event[t], b.mask[split][t]
    loss = survival_nll(lg, ev, m, 1.0).item()
    steps = min(horizon_steps(args.cfg).values())
    p = flip_prob(lg, steps)[m].numpy()
    y = ((ev[m] >= 1) & (ev[m] <= steps)).numpy()
    return loss, float(np.mean((p - y) ** 2)), float(average_precision_score(y, p)), t, lg


def fit_temperature(lg_val, ev, m):
    T = torch.ones(1, requires_grad=True)
    opt = torch.optim.LBFGS([T], lr=0.1, max_iter=100)

    def closure():
        opt.zero_grad()
        l = survival_nll(lg_val / T.clamp(min=0.05), ev, m)
        l.backward()
        return l

    opt.step(closure)
    return float(T.clamp(min=0.05).item())


def rows_and_probs(b, lab_split, t, lg, temperature, cfg):
    """Pick predictions for exactly the label rows of a split."""
    pos = {tt: i for i, tt in enumerate(t)}
    ii = np.array([pos[x] for x in lab_split.t_idx.values])
    nn_ = lab_split.n_idx.values
    probs = {}
    for h, s in horizon_steps(cfg).items():
        probs[h] = flip_prob(lg[ii, nn_], s, temperature).numpy()
    return probs


def train(args):
    cfg = args.cfg
    seed_everything(args.seed)
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    b = get_bundle(cfg, args.poi, not args.no_weather)
    K = max_steps(cfg)
    A = normalized_adjacency(torch.from_numpy(b.W)).to(dev)
    nbr = torch.from_numpy(b.nbr_order[:, :args.topk]).long().to(dev)
    model = SDGNN(b.X.shape[-1], b.static.shape[-1], b.n_poi, args.hidden, args.layers, K, args.variant,
                  args.dropout).to(dev)
    # rare-event init: hazard bias = logit of the TRAINING per-slot hazard (train labels only)
    ev_tr = b.event[b.mask["train"]]
    haz = float((ev_tr == 1).float().mean().clamp(1e-6, 0.5))
    with torch.no_grad():
        model.head.bias.fill_(float(np.log(haz / (1 - haz))))
    # AdamW (decoupled decay). Adam's coupled L2 drove the low-gradient attention weights to 0.
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    out = results_dir(cfg)
    ck = out / "checkpoints" / args.run
    ck.mkdir(parents=True, exist_ok=True)
    log_path = out / "sdgnn_log.csv"
    new_log = not log_path.exists()
    t_train = split_times(b, "train", args.lookback)
    if args.subsample < 1.0:
        rng = np.random.default_rng(args.seed)
        t_train = np.sort(rng.choice(t_train, int(len(t_train) * args.subsample), replace=False))
    print(f"[{args.run}] device={dev} N={b.X.shape[1]} F={b.X.shape[2]} train_t={len(t_train)} "
          f"params={sum(p.numel() for p in model.parameters()):,}", flush=True)
    best, best_ep, bad = np.inf, -1, 0
    rng = np.random.default_rng(args.seed)
    for ep in range(1, args.max_epochs + 1):
        model.train()
        t0 = time.time()
        perm = rng.permutation(t_train)
        if args.epoch_fraction < 1.0:      # fresh random subset of ALL train timestamps each epoch
            perm = perm[:int(len(perm) * args.epoch_fraction)]
        tl, nb = 0.0, 0
        for i in range(0, len(perm), args.batch_size):
            tt = perm[i:i + args.batch_size]
            x = b.X[windows(tt, args.lookback)].to(dev, non_blocking=True)
            ev = b.event[tt].to(dev)
            m = b.mask["train"][tt].to(dev)
            lg = model(x, b.static.to(dev), b.poi.to(dev), A, nbr)
            loss = survival_nll(lg, ev, m, args.pos_weight)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            tl += loss.item()
            nb += 1
        vl, vb, vap, tv_, lgv_ = eval_split(model, b, "val", args, A, nbr, dev)
        # model selection on the training objective (weighted NLL when pos_weight != 1)
        sel = vl if args.pos_weight == 1.0 else survival_nll(lgv_, b.event[tv_], b.mask["val"][tv_], args.pos_weight).item()
        secs = time.time() - t0
        mem = torch.cuda.max_memory_allocated() / 2 ** 30 if dev.type == "cuda" else 0
        torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "epoch": ep, "val_loss": vl,
                    "args": {k: v for k, v in vars(args).items() if k != "cfg"}}, ck / f"epoch_{ep:03d}.pt")
        with log_path.open("a", newline="") as f:
            w = csv.writer(f)
            if new_log:
                w.writerow(["run", "variant", "epoch", "train_loss", "val_loss", "val_brier", "val_pr_auc",
                            "val_sel_loss", "secs", "gpu_mem_gb", "lookback", "hidden", "layers", "topk", "pos_weight",
                            "subsample", "poi", "weather"])
                new_log = False
            w.writerow([args.run, args.variant, ep, tl / nb, vl, vb, vap, sel, round(secs, 1), round(mem, 2),
                        args.lookback, args.hidden, args.layers, args.topk, args.pos_weight, args.subsample,
                        args.poi, not args.no_weather])
        print(f"[{args.run}] ep {ep:02d} train {tl / nb:.6f} val {vl:.6f} brier {vb:.7f} "
              f"pr_auc {vap:.4f} ({secs:.0f}s, {mem:.2f} GB)", flush=True)
        if sel < best - 1e-7:
            best, best_ep, bad = sel, ep, 0
        else:
            bad += 1
            if bad >= args.patience:
                break
    state = torch.load(ck / f"epoch_{best_ep:03d}.pt", weights_only=False)
    model.load_state_dict(state["model"])
    summary = {"run": args.run, "best_epoch": best_ep, "best_val_loss": best,
               "args": {k: v for k, v in vars(args).items() if k != "cfg"}}
    if not args.no_predict:
        lab = pd.read_parquet(results_dir(cfg).parent / "data" / "labels.parquet")
        vl, vb, vap, tv, lgv = eval_split(model, b, "val", args, A, nbr, dev)
        temp = fit_temperature(lgv, b.event[tv], b.mask["val"][tv])   # calibration on VAL only
        assert b.gi[tv].max() < pd.Timestamp(cfg["split"]["test"][0]), "calibration saw test data"
        tt = split_times(b, "test", args.lookback)
        lgt = predict_logits(model, b, tt, args, A, nbr, dev)
        lv, lt = lab[lab.split == "val"], lab[lab.split == "test"]
        for suffix, T in (("", 1.0), ("_ts", temp)):
            pv = rows_and_probs(b, lv, tv, lgv, T, cfg)
            pt = rows_and_probs(b, lt, tt, lgt, T, cfg)
            save_preds(cfg, args.run + suffix, pd.concat([lv, lt]),
                       {h: np.r_[pv[h], pt[h]] for h in pv})
        summary.update(temperature=temp, val_brier=vb, val_pr_auc=vap)
    (out / "sdgnn_runs").mkdir(exist_ok=True)
    (out / "sdgnn_runs" / f"{args.run}.json").write_text(json.dumps(summary, indent=2))
    done(f"SDGNN run {args.run}: best epoch {best_ep}, val loss {best:.6f}")
    return summary


def parser():
    p = argparse.ArgumentParser()
    c = load_config()["sdgnn"]
    p.add_argument("--run", required=True)
    p.add_argument("--variant", default="full", choices=["full", "static", "dynamic", "nograph"])
    p.add_argument("--lookback", type=int, default=c["lookback"])
    p.add_argument("--hidden", type=int, default=c["hidden"])
    p.add_argument("--layers", type=int, default=c["layers"])
    p.add_argument("--topk", type=int, default=c["topk"])
    p.add_argument("--batch-size", type=int, default=c["batch_size"])
    p.add_argument("--lr", type=float, default=c["lr"])
    p.add_argument("--weight-decay", type=float, default=c["weight_decay"])
    p.add_argument("--dropout", type=float, default=c["dropout"])
    p.add_argument("--max-epochs", type=int, default=c["max_epochs"])
    p.add_argument("--patience", type=int, default=c["patience"])
    p.add_argument("--pos-weight", type=float, default=1.0)
    p.add_argument("--subsample", type=float, default=1.0)
    p.add_argument("--epoch-fraction", type=float, default=1.0)
    p.add_argument("--poi", default=c["poi_variant"], choices=["poi8", "poi9"])
    p.add_argument("--no-weather", action="store_true")
    p.add_argument("--no-predict", action="store_true")
    p.add_argument("--seed", type=int, default=load_config()["seed"])
    return p


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    args = parser().parse_args(argv)
    args.cfg = load_config()
    return train(args)


if __name__ == "__main__":
    main()
