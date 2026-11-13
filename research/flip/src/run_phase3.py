"""Phase 3 — weather (CODiS history) and POI / road graph (OSM).  Run:  python -m src.run_phase3

Produces:
  data/station_static.parquet   POI counts + dominant category (poi8, poi9), connector-type mix
  data/graph.npz                road distances [N,N] (m), kernel W, top-k neighbour lists
  data/weather_grid.npz         temp / rain [T,N] aligned causally to the grid
  results/phase3_*.csv          evidence for every data-driven choice
XGBoost +POI / +weather / +both reruns are deferred (python -m src.run_xgb_variants).
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from . import osm, weather
from .config import data_dir, done, load_config, path, results_dir, seed_everything
from .geo import haversine_matrix
from .grid import load_grid


def poi_radius(st: pd.DataFrame) -> tuple[float, pd.DataFrame]:
    """Radius from station density: median nearest-neighbour distance between stations,
    rounded to 50 m and clipped to a walkable 200-1000 m."""
    H = haversine_matrix(st.lat.values, st.lon.values, st.lat.values, st.lon.values) * 1000
    np.fill_diagonal(H, np.inf)
    nn = H.min(axis=1)
    q = pd.Series(nn).quantile([.1, .25, .5, .75, .9]).rename("nn_dist_m").to_frame()
    r = float(np.clip(round(np.median(nn) / 50) * 50, 200, 1000))
    return r, q


def connector_mix(cfg, st) -> pd.DataFrame:
    ct = pd.read_parquet(data_dir(cfg) / "connector_types.parquet")
    pv = ct.pivot_table(index="StationID", columns="ConnectorType", values="n", aggfunc="sum").fillna(0)
    top = pv.sum().sort_values(ascending=False).index[:6]
    frac = pv.div(pv.sum(axis=1), axis=0)
    out = frac[top].copy()
    out.columns = [f"ctype_{c}" for c in top]
    out["ctype_other"] = 1 - out.sum(axis=1)
    return out.reindex(st.StationID).fillna(0).reset_index()


def build_graph(cfg, st, D_road, snap):
    """Gaussian kernel on road distance, zeroed beyond a data-chosen cutoff; top-k lists."""
    finite = np.isfinite(D_road)
    np.fill_diagonal(finite, False)
    # cutoff: median over stations of road distance to their 8th nearest reachable station
    Dm = np.where(finite, D_road, np.inf)
    kth = np.sort(Dm, axis=1)[:, 7]
    cutoff = float(np.round(np.nanmedian(np.where(np.isfinite(kth), kth, np.nan)) / 100) * 100)
    within = finite & (D_road <= cutoff)
    sigma = float(np.std(D_road[within]))
    W = np.where(within, np.exp(-(D_road / sigma) ** 2), 0.0).astype(np.float32)
    # neighbour lists for dynamic attention: nearest by road distance, haversine fallback
    H = haversine_matrix(st.lat.values, st.lon.values, st.lat.values, st.lon.values) * 1000
    np.fill_diagonal(H, np.inf)
    Dk = np.where(np.isfinite(Dm), Dm, H * 10 + 1e7)       # road first, haversine only if unreachable
    order = np.argsort(Dk, axis=1)[:, :64].astype(np.int32)
    deg = (W > 0).sum(1)
    stats = dict(cutoff_m=cutoff, sigma_m=sigma, mean_degree=float(deg.mean()),
                 median_degree=float(np.median(deg)), isolated=int((deg == 0).sum()),
                 snap_median_m=float(np.median(snap)), snap_p95_m=float(np.quantile(snap, .95)),
                 frac_pairs_reachable_within_max=float(finite.mean()))
    np.savez_compressed(data_dir(cfg) / "graph.npz", D_road=D_road.astype(np.float32), W=W,
                        nbr_order=order, snap_m=snap.astype(np.float32))
    return stats


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config()
    seed_everything(cfg["seed"])
    out = results_dir(cfg)
    gi, st, A = load_grid(cfg)

    # ---------------- weather ----------------
    try:
        wd = data_dir(cfg) / "weather"
        if not (wd / "station_weather_assignment.parquet").exists():
            weather.build_weather(cfg, st)
        assign = pd.read_parquet(wd / "station_weather_assignment.parquet")
        assign.describe().to_csv(out / "phase3_weather_assignment_summary.csv")
        W = weather.align_to_grid(cfg, gi, st.StationID.tolist())
        np.savez_compressed(data_dir(cfg) / "weather_grid.npz", **W)
        cov = {k: float(np.isfinite(v).mean()) for k, v in W.items()}
        done(f"3.1 weather aligned to grid (lag {cfg['weather']['lag_minutes']} min, no future values); "
             f"coverage {cov}; median dist temp {assign.temp_dist_km.median():.2f} km, "
             f"rain {assign.rain_dist_km.median():.2f} km")
    except Exception as e:  # keep going, report as blocked
        (out / "phase3_weather_blocked.txt").write_text(repr(e), encoding="utf-8")
        print(f"!! weather blocked: {e!r}")
    lc = weather.live_check(cfg)
    (out / "phase3_cwa_live_check.json").write_text(json.dumps(lc, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"   CWA live endpoint check: {lc.get('status')} {lc.get('reason', '')}")

    # ---------------- POI ----------------
    if not (data_dir(cfg) / "osm" / "poi_points.parquet").exists():
        osm.extract_osm(cfg)
    r, nnq = poi_radius(st)
    nnq.to_csv(out / "phase3_station_nn_distance.csv")
    poi = osm.station_poi(cfg, st, r)
    cm = connector_mix(cfg, st)
    static = poi.merge(cm, on="StationID")
    static.to_parquet(data_dir(cfg) / "station_static.parquet", index=False)
    dist = pd.DataFrame({"poi8": poi.poi8.value_counts(), "poi9": poi.poi9.value_counts()}).fillna(0).astype(int)
    dist.to_csv(out / "phase3_poi_distribution.csv")
    print(dist.to_string())
    done(f"3.2 POI dominant category assigned (radius {r:.0f} m from median station NN distance "
         f"{nnq.loc[.5, 'nn_dist_m']:.0f} m); 8- and 9-category variants saved")

    # ---------------- road graph ----------------
    D_road, snap = osm.road_distances(cfg, st, cfg["graph"]["max_dijkstra_m"])
    stats = build_graph(cfg, st, D_road, snap)
    (out / "phase3_graph_stats.json").write_text(json.dumps(stats, indent=2))
    done(f"3.3 road-distance graph built from OSM ({stats})")


if __name__ == "__main__":
    main()
