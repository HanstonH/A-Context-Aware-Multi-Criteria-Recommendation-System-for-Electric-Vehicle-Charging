"""Steps 1-2: station table, drivers, requests, candidate sets.  python -m src.run_build"""
from __future__ import annotations

import json
import sys

import numpy as np

from .choice_sets import build_candidates, context_features, sample_drivers, sample_requests
from .config import done, load_config, path, seed_everything
from .road import RoadGraph
from .stations import build_stations


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    rng = seed_everything(cfg["seed"])
    data = path(cfg, "data")
    res = path(cfg, "results")

    st, con, pf = build_stations(cfg)
    st.to_parquet(data / "stations.parquet", index=False)
    np.save(data / "p_free.npy", pf)
    done(f"stations: {len(st):,}; price known {st.price_known.mean():.1%}; "
         f"with DC {st.has_dc.mean():.1%}; no connector info {(~st.StationID.isin(con.StationID)).sum()}; "
         f"P(free) mean {pf.mean():.3f}")

    g = RoadGraph(cfg)
    drivers, places = sample_drivers(cfg, st, g, rng)
    req = sample_requests(cfg, drivers, places, rng)
    cand, fallback = build_candidates(cfg, st, con, pf, drivers, places, req, g)
    req["topup_requested"] = req.topup
    req.loc[req.request_id.isin(fallback), "topup"] = 0

    kept = cand.request_id.unique()
    req["has_set"] = req.request_id.isin(kept)
    ctx = context_features(req.soc.values, req.urgent.values, req.hour.values, req.weekend.values,
                           req.topup.values)
    for j, name in enumerate(cfg["simulator"]["context"]):
        req[f"c_{name}"] = ctx[:, j]
    req = req.merge(drivers[["driver_id", "split", "vehicle"]], on="driver_id")

    drivers.to_parquet(data / "drivers.parquet", index=False)
    places.to_parquet(data / "places.parquet", index=False)
    req.to_parquet(data / "requests.parquet", index=False)
    cand.to_parquet(data / "candidates.parquet", index=False)

    # normalisation of criteria from train requests only (for x = [-cost, -time] z-scores)
    tr = cand[cand.request_id.isin(req.request_id[req.split == "train"])]
    norm = {c: [float(tr[c].mean()), float(tr[c].std())] for c in ("cost_ntd", "time_min")}
    (data / "norm.json").write_text(json.dumps(norm, indent=1))

    per = cand.groupby("request_id").agg(m=("station", "size"), front=("layer", lambda s: (s == 0).sum()))
    stats = {
        "requests": int(len(req)), "requests_with_set": int(req.has_set.sum()),
        "dropped_share": float(1 - req.has_set.mean()),
        "dropped_by_vehicle": req.groupby("vehicle").has_set.apply(lambda s: float(1 - s.mean())).to_dict(),
        "topup_requested_share": float(req.topup_requested.mean()),
        "topup_share_after_fallback": float(req.topup[req.has_set].mean()),
        "topup_fallback_share": float(len(fallback) / max(req.topup_requested.sum(), 1)),
        "candidates_median": float(per.m.median()), "candidates_p10_p90": per.m.quantile([.1, .9]).tolist(),
        "pareto_front_median": float(per.front.median()),
        "pareto_front_p10_p90": per.front.quantile([.1, .9]).tolist(),
        "pareto_front_share_of_candidates": float((per.front / per.m).mean()),
        "pareto_front_size_1_share": float((per.front == 1).mean()),
        "criteria_median_by_mode": {
            m: cand[cand.request_id.isin(req.request_id[req.topup == t])][
                ["road_km", "drive_min", "wait_min", "charge_min", "time_min", "cost_ntd", "p_free"]
            ].median().round(2).to_dict() for m, t in (("topup", 1), ("park", 0))},
        "pareto_front_median_by_mode": {
            m: float(per.front[per.index.isin(req.request_id[req.topup == t])].median())
            for m, t in (("topup", 1), ("park", 0))},
        "norm": norm,
    }
    (res / "build_stats.json").write_text(json.dumps(stats, indent=1))
    done(f"requests {stats['requests_with_set']:,}/{stats['requests']:,} with >= 2 candidates; "
         f"median candidates {stats['candidates_median']:.0f}, median Pareto front {stats['pareto_front_median']:.0f}")
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
