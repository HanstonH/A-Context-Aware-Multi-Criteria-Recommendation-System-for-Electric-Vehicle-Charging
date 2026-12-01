"""Freeway traffic (Freeway Bureau VD archive, tisvcloud.freeway.gov.tw) -> [T, N] station features.

Source (public, no auth): https://tisvcloud.freeway.gov.tw/history/motc20/VD/YYYYMMDD/VDLive_HHMM.xml.gz
  1-min vehicle-detector snapshots (per lane: speed km/h, occupancy %, volume by vehicle class).
  Static locations: https://tisvcloud.freeway.gov.tw/history/motc20/VD.xml
City-road traffic is NOT used: the TDX historical VD API is empty for ~2026-06-17 -> 2026-08-30.

Every 5th minute is kept. The value at grid time t is the mean of the snapshots with file time
t-lag, t-lag-5, t-lag-10 (lag = config traffic.lag_minutes, default 5), so only data from
before t is used.
Run:  python -m src.traffic download panel
"""
from __future__ import annotations

import gzip
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from .config import data_dir, done, load_config

BASE = "https://tisvcloud.freeway.gov.tw/history/motc20"
NS = "{http://traffic.transportdata.tw/standard/traffic/schema/}"


def tdir(cfg) -> Path:
    d = data_dir(cfg) / "traffic"
    d.mkdir(parents=True, exist_ok=True)
    return d


def snapshot_times(cfg) -> pd.DatetimeIndex:
    a = pd.Timestamp(cfg["grid_start"]) - pd.Timedelta(days=1)      # 1-day warm-up for lagged values
    b = pd.Timestamp(cfg["grid_end"])
    return pd.date_range(a, b, freq="5min")


def _url_path(cfg, ts: pd.Timestamp) -> tuple[str, Path]:
    day, hm = ts.strftime("%Y%m%d"), ts.strftime("%H%M")
    return f"{BASE}/VD/{day}/VDLive_{hm}.xml.gz", tdir(cfg) / "raw" / day / f"VDLive_{hm}.xml.gz"


def _get(sess, url, path: Path, tries=4) -> str:
    if path.exists() and path.stat().st_size > 0:
        return "skip"
    path.parent.mkdir(parents=True, exist_ok=True)
    for i in range(tries):
        try:
            r = sess.get(url, timeout=60)
            if r.status_code == 404:
                return "404"
            r.raise_for_status()
            tmp = path.with_suffix(".part")
            tmp.write_bytes(r.content)
            tmp.replace(path)
            return "ok"
        except Exception:
            time.sleep(2 * (i + 1))
    return "fail"


def download(cfg=None, workers: int = 8):
    cfg = cfg or load_config()
    sess = requests.Session()
    sess.headers["User-Agent"] = "flip-research/1.0"
    st = _get(sess, f"{BASE}/VD.xml", tdir(cfg) / "VD.xml")
    jobs = [_url_path(cfg, t) for t in snapshot_times(cfg)]
    counts, t0 = {}, time.time()
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(_get, sess, u, p): u for u, p in jobs}
        for i, f in enumerate(as_completed(futs), 1):
            r = f.result()
            counts[r] = counts.get(r, 0) + 1
            if r in ("404", "fail"):
                print(f"   {r}: {futs[f]}", flush=True)
            if i % 1000 == 0:
                print(f"   {i:,}/{len(jobs):,} {counts} ({time.time() - t0:.0f}s)", flush=True)
    done(f"traffic download: {counts} (VD.xml: {st})")
    return counts


def vd_static(cfg) -> pd.DataFrame:
    root = ET.parse(tdir(cfg) / "VD.xml").getroot()
    rows = []
    for vd in root.iter(f"{NS}VD"):
        vid = vd.findtext(f"{NS}VDID")
        lon, lat = vd.findtext(f"{NS}PositionLon"), vd.findtext(f"{NS}PositionLat")
        if vid and lon and lat:
            rows.append(dict(VDID=vid, lon=float(lon), lat=float(lat)))
    return pd.DataFrame(rows).drop_duplicates("VDID").reset_index(drop=True)


def parse_file(path: str) -> pd.DataFrame:
    """Per VD: total volume (veh/min), volume-weighted speed, mean occupancy. Status != 0 -> dropped."""
    try:
        with gzip.open(path) as f:
            root = ET.parse(f).getroot()
    except Exception:
        return pd.DataFrame(columns=["VDID", "vol", "speed", "occ"])
    rows = []
    for v in root.iter(f"{NS}VDLive"):
        if v.findtext(f"{NS}Status") not in ("0", None):
            continue
        vol = sw = occ = 0.0
        nl = 0
        for lane in v.iter(f"{NS}Lane"):
            s = float(lane.findtext(f"{NS}Speed") or -1)
            o = float(lane.findtext(f"{NS}Occupancy") or -1)
            if s < 0 or o < 0:
                continue
            lv = sum(float(x.text) for x in lane.iter(f"{NS}Volume") if x.text and float(x.text) >= 0)
            nl += 1
            vol += lv
            sw += s * lv
            occ += o
        if nl:
            rows.append((v.findtext(f"{NS}VDID"), vol, sw / vol if vol > 0 else np.nan, occ / nl))
    return pd.DataFrame(rows, columns=["VDID", "vol", "speed", "occ"])


