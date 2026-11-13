"""Rebuild a per-station, per-slot status panel from the raw TDX LiveStatus JSON.

The processed daily parquet only keeps available/total, which merges faulty and
offline connectors into "not free". Here we keep every ConnectorStatus count.

Output: data/panel_long.parquet with one row per (slot, StationID):
  ts (Asia/Taipei naive), StationID, city, n_total, n_s0, n_s1, n_s2, n_s3, n_sx,
  lut_max_min / lut_min_min (LastUpdateTime as minutes since epoch, UTC),
  file_update_min (file-level UpdateTime)
and data/connector_types.parquet (connector-type composition per station).
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

from .config import data_dir, done, load_config, path


def _parse_iso_min(s: str | None) -> float:
    if not s:
        return np.nan
    try:
        return datetime.fromisoformat(s).astimezone(timezone.utc).timestamp() / 60.0
    except ValueError:
        return np.nan


def _slot_ts(date_str: str, slot: str) -> str:
    s = slot.replace("hour-", "")
    if "-" in s:
        hh, mm = s.split("-", 1)
    else:
        hh, mm = s, "00"
    return f"{date_str} {hh}:{mm}"


def _parse_slot(args):
    date_str, slot, slot_dir, want_types = args
    agg: dict[str, list] = {}
    types: dict[str, Counter] = defaultdict(Counter)
    for fname in sorted(os.listdir(slot_dir)):
        if not fname.endswith(".json"):
            continue
        city = fname[:-5]
        try:
            with open(os.path.join(slot_dir, fname), encoding="utf-8") as f:
                body = json.load(f)
        except (json.JSONDecodeError, OSError):
            continue
        if isinstance(body, dict):
            recs = body.get("LiveStatuses") or []
            fupd = _parse_iso_min(body.get("UpdateTime"))
        elif isinstance(body, list):
            recs, fupd = body, np.nan
        else:
            continue
        for r in recs:
            sid = r.get("StationID")
            if sid is None:
                continue
            a = agg.get(sid)
            if a is None:
                # city, total, s0, s1, s2, s3, sx, lut_max, lut_min, file_update
                a = [city, 0, 0, 0, 0, 0, 0, -np.inf, np.inf, fupd]
                agg[sid] = a
            a[1] += 1
            cs = r.get("ConnectorStatus")
            if cs in (0, 1, 2, 3):
                a[2 + cs] += 1
            else:
                a[6] += 1
            lu = _parse_iso_min(r.get("LastUpdateTime"))
            if lu == lu:
                a[7] = max(a[7], lu)
                a[8] = min(a[8], lu)
            if want_types:
                types[sid][r.get("ConnectorType")] += 1
    ts = _slot_ts(date_str, slot)
    rows = [(ts, sid, *a) for sid, a in agg.items()]
    trows = [(sid, ct, n) for sid, c in types.items() for ct, n in c.items()]
    return rows, trows


def build_panel(cfg: dict | None = None, workers: int = 12) -> pd.DataFrame:
    cfg = cfg or load_config()
    raw = path(cfg, "raw_live")
    jobs = []
    for d in sorted(os.listdir(raw)):
        dd = raw / d
        if not dd.is_dir():
            continue
        for s in sorted(os.listdir(dd)):
            if s.startswith("hour-") and (dd / s).is_dir():
                jobs.append((d, s, str(dd / s), s.endswith("12-00")))
    print(f"slots to parse: {len(jobs)}", flush=True)
    rows, trows = [], []
    with Pool(workers) as pool:
        for i, (r, t) in enumerate(pool.imap_unordered(_parse_slot, jobs, chunksize=8)):
            rows.extend(r)
            trows.extend(t)
            if (i + 1) % 500 == 0:
                print(f"  parsed {i + 1}/{len(jobs)} slots", flush=True)
    cols = ["ts", "StationID", "city", "n_total", "n_s0", "n_s1", "n_s2", "n_s3", "n_sx",
            "lut_max_min", "lut_min_min", "file_update_min"]
    df = pd.DataFrame(rows, columns=cols)
    df["ts"] = pd.to_datetime(df["ts"], format="%Y-%m-%d %H:%M")
    for c in ["lut_max_min", "lut_min_min"]:
        df[c] = df[c].replace([np.inf, -np.inf], np.nan)
    for c in ["n_total", "n_s0", "n_s1", "n_s2", "n_s3", "n_sx"]:
        df[c] = df[c].astype("int16")
    df = df.sort_values(["ts", "StationID"]).reset_index(drop=True)
    out = data_dir(cfg) / "panel_long.parquet"
    df.to_parquet(out, index=False)
    tdf = pd.DataFrame(trows, columns=["StationID", "ConnectorType", "n"])
    tdf = tdf.groupby(["StationID", "ConnectorType"], dropna=False)["n"].median().reset_index()
    tdf.to_parquet(data_dir(cfg) / "connector_types.parquet", index=False)
    done(f"panel rebuilt from raw JSON: {len(df):,} rows, {df.StationID.nunique():,} stations, "
         f"{df.ts.nunique():,} slots -> {out}")
    return df


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    build_panel()
