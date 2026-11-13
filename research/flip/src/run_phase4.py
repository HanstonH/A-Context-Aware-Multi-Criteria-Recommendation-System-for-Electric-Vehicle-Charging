"""Phase 4 — SDGNN: tuning on validation, ablations, POI-9 / weighted variants, attention.
Run:  python -m src.run_phase4            (all steps; finished runs are skipped)
"""
from __future__ import annotations

import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch

from .config import done, horizon_steps, load_config, results_dir, seed_everything
from .evaluate import evaluate_all
from .sdgnn import SDGNN, normalized_adjacency
from .sdgnn_data import split_times, windows
from . import train_sdgnn as T


def run(argv: list[str]) -> dict:
    name = argv[argv.index("--run") + 1]
    p = results_dir(load_config()) / "sdgnn_runs" / f"{name}.json"
    if p.exists():
        print(f"   (skip {name}: already trained)")
        return json.loads(p.read_text())
    return T.main(argv)


def cfg_args(c: dict) -> list[str]:
    return ["--lookback", str(c["lookback"]), "--hidden", str(c["hidden"]), "--layers", str(c["layers"]),
            "--topk", str(c["topk"])]


TOL = 0.001   # configs within 0.1% of the best validation loss count as ties -> cheapest wins


def _cost(c):
    return (c["lookback"] * c["layers"] * c["hidden"] * (c["topk"] + 4), c["lookback"], c["hidden"])


def pick(results: dict) -> dict:
    lo = min(v[0] for v in results.values())
    ties = [v[1] for v in results.values() if v[0] <= lo * (1 + TOL)]
    return min(ties, key=_cost)


def tune(cfg, subsample: float, max_epochs: int) -> dict:
    """Coordinate search on validation loss: lookback -> hidden -> layers -> top-k.
    Among configs within TOL of the best loss, the cheapest is kept (parsimony)."""
    s = cfg["sdgnn"]
    best = dict(lookback=s["lookback"], hidden=s["hidden"], layers=s["layers"], topk=s["topk"])
    grid = {"lookback": [4, 8, 16], "hidden": [32, 64], "layers": [1, 2], "topk": [4, 8, 16]}
    results = {}

    def key(c):
        return f"tune_L{c['lookback']}_d{c['hidden']}_l{c['layers']}_k{c['topk']}"

    for param, values in grid.items():
        for v in values:
            c = dict(best, **{param: v})
            k = key(c)
            if k not in results:
                r = run(["--run", k, "--variant", "full", *cfg_args(c), "--subsample", str(subsample),
                         "--max-epochs", str(max_epochs), "--patience", "3", "--no-predict"])
                results[k] = (r["best_val_loss"], c)
        best = pick(results)
        print(f"   tuning after {param}: best={best}", flush=True)
    tab = pd.DataFrame([dict(run=k, val_loss=v[0], **v[1]) for k, v in results.items()]).sort_values("val_loss")
    tab.to_csv(results_dir(cfg) / "sdgnn_tuning.csv", index=False)
    return best


def peak_hours(cfg) -> tuple[int, int]:
    lab = pd.read_parquet(results_dir(cfg).parent / "data" / "labels.parquet")
    tr = lab[lab.split == "train"]
    h = list(horizon_steps(cfg))[0]
    rate = tr.groupby(tr.ts.dt.hour)[f"flip_{h}"].mean()
    rate.to_csv(results_dir(cfg) / "flip_rate_by_hour_train.csv")
    morning = int(rate.loc[5:11].idxmax())
    evening = int(rate.loc[16:22].idxmax())
    return morning, evening


