"""Historical weather from CWA CODiS + optional live check of CWA Open Data.

Field paths below were confirmed from real responses saved in data/weather/raw/:
  station list : POST https://codis.cwa.gov.tw/api/station_list
                 -> data[i].stationAttribute in {cwb, agr, auto}; data[i].item[j] has
                    stationID, latitude, longitude, stationStartDate, stationEndDate
  hourly data  : POST https://codis.cwa.gov.tw/api/station (form, type=report_date)
                 -> data[0].dts[k].DataTime (local, end of hour; '23:59' = 24:00),
                    .AirTemperature.Instantaneous (degC),
                    .Precipitation.Accumulation (mm in that hour; NOT since midnight;
                    -9.8 = trace, other negatives = missing/instrument codes)
Station types: 46xxxx = cwb (stn_type 'cwb'), C0xxxx = auto with temperature
('auto_C0'), C1xxxx = rain gauge only ('auto_C1').
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from .config import data_dir, done, load_config
from .geo import haversine_matrix

CODIS = "https://codis.cwa.gov.tw/api"
OPENDATA = "https://opendata.cwa.gov.tw/api/v1/rest/datastore/{dataset_id}"


def _wdir(cfg) -> Path:
    d = data_dir(cfg) / "weather"
    (d / "raw" / "codis").mkdir(parents=True, exist_ok=True)
    return d


def station_list(cfg) -> pd.DataFrame:
    raw = _wdir(cfg) / "raw" / "station_list.json"
    if not raw.exists():
        r = requests.post(f"{CODIS}/station_list", timeout=60)
        r.raise_for_status()
        raw.write_text(r.text, encoding="utf-8")
    body = json.loads(raw.read_text(encoding="utf-8"))
    rows = []
    for grp in body["data"]:
        for it in grp["item"]:
            sid = it["stationID"]
            if grp["stationAttribute"] == "cwb":
                st, has_t = "cwb", True
            elif sid.startswith("C0"):
                st, has_t = "auto_C0", True
            elif sid.startswith("C1"):
                st, has_t = "auto_C1", False
            else:
                continue  # agricultural stations: different network, skipped
            rows.append(dict(wid=sid, stn_type=st, has_temp=has_t, lat=it["latitude"],
                             lon=it["longitude"], start=it.get("stationStartDate") or "",
                             end=it.get("stationEndDate") or "", name=it.get("stationName")))
    df = pd.DataFrame(rows)
    g0 = cfg["grid_start"][:10]
    g1 = cfg["grid_end"][:10]
    active = (df.start <= g0) & ((df.end == "") | (df.end >= g1))
    return df[active].reset_index(drop=True)


def fetch_station(cfg, wid: str, stn_type: str, sess: requests.Session, chunk_days: int = 30) -> list[Path]:
    """CODiS rejects ranges longer than ~31 days ('Invalid time range'), so fetch in chunks."""
    g0 = pd.Timestamp(cfg["grid_start"][:10]) - pd.Timedelta(days=1)   # 1 day warm-up for lagged values
    g1 = pd.Timestamp(cfg["grid_end"][:10])
    paths = []
    s = g0
    while s <= g1:
        e = min(s + pd.Timedelta(days=chunk_days - 1), g1)
        out = _wdir(cfg) / "raw" / "codis" / f"{wid}_{s:%Y%m%d}.json"
        paths.append(out)
        if not (out.exists() and out.stat().st_size > 100):
            form = {"date": f"{s:%Y-%m-%d}T00:00:00.000+08:00", "type": "report_date", "stn_ID": wid,
                    "stn_type": stn_type, "more": "", "start": f"{s:%Y-%m-%d}T00:00:00",
                    "end": f"{e:%Y-%m-%d}T23:59:59", "item": ""}
            txt = "null"
            for attempt in range(4):
                try:
                    r = sess.post(f"{CODIS}/station", data=form, timeout=180)
                    if r.status_code == 200 and r.text.strip() not in ("", "null") \
                            and json.loads(r.text).get("code") == 200:
                        txt = r.text
                        break
                except (requests.RequestException, ValueError):
                    pass
                time.sleep(2 * (attempt + 1))
            out.write_text(txt, encoding="utf-8")
            time.sleep(0.2)
        s = e + pd.Timedelta(days=1)
    return paths


def _clean_precip(v):
    if v is None:
        return np.nan
    if v == -9.8:
        return 0.0          # trace (<0.1 mm) -> 0
    if v < 0:
        return np.nan
    return float(v)


def _clean_temp(v):
    if v is None or v < -50 or v > 60:
        return np.nan
    return float(v)


def parse_station(path: Path) -> pd.DataFrame:
    txt = path.read_text(encoding="utf-8")
    if txt.strip() == "null":
        return pd.DataFrame(columns=["obs_time", "temp", "rain"])
    body = json.loads(txt)
    if not body.get("data"):
        return pd.DataFrame(columns=["obs_time", "temp", "rain"])
    rows = []
    for x in body["data"][0]["dts"]:
        dt = x["DataTime"]
        if dt.endswith("23:59:00"):
            ts = pd.Timestamp(dt[:10]) + pd.Timedelta(days=1)
        else:
            ts = pd.Timestamp(dt)
        rows.append((ts, _clean_temp((x.get("AirTemperature") or {}).get("Instantaneous")),
                     _clean_precip((x.get("Precipitation") or {}).get("Accumulation"))))
    return pd.DataFrame(rows, columns=["obs_time", "temp", "rain"])


def build_weather(cfg=None, stations: pd.DataFrame | None = None, n_candidates: int = 3,
                  min_coverage: float = 0.8) -> pd.DataFrame:
    """Fetch CODiS history for the nearest candidates of every charging station and
    pick, per variable, the nearest weather station with >= min_coverage hourly data."""
    cfg = cfg or load_config()
    wl = station_list(cfg)
    if stations is None:
        stations = pd.read_parquet(data_dir(cfg) / "stations.parquet")
    st = stations[["StationID", "lat", "lon"]].dropna()
    tcand = wl[wl.has_temp].reset_index(drop=True)
    rcand = wl.reset_index(drop=True)
    Dt = haversine_matrix(st.lat.values, st.lon.values, tcand.lat.values, tcand.lon.values)
    Dr = haversine_matrix(st.lat.values, st.lon.values, rcand.lat.values, rcand.lon.values)
    it = np.argsort(Dt, axis=1)[:, :n_candidates]
    ir = np.argsort(Dr, axis=1)[:, :n_candidates]
    need = pd.concat([tcand.iloc[np.unique(it)], rcand.iloc[np.unique(ir)]]).drop_duplicates("wid")
    print(f"weather stations to fetch: {len(need)}", flush=True)
    sess = requests.Session()
    obs = {}
    for i, row in enumerate(need.itertuples()):
        ps = fetch_station(cfg, row.wid, row.stn_type, sess)
        obs[row.wid] = pd.concat([parse_station(p) for p in ps], ignore_index=True) \
            .drop_duplicates("obs_time").sort_values("obs_time")
        if (i + 1) % 50 == 0:
            print(f"  fetched {i + 1}/{len(need)}", flush=True)
    n_hours = int((pd.Timestamp(cfg["grid_end"]) - pd.Timestamp(cfg["grid_start"])).total_seconds() // 3600)

    def cov(wid, col):
        o = obs.get(wid)
        return 0.0 if o is None or o.empty else o[col].notna().sum() / n_hours

    assign = []
    for k, srow in enumerate(st.itertuples()):
        rec = {"StationID": srow.StationID}
        for var, cand, idx, D in (("temp", tcand, it, Dt), ("rain", rcand, ir, Dr)):
            chosen = None
            for j in idx[k]:
                wid = cand.wid.iloc[j]
                if cov(wid, var) >= min_coverage:
                    chosen = (wid, D[k, j])
                    break
            rec[f"{var}_wid"] = chosen[0] if chosen else None
            rec[f"{var}_dist_km"] = chosen[1] if chosen else np.nan
        assign.append(rec)
    assign = pd.DataFrame(assign)
    hourly = pd.concat([o.assign(wid=w) for w, o in obs.items() if not o.empty], ignore_index=True)
    wd = _wdir(cfg)
    assign.to_parquet(wd / "station_weather_assignment.parquet", index=False)
    hourly.to_parquet(wd / "weather_hourly.parquet", index=False)
    done(f"weather: {len(obs)} CODiS stations fetched; temp assigned to "
         f"{assign.temp_wid.notna().sum()}/{len(assign)}, rain to {assign.rain_wid.notna().sum()}/{len(assign)}; "
         f"median dist temp {assign.temp_dist_km.median():.2f} km, rain {assign.rain_dist_km.median():.2f} km")
    return assign


def align_to_grid(cfg, grid_ts: pd.DatetimeIndex, station_ids: list[str]) -> dict[str, np.ndarray]:
    """[T, N] temperature and hourly rain at each grid time, using only observations
    with obs_time <= t - lag (no future values). NaN where nothing is available."""
    wd = _wdir(cfg)
    assign = pd.read_parquet(wd / "station_weather_assignment.parquet").set_index("StationID")
    hourly = pd.read_parquet(wd / "weather_hourly.parquet")
    lag = pd.Timedelta(minutes=int(cfg["weather"]["lag_minutes"]))
    max_age = pd.Timedelta(hours=3)
    out = {}
    T, N = len(grid_ts), len(station_ids)
    for var in ("temp", "rain"):
        arr = np.full((T, N), np.nan, dtype=np.float32)
        cache = {}
        for n, sid in enumerate(station_ids):
            wid = assign[f"{var}_wid"].get(sid) if sid in assign.index else None
            if wid is None or (isinstance(wid, float) and np.isnan(wid)):
                continue
            if wid not in cache:
                o = hourly[(hourly.wid == wid)][["obs_time", var]].dropna().sort_values("obs_time")
                q = pd.DataFrame({"t": grid_ts - lag})
                m = pd.merge_asof(q, o.rename(columns={"obs_time": "t"}), on="t", direction="backward")
                obs_t = pd.merge_asof(q, o[["obs_time"]].assign(t=o.obs_time), on="t",
                                      direction="backward")["obs_time"]
                v = m[var].values.astype(np.float32)
                stale = (q.t.values - obs_t.values) > max_age.to_timedelta64()
                v[np.asarray(stale) | pd.isna(obs_t).values] = np.nan
                cache[wid] = v
            arr[:, n] = cache[wid]
        out[var] = arr
    return out


def live_check(cfg=None) -> dict:
    """Fetch one live response from O-A0001-001 and O-A0002-001 to confirm field paths.
    Requires CWA_API_KEY in the environment; returns {'status': 'skipped'} otherwise."""
    cfg = cfg or load_config()
    key = os.environ.get("CWA_API_KEY")
    if not key:
        return {"status": "skipped", "reason": "CWA_API_KEY not set in environment"}
    res = {}
    for ds in ("O-A0001-001", "O-A0002-001"):
        r = requests.get(OPENDATA.format(dataset_id=ds), params={"Authorization": key, "format": "JSON"},
                         timeout=60)
        r.raise_for_status()
        p = _wdir(cfg) / "raw" / f"live_{ds}.json"
        p.write_text(r.text, encoding="utf-8")
        body = r.json()
        st0 = body["records"]["Station"][0]
        res[ds] = {"top_keys": list(body.keys()), "station_keys": list(st0.keys()),
                   "WeatherElement_keys": list((st0.get("WeatherElement") or st0.get("RainfallElement") or {}).keys())}
    return {"status": "ok", **res}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    build_weather()
    print(live_check())
