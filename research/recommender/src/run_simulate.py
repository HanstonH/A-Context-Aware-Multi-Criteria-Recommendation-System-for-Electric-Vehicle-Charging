"""Step 3: synthetic users + logged sessions.  python -m src.run_simulate"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from .config import done, load_config, path, seed_everything
from .simulator import sample_users, simulate_choices
from .utility import criteria_x, load_norm


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    rng = seed_everything(cfg["seed"] + 1)
    data, res = path(cfg, "data"), path(cfg, "results")
    drivers = pd.read_parquet(data / "drivers.parquet")
    req = pd.read_parquet(data / "requests.parquet")
    cand = pd.read_parquet(data / "candidates.parquet")
    assert cand.request_id.is_monotonic_increasing
    X = criteria_x(cand, load_norm(data))

    users = sample_users(cfg, drivers, rng)
    sess = simulate_choices(cfg, users, req, cand, X, rng)
    users.to_parquet(data / "users_true.parquet", index=False)
    sess.to_parquet(data / "sessions.parquet", index=False)

    ch = sess[sess.chosen]
    n_cards = sess.groupby("request_id").size()
    stats = {
        "users_by_split_type": users.groupby(["split", "type"]).size().unstack(fill_value=0).to_dict("index"),
        "sessions": int(sess.request_id.nunique()),
        "cards_per_session": n_cards.value_counts().sort_index().to_dict(),
        "chosen_slot_share": ch.slot.value_counts(normalize=True).sort_index().round(3).to_dict(),
        "outlier_share": float(ch.outlier.mean()),
        "scale_median_by_split": users.groupby("split").scale.median().round(2).to_dict(),
    }
    (res / "simulate_stats.json").write_text(json.dumps(stats, indent=1, default=str))
    done(f"{len(users):,} users, {stats['sessions']:,} sessions")
    print(json.dumps(stats, indent=1, default=str))


if __name__ == "__main__":
    main()