def build_panel(cfg=None, workers: int = 8) -> Path:
    """data/traffic/vd_panel.npz: arrays [S snapshots, V detectors] for vol / speed / occ."""
    cfg = cfg or load_config()
    out = tdir(cfg) / "vd_panel.npz"
    if out.exists():
        return out
    vs = vd_static(cfg)
    vix = {v: i for i, v in enumerate(vs.VDID)}
    ts = snapshot_times(cfg)
    S, V = len(ts), len(vs)
    arr = {k: np.full((S, V), np.nan, np.float32) for k in ("vol", "speed", "occ")}
    paths = [str(_url_path(cfg, t)[1]) for t in ts]
    t0 = time.time()
    with ProcessPoolExecutor(workers) as ex:
        for i, df in enumerate(ex.map(parse_file, paths, chunksize=16)):
            if len(df):
                j = df.VDID.map(vix)
                ok = j.notna().values
                jj = j[ok].astype(int).values
                for k in arr:
                    arr[k][i, jj] = df[k].values[ok]
            if (i + 1) % 2000 == 0:
                print(f"   parsed {i + 1:,}/{S:,} ({time.time() - t0:.0f}s)", flush=True)
    np.savez_compressed(out, ts=ts.values.astype("datetime64[m]").astype(np.int64), vdid=vs.VDID.values,
                        lon=vs.lon.values, lat=vs.lat.values, **arr)
    snap_ok = np.isfinite(arr["occ"]).any(1).mean()
    done(f"VD panel {S:,} snapshots x {V:,} detectors; snapshots with data {snap_ok:.1%}; "
         f"cell coverage {np.isfinite(arr['occ']).mean():.1%} -> {out}")
    return out


def _haversine_km(lat1, lon1, lat2, lon2):
    la1, lo1, la2, lo2 = map(np.radians, (lat1, lon1, lat2, lon2))
    return 2 * 6371.0 * np.arcsin(np.sqrt(np.sin((la2 - la1) / 2) ** 2 +
                                          np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2))


def station_features(cfg, gi: pd.DatetimeIndex, st: pd.DataFrame, radius_km: float, max_vd: int = 8):
    """dyn: {name: [T, N]} per grid time; static: per-station nearest distance / detector count.
    Detectors farther than radius_km are ignored (NaN when none). Anomalies are relative to the
    TRAINING-period mean for (station, weekday/weekend, 15-min slot)."""
    P = np.load(tdir(cfg) / "vd_panel.npz", allow_pickle=True)
    sts = pd.to_datetime(P["ts"].astype("datetime64[m]"))
    lag = int(cfg.get("traffic", {}).get("lag_minutes", 5))
    D = _haversine_km(st.lat.values[:, None], st.lon.values[:, None], P["lat"][None], P["lon"][None])  # [N, V]
    order = np.argsort(D, 1)[:, :max_vd]
    dsel = np.take_along_axis(D, order, 1)
    use = dsel <= radius_km                                                            # [N, max_vd]
    pos = pd.Series(np.arange(len(sts)), index=sts)
    idx = np.stack([pos.reindex(gi - pd.Timedelta(minutes=lag + 5 * j)).fillna(-1).astype(int).values
                    for j in range(3)], 1)                                             # [T, 3]
    out = {}
    for k in ("vol", "speed", "occ"):
        a = np.vstack([P[k], np.full((1, P[k].shape[1]), np.nan, np.float32)])       # row -1 -> NaN
        with np.errstate(all="ignore"):
            w = np.nanmean(np.stack([a[idx[:, j]] for j in range(3)]), 0)              # [T, V]
        g = np.where(use[None], w[:, order], np.nan)                                   # [T, N, max_vd]
        with np.errstate(all="ignore"):
            out[f"fw_{k}"] = np.nanmean(g, 2).astype(np.float32)
            if k == "speed":
                out["fw_speed_min"] = np.nanmin(g, 2).astype(np.float32)
        del g, w, a
    for k in ("speed", "occ", "vol"):
        a = out[f"fw_{k}"]
        d = np.full_like(a, np.nan)
        d[4:] = a[4:] - a[:-4]
        out[f"fw_{k}_d1h"] = d
    tr0, tr1 = (pd.Timestamp(x) for x in cfg["split"]["train"])
    trm = np.asarray((gi >= tr0) & (gi <= tr1))
    key = (gi.dayofweek.values >= 5).astype(int) * 96 + gi.hour.values * 4 + gi.minute.values // 15
    for k in ("speed", "occ", "vol"):
        a = out[f"fw_{k}"]
        prof = np.full((192, a.shape[1]), np.nan, np.float32)
        for kk in range(192):
            m = trm & (key == kk)
            if m.any():
                with np.errstate(all="ignore"):
                    prof[kk] = np.nanmean(a[m], 0)
        out[f"fw_{k}_anom"] = (a - prof[key]).astype(np.float32)
    static = pd.DataFrame({"StationID": st.StationID.values, "fw_dist_km": dsel[:, 0].astype(np.float32),
                           "fw_n_vd": use.sum(1).astype(np.float32)})
    return out, static, dsel[:, 0]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "download" in sys.argv:
        download()
    if "panel" in sys.argv:
        build_panel()
