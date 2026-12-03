"""Config loading and path helpers."""
from __future__ import annotations

import random
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]          # research/recommender


def load_config() -> dict:
    with (ROOT / "config.yaml").open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def path(cfg: dict, key: str) -> Path:
    p = Path(cfg["paths"][key])
    p = p if p.is_absolute() else (ROOT / p).resolve()
    if key in ("data", "results"):
        p.mkdir(parents=True, exist_ok=True)
    return p


def sim_dir(cfg: dict, seed: int) -> Path:
    d = path(cfg, "data") / "sim" / str(seed)
    d.mkdir(parents=True, exist_ok=True)
    return d


def seed_everything(seed: int) -> np.random.Generator:
    random.seed(seed)
    np.random.seed(seed)
    try:
        import torch
        torch.manual_seed(seed)
    except ImportError:
        pass
    return np.random.default_rng(seed)


def done(msg: str) -> None:
    print(f"[ok] {msg}", flush=True)
