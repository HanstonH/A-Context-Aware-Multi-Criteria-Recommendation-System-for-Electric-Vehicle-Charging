"""Export the data the browser demo needs (demo/data.json):

  - preset start points (public landmarks) with OSM road distances to every station within 15 km
  - those stations: name, position, price, parking, best kW per vehicle x mode, P(free) [2 x 24]
  - the Bayesian MNL population fit (seed 42 train users): z0, Wc, log_s0, beta, Sigma
  - normalisation, vehicles, trip rules, simulator settings (for the "simulated driver" mode)

Run: python -m src.export_demo
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .bayes_mnl import BayesMNL
from .config import load_config, path
from .dataset import load_sessions
from .road import RoadGraph
from .stations import _latest_jsons, _load, connectors
from .utility import load_norm

ORIGINS = [  # name, lat, lon
    ("Taipei Main Station", 25.0478, 121.5170),
    ("Taipei 101 (Xinyi)", 25.0340, 121.5645),
    ("Banqiao Station", 25.0143, 121.4637),
    ("Taoyuan HSR Station", 25.0130, 121.2150),
    ("Hsinchu Science Park", 24.7810, 121.0060),
    ("Taichung HSR Station", 24.1120, 120.6160),
    ("Tainan Station", 22.9970, 120.2130),
    ("Kaohsiung Zuoying Station", 22.6870, 120.3080),
]


def station_names(cfg) -> dict:
    out = {}
    for p in _latest_jsons(path(cfg, "station_json")):
        for s in _load(p).get("Stations", []):
            nm = (s.get("StationName") or {}).get("Zh_tw") or (s.get("StationName") or {}).get("En")
            if nm:
                out[s["StationID"]] = nm
    return out


def main():
    cfg = load_config()
    data = path(cfg, "data")
    st = pd.read_parquet(data / "stations.parquet")
    pf = np.load(data / "p_free.npy")
    con = connectors(cfg)
    con = con[con.StationID.isin(st.StationID)]
    names = station_names(cfg)
    kw = {int(k): float(v) for k, v in cfg["power_kw"].items()}
    sid2idx = dict(zip(st.StationID, st.idx))

    # best kW per station for each vehicle x mode (0 = no compatible plug)
    kwtab = {}
    for v in cfg["vehicles"]:
        c = con[con.ctype.isin(v["plugs"])].copy()
        c["kw"] = [min(kw[p], v["max_dc_kw"] if p == 2 else v["max_ac_kw"]) for p in c.power]
        for mode, cc in (("park", c), ("topup", c[c.power == 2])):
            arr = np.zeros(len(st))
            best = cc.groupby("StationID").kw.max()
            arr[[sid2idx[s] for s in best.index]] = best.values
            kwtab[(v["name"], mode)] = arr

    g = RoadGraph(cfg)
    radius = cfg["trip"]["radius_km"] * 1000
    o_node, o_snap = g.snap([o[1] for o in ORIGINS], [o[2] for o in ORIGINS])
    s_node, s_snap = g.snap(st.lat.values, st.lon.values)
    D = g.distances(o_node, s_node, limit_m=radius) + s_snap[None, :] + o_snap[:, None]

    origins, used = [], set()
    for i, (nm, _, _) in enumerate(ORIGINS):
        idx = np.where(D[i] <= radius)[0]
        used.update(idx.tolist())
        origins.append({"name": nm, "lat": round(float(g.lat[o_node[i]]), 5), "lon": round(float(g.lon[o_node[i]]), 5),
                        "st": [[int(j), round(float(D[i, j]) / 1000, 2)] for j in idx]})
        print(f"  {nm}: {len(idx)} stations within 15 km")

    stations = {}
    for j in sorted(used):
        r = st.iloc[j]
        stations[int(j)] = {
            "name": names.get(r.StationID, r.StationID), "lat": round(float(r.lat), 5), "lon": round(float(r.lon), 5),
            "city": r.city, "price": round(float(r.price_kwh), 2), "priceKnown": bool(r.price_known),
            "park": round(float(r.parking_per_h), 1),
            "kw": {f"{v['name']}|{m}": float(kwtab[(v["name"], m)][j]) for v in cfg["vehicles"] for m in ("park", "topup")},
            "pf": np.round(pf[j], 2).tolist(),
        }

    ds = load_sessions(cfg, cfg["seed"])
    bayes = BayesMNL().fit(ds.subset(ds.split == "train"))
    model = {"z0": bayes.z0.tolist(), "Wc": bayes.Wc.numpy().tolist(), "log_s0": float(bayes.log_s0),
             "beta": bayes.beta.tolist() + [0.0], "Sigma": bayes.Sigma.numpy().tolist(),
             "context": cfg["simulator"]["context"]}
    print("  model:", json.dumps(model)[:300])

    out = {"origins": origins, "stations": stations, "model": model, "norm": load_norm(data),
           "vehicles": cfg["vehicles"], "trip": cfg["trip"], "sim": cfg["simulator"],
           "source": "TDX stations/rates, OSM roads, flip availability history Jul-Aug 2026; model fit on 600 simulated train drivers (seed 42)"}
    dst = path(cfg, "data").parent / "demo" / "data.json"
    dst.parent.mkdir(exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  wrote {dst} ({dst.stat().st_size / 1e6:.2f} MB, {len(stations)} stations)")


if __name__ == "__main__":
    main()
