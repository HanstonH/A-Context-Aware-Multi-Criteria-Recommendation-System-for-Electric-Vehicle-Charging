"""Config loading and shared helpers (paths, seeds, horizons)."""
from __future__ import annotations

import os
import random
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]          # research/flip
CONFIG_PATH = ROOT / "config.yaml"


def load_config() -> dict:
    """FLIP_HORIZONS="15,30,60" switches to a multi-horizon run that never touches the
    15-min artefacts: horizons are overridden, labels go to data/labels_h15-30-60.parquet
    and every output (preds, checkpoints, runs, metrics) goes to results/mh/."""
    with CONFIG_PATH.open(encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg.setdefault("labels_file", "labels.parquet")
    hz = os.environ.get("FLIP_HORIZONS")
    if hz:
        hs = sorted(int(x) for x in hz.split(","))
        cfg["horizons_minutes"] = hs
        cfg["labels_file"] = "labels_h" + "-".join(map(str, hs)) + ".parquet"
        cfg["paths"]["results"] = str(Path(cfg["paths"]["results"]) / "mh")
    return cfg


def labels_path(cfg: dict) -> Path:
    return data_dir(cfg) / cfg.get("labels_file", "labels.parquet")


def path(cfg: dict, key: str) -> Path:
    p = Path(cfg["paths"][key])
    return p if p.is_absolute() else (ROOT / p).resolve()


def data_dir(cfg: dict) -> Path:
    d = path(cfg, "data")
    d.mkdir(parents=True, exist_ok=True)
    return d


def results_dir(cfg: dict) -> Path:
    d = path(cfg, "results")
    d.mkdir(parents=True, exist_ok=True)
    return d


def horizon_steps(cfg: dict) -> dict[int, int]:
    """{horizon_minutes: n_grid_steps}. Horizons must be multiples of the interval."""
    iv = int(cfg["interval_minutes"])
    out = {}
    for h in cfg["horizons_minutes"]:
        assert h % iv == 0, f"horizon {h} not a multiple of interval {iv}"
        out[int(h)] = h // iv
    return out


def max_steps(cfg: dict) -> int:
    return max(horizon_steps(cfg).values())


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    try:
        import torch

        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    except ImportError:
        pass


def done(msg: str) -> None:
    print(f"✅ {msg}", flush=True)
