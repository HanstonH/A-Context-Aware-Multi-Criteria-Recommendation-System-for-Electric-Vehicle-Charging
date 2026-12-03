"""Step 2: drivers, requests and candidate sets (preference-free).

Driver = vehicle + a few habitual places. Request = (place, SoC, hour, day-type, urgent, mode).
Mode: quick top-up (DC only; time = drive + wait + charge) or park & charge (AC + DC;
time = drive + wait, charging happens while parked).
Candidate = station that passes the hard filter, with raw criteria and its Pareto layer.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .road import RoadGraph

SPLITS = ("train", "val", "test", "ood")


def pareto_layers(F: np.ndarray) -> np.ndarray:
    """Non-dominated sorting for minimisation. F [n, d] -> layer per row (0 = Pareto front).
    Exact duplicates share a layer."""
    n = len(F)
    layer = np.full(n, -1)
    rest = np.arange(n)
    L = 0
    while len(rest):
        G = F[rest]
        le = (G[:, None, :] <= G[None, :, :]).all(-1)
        lt = (G[:, None, :] < G[None, :, :]).any(-1)
        dominated = (le & lt).any(0)               # column j dominated by some row i
        front = rest[~dominated]
        layer[front] = L
        rest = rest[dominated]
        L += 1
    return layer


def sample_drivers(cfg, st: pd.DataFrame, g: RoadGraph, rng) -> tuple[pd.DataFrame, pd.DataFrame]:
    veh = cfg["vehicles"]
    share = np.array([v["share"] for v in veh], float)
    share /= share.sum()
    rows, places = [], []
    did = 0
    k = cfg["drivers"]["places"]
    off = cfg["drivers"]["place_offset_km"] * 1000
    for split in SPLITS:
        for _ in range(cfg["drivers"]["n"][split]):
            v = rng.choice(len(veh), p=share)
            rows.append((did, split, veh[v]["name"]))
            anchor = rng.integers(len(st))                  # home area weighted by station density
            for p in range(k):
                a = anchor if p == 0 else rng.integers(len(st)) if rng.random() < 0.3 else anchor
                lat = st.lat.values[a] + rng.normal(0, off) / 111_000
                lon = st.lon.values[a] + rng.normal(0, off) / (111_000 * np.cos(np.radians(lat)))
                places.append((did, p, lat, lon))
            did += 1
    drivers = pd.DataFrame(rows, columns=["driver_id", "split", "vehicle"])
    pl = pd.DataFrame(places, columns=["driver_id", "place", "lat", "lon"])
    node, snap = g.snap(pl.lat.values, pl.lon.values)
    pl["node"] = node
    pl["lat"], pl["lon"] = g.lat[node], g.lon[node]
    pl["snap_m"] = snap
    return drivers, pl


def context_features(soc, urgent, hour, weekend, topup) -> np.ndarray:
    """[low_soc, urgent, peak, weekend, topup]; low_soc ramps 0 -> 1 as SoC falls 30% -> 5%."""
    low = np.clip((0.30 - soc) / 0.25, 0, 1)
    peak = (~weekend.astype(bool)) & (((hour >= 7) & (hour < 9)) | ((hour >= 17) & (hour < 20)))
    return np.column_stack([low, urgent, peak, weekend, topup]).astype(float)


def sample_requests(cfg, drivers, places, rng) -> pd.DataFrame:
    tc = cfg["trip"]
    n_s = cfg["drivers"]["sessions"]
    n = len(drivers) * n_s
    req = pd.DataFrame({
        "driver_id": np.repeat(drivers.driver_id.values, n_s),
        "session": np.tile(np.arange(n_s), len(drivers)),
    })
    req["place"] = rng.choice(cfg["drivers"]["places"], size=n, p=[0.5, 0.3, 0.2][:cfg["drivers"]["places"]])
    req["soc"] = rng.uniform(*tc["soc_range"], size=n)
    req["hour"] = rng.integers(tc["hour_range"][0], tc["hour_range"][1] + 1, size=n)
    req["weekend"] = (rng.random(n) < tc["weekend_share"]).astype(int)
    p_urg = tc["urgent_base"] + tc["urgent_low_soc"] * (req.soc < 0.15)
    req["urgent"] = (rng.random(n) < p_urg).astype(int)
    p_top = tc["topup_base"] + tc["topup_low_soc"] * (req.soc < 0.20)
    req["topup"] = ((rng.random(n) < p_top) | (req.urgent == 1)).astype(int)
    req.insert(0, "request_id", np.arange(n))
    return req


def build_candidates(cfg, st, con, pf, drivers, places, req, g: RoadGraph) -> pd.DataFrame:
    tc = cfg["trip"]
    kw = {int(k): float(v) for k, v in cfg["power_kw"].items()}
    veh = {v["name"]: v for v in cfg["vehicles"]}
    radius = tc["radius_km"] * 1000

    # station power available to each vehicle type (0 = no compatible plug), all plugs / DC only
    sid2idx = dict(zip(st.StationID, st.idx))
    station_kw = {}
    for name, v in veh.items():
        c = con[con.ctype.isin(v["plugs"])].copy()
        c["kw"] = [min(kw[p], v["max_dc_kw"] if p == 2 else v["max_ac_kw"]) for p in c.power]
        for mode, cc in (("park", c), ("topup", c[c.power == 2])):
            best = cc.groupby("StationID").kw.max()
            arr = np.zeros(len(st))
            arr[[sid2idx[s] for s in best.index]] = best.values
            station_kw[(name, mode)] = arr

    s_node, s_snap = g.snap(st.lat.values, st.lon.values)
    print(f"  road distances for {len(places):,} places ...", flush=True)
    D = g.distances(places.node.values, s_node, limit_m=radius) + s_snap[None, :]   # [P, N] m
    pkey = {(d, p): i for i, (d, p) in enumerate(zip(places.driver_id, places.place))}
    dveh = dict(zip(drivers.driver_id, drivers.vehicle))

    arr_hour_of = lambda hour, drive_min: (hour + (drive_min // 60).astype(int)) % 24  # noqa: E731
    out, fallback = [], []
    for r in req.itertuples(index=False):
        v = veh[dveh[r.driver_id]]
        dist = D[pkey[(r.driver_id, r.place)]]
        rng_m = r.soc * v["capacity_kwh"] / v["kwh_per_km"] * tc["safety_factor"] * 1000
        reach = np.isfinite(dist) & (dist <= min(radius, rng_m))
        drive_all = dist / 1000 / tc["speed_kmh"] * 60
        modes = ("topup", "park") if r.topup else ("park",)
        for mode in modes:                    # top-up with < 2 DC options falls back to park & charge
            skw = station_kw[(v["name"], mode)]
            ok = reach & (skw > 0)
            ok[ok] &= pf[np.where(ok)[0], r.weekend, arr_hour_of(r.hour, drive_all[ok])] >= tc["min_p_free"]
            idx = np.where(ok)[0]
            if len(idx) >= 2:
                break
        if len(idx) < 2:
            continue
        if r.topup and mode == "park":
            fallback.append(r.request_id)
        idx = idx[np.argsort(dist[idx])][: tc["max_candidates"]]
        road_km = dist[idx] / 1000
        drive_min = drive_all[idx]
        p_free = pf[idx, r.weekend, arr_hour_of(r.hour, drive_min)]
        energy = max(tc["target_soc"] - r.soc, 0) * v["capacity_kwh"]
        charge_min = energy / skw[idx] * 60
        wait_min = (1 - p_free) * tc["wait_if_busy_min"]
        time_min = drive_min + wait_min + (charge_min if mode == "topup" else 0)
        cost = energy * st.price_kwh.values[idx] + st.parking_per_h.values[idx] * charge_min / 60
        layer = pareto_layers(np.column_stack([cost, time_min]))
        out.append(pd.DataFrame({
            "request_id": r.request_id, "station": idx, "road_km": road_km, "drive_min": drive_min,
            "wait_min": wait_min, "charge_min": charge_min, "time_min": time_min,
            "cost_ntd": cost, "p_free": p_free, "kw": skw[idx], "energy_kwh": energy, "layer": layer,
        }))
    return pd.concat(out, ignore_index=True), np.array(fallback, dtype=int)