@torch.no_grad()
def attention_figure(cfg, run_name: str, morning: int, evening: int):
    """Mean learned dynamic attention (last graph layer, last lookback step) on test days
    at the morning vs evening peak hour, for the busiest metro area."""
    info = json.loads((results_dir(cfg) / "sdgnn_runs" / f"{run_name}.json").read_text())
    a = info["args"]
    args = T.parser().parse_args(["--run", run_name])
    for k, v in a.items():
        setattr(args, k, v)
    args.cfg = cfg
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    b = T.get_bundle(cfg, args.poi, not args.no_weather)
    K = max(horizon_steps(cfg).values())
    model = SDGNN(b.X.shape[-1], b.static.shape[-1], b.n_poi, args.hidden, args.layers, K, args.variant,
                  args.dropout).to(dev)
    st = torch.load(results_dir(cfg) / "checkpoints" / run_name / f"epoch_{info['best_epoch']:03d}.pt",
                    weights_only=False)
    model.load_state_dict(st["model"])
    model.eval()
    A = normalized_adjacency(torch.from_numpy(b.W)).to(dev)
    nbr = torch.from_numpy(b.nbr_order[:, :args.topk]).long().to(dev)
    tt = split_times(b, "test", args.lookback)
    hours = b.gi[tt].hour
    maps = {}
    for label, hr in (("morning", morning), ("evening", evening)):
        sel = tt[(hours == hr) & (b.gi[tt].minute == 0)]
        acc = None
        for i in range(0, len(sel), args.batch_size):
            x = b.X[windows(sel[i:i + args.batch_size], args.lookback)].to(dev)
            model(x, b.static.to(dev), b.poi.to(dev), A, nbr, keep_attn=True)
            att = model.layers[-1].last_attn                     # [B*L, N, k]
            att = att.reshape(len(x), args.lookback, *att.shape[1:])[:, -1].sum(0).cpu().numpy()
            acc = att if acc is None else acc + att
        maps[label] = acc / len(sel)
    stt = b.st
    city = stt.city.value_counts().idxmax()
    busy = pd.read_parquet(results_dir(cfg).parent / "data" / "station_busy.parquet")
    idx = np.where((stt.city == city).values & busy.busy.values)[0]
    nb = b.nbr_order[:, :args.topk]
    fig, ax = plt.subplots(1, 3, figsize=(18, 6))
    for j, label in enumerate(("morning", "evening")):
        A_ = maps[label]
        ax[j].scatter(stt.lon[stt.city == city], stt.lat[stt.city == city], s=3, c="lightgrey")
        for i in idx:
            for r in range(nb.shape[1]):
                jn = nb[i, r]
                w = A_[i, r]
                ax[j].plot([stt.lon[i], stt.lon[jn]], [stt.lat[i], stt.lat[jn]], c="C3" if j == 0 else "C0",
                           alpha=float(min(1, w * 1.5)), lw=0.5 + 3 * w)
        ax[j].scatter(stt.lon[idx], stt.lat[idx], s=10, c="k")
        hr = morning if label == "morning" else evening
        ax[j].set_title(f"{label} peak {hr:02d}:00 — mean attention, busiest stations in {city}")
    diff = (maps["evening"] - maps["morning"])[idx]
    ax[2].hist(diff.ravel(), bins=60)
    ax[2].set_title("evening − morning attention weight (busiest stations' edges)")
    fig.tight_layout()
    p = results_dir(cfg) / "attention_morning_vs_evening.png"
    fig.savefig(p, dpi=120)
    ent = {k: float(np.mean(-(v * np.log(v + 1e-12)).sum(1))) for k, v in maps.items()}
    top1 = {k: float(np.mean(v.max(1))) for k, v in maps.items()}
    stats = dict(city=city, morning_hour=morning, evening_hour=evening, mean_entropy=ent, mean_top1_weight=top1,
                 mean_abs_diff_busiest=float(np.abs(diff).mean()))
    (results_dir(cfg) / "attention_stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False))
    np.savez_compressed(results_dir(cfg) / "attention_maps.npz", **maps)
    return stats


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    seed_everything(cfg["seed"])
    out = results_dir(cfg)
    sub = float(sys.argv[sys.argv.index("--tune-subsample") + 1]) if "--tune-subsample" in sys.argv else 0.5
    best = tune(cfg, subsample=sub, max_epochs=15)
    (out / "sdgnn_best_config.json").write_text(json.dumps(best, indent=2))
    done(f"4.9 tuned on validation (subsample {sub} of train timestamps): {best}")
    # final runs: all training timestamps, each epoch = fresh random third of them
    a = cfg_args(best) + ["--epoch-fraction", "0.33"]
    run(["--run", "sdgnn_full", "--variant", "full", *a])
    done("4.1-4.8 full SDGNN trained (checkpoints every epoch, log in results/sdgnn_log.csv)")
    for v in ("nograph", "static", "dynamic"):
        run(["--run", f"sdgnn_{v}", "--variant", v, *a])
    done("ablations trained: no graph / static only / dynamic only")
    run(["--run", "sdgnn_full_poi9", "--variant", "full", *a, "--poi", "poi9"])
    done("POI 9-category variant trained")
    lab = pd.read_parquet(out.parent / "data" / "labels.parquet")
    tr = lab[lab.split == "train"]
    h = list(horizon_steps(cfg))[0]
    pw = float(np.sqrt((1 - tr[f"flip_{h}"].mean()) / tr[f"flip_{h}"].mean()))
    run(["--run", "sdgnn_full_pw", "--variant", "full", *a, "--pos-weight", f"{pw:.2f}"])
    done(f"class-weighted variant trained (pos_weight = sqrt(neg/pos) = {pw:.2f}) + temperature scaling")
    names = ["historical", "xgb_base", "sdgnn_nograph", "sdgnn_static", "sdgnn_dynamic", "sdgnn_full",
             "sdgnn_full_ts", "sdgnn_full_poi9", "sdgnn_full_pw", "sdgnn_full_pw_ts"]
    res = evaluate_all(cfg, names)
    res.to_csv(out / "phase4_metrics.csv", index=False)
    print(res.round(5).to_string(index=False))
    m, e = peak_hours(cfg)
    stats = attention_figure(cfg, "sdgnn_full", m, e)
    done(f"attention figure saved (morning {m:02d}:00 vs evening {e:02d}:00): {stats}")


if __name__ == "__main__":
    main()
