"""15-minute live road-traffic extraction (runs after the EV live step).

Two TDX feeds, saved gzipped under the same slot names as the EV snapshots:
- vd:      detector speed / volume / occupancy
- section: road-section speed / travel time / congestion level

Detector positions and section shapes are refreshed once a day. A traffic
failure never affects the EV step: this runs as a separate CLI command.
"""
from __future__ import annotations

import gzip
import json
import time
from pathlib import Path
from typing import Any

import pandas as pd

from .checkpoint import update_traffic
from .config import (
    REQUEST_INTERVAL_SEC,
    TRAFFIC_FRESH_MINUTES,
    TRAFFIC_TIME_BUDGET_SEC,
)
from .manifest import Manifest
from .paths import (
    date_slot_strings,
    ensure_layout,
    log_file,
    now_local,
    snapshot_at_from_slot,
    traffic_daily_parquet,
    traffic_raw_path,
    traffic_static_path,
)
from .tdx import TRAFFIC_CITIES, build_client

_LIVE_KEY = {"vd": "VDLives", "section": "LiveTraffics"}
_MAX_SPEED = 200  # km/h; TDX uses -99 / 250 / 255 as error codes
_MAX_VOLUME = 254  # vehicles per lane per interval; 255 is an error code (seen in Kaohsiung)
_PARQUET_KEYS = {
    "vd": ["city", "VDID", "LinkID", "snapshot_at"],
    "section": ["city", "SectionID", "snapshot_at"],
}


class EmptyPayloadError(RuntimeError):
    """TDX answered 200 but sent no records (happens when a city feed is down)."""


def _log(msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} [traffic] {msg}"
    print(line)
    path = log_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def _records(body: Any, key: str | None = None) -> list[dict[str, Any]]:
    if isinstance(body, list):
        return body
    if isinstance(body, dict):
        if key and isinstance(body.get(key), list):
            return body[key]
        return next((v for v in body.values() if isinstance(v, list)), [])
    return []


def _write_gz(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    tmp.replace(path)


def read_gz(path: Path) -> dict[str, Any]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def _num(value: Any, lo: float, hi: float) -> float | None:
    """Return value if it is a real reading, else None (drops TDX error codes)."""
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if lo <= x <= hi else None


def vd_rows(body: Any) -> list[dict[str, Any]]:
    """One row per detector and link. Speed is volume-weighted over lanes.

    A lane with no vehicles reports speed 0; that is "nothing measured", not
    a jam, so it does not contribute to speed.
    """
    rows = []
    for vd in _records(body, "VDLives"):
        for link in vd.get("LinkFlows") or []:
            weighted = weight = volume = 0.0
            occ: list[float] = []
            lanes = 0
            has_volume = False
            for lane in link.get("Lanes") or []:
                lanes += 1
                vols = [
                    v
                    for v in (
                        _num(x.get("Volume"), 0, _MAX_VOLUME)
                        for x in lane.get("Vehicles") or []
                    )
                    if v is not None
                ]
                if vols:
                    has_volume = True
                    volume += sum(vols)
                speed = _num(lane.get("Speed"), 0, _MAX_SPEED)
                if speed:
                    w = max(sum(vols), 1.0)
                    weighted += speed * w
                    weight += w
                o = _num(lane.get("Occupancy"), 0, 100)
                if o is not None:
                    occ.append(o)
            rows.append(
                {
                    "VDID": str(vd.get("VDID")),
                    "LinkID": str(link.get("LinkID")),
                    "speed": weighted / weight if weight else None,
                    "volume": volume if has_volume else None,
                    "occupancy": sum(occ) / len(occ) if occ else None,
                    "lanes": lanes,
                    "status": str(vd.get("Status")),
                    "collect_time": vd.get("DataCollectTime"),
                }
            )
    return rows


def section_rows(body: Any) -> list[dict[str, Any]]:
    rows = []
    for s in _records(body, "LiveTraffics"):
        rows.append(
            {
                # Yilan live IDs are "ILA:Section:XXXX" but its shapes use "XXXX".
                "SectionID": str(s.get("SectionID")).rsplit(":", 1)[-1],
                "speed": _num(s.get("TravelSpeed"), 0, _MAX_SPEED) or None,
                "travel_time": _num(s.get("TravelTime"), 1, 86400),
                "congestion_level": str(s.get("CongestionLevel")),
                "congestion_level_id": str(s.get("CongestionLevelID")),
                "collect_time": s.get("DataCollectTime"),
            }
        )
    return rows


_ROWS = {"vd": vd_rows, "section": section_rows}


def _frame(
    kind: str, city: str, payload: dict[str, Any], snapshot_at: str
) -> pd.DataFrame:
    df = pd.DataFrame(_ROWS[kind](payload["body"]))
    if df.empty:
        return df
    df.insert(0, "city", city)
    for col in ("speed", "volume", "occupancy", "travel_time"):
        if col in df:
            df[col] = df[col].astype("float64")
    df["collect_time"] = pd.to_datetime(
        df["collect_time"], errors="coerce", utc=True, format="ISO8601"
    )
    df["fetched_at"] = pd.Timestamp(payload["fetched_at"]).tz_convert("UTC")
    df["age_minutes"] = (
        df["fetched_at"] - df["collect_time"]
    ).dt.total_seconds() / 60
    df["snapshot_at"] = snapshot_at
    return df


def merge_traffic_slot(date_str: str, slot_str: str) -> dict[str, int]:
    """Append one slot to the daily vd/section Parquet files."""
    snapshot_at = snapshot_at_from_slot(date_str, slot_str)
    counts: dict[str, int] = {}
    for kind, cities in TRAFFIC_CITIES.items():
        frames = []
        for city in cities:
            path = traffic_raw_path(date_str, slot_str, kind, city)
            if path.is_file():
                df = _frame(kind, city, read_gz(path), snapshot_at)
                if not df.empty:
                    frames.append(df)
        if not frames:
            continue
        new = pd.concat(frames, ignore_index=True)
        counts[kind] = len(new)
        out = traffic_daily_parquet(kind, date_str)
        if out.is_file():
            new = pd.concat([pd.read_parquet(out), new], ignore_index=True)
        new = new.drop_duplicates(subset=_PARQUET_KEYS[kind], keep="last")
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".parquet.tmp")
        new.to_parquet(tmp, index=False)
        tmp.replace(out)
    return counts


def _fresh_summary(kind: str, city: str, payload: dict[str, Any]) -> str:
    df = _frame(kind, city, payload, "")
    if df.empty:
        return "0 rows"
    fresh = df["age_minutes"] <= TRAFFIC_FRESH_MINUTES
    usable = int((fresh & df["speed"].notna()).sum())
    return f"{len(df)} rows, {int(fresh.sum())} fresh, {usable} with speed"


def run_traffic_extract(*, force: bool = False) -> dict[str, int]:
    ensure_layout()
    manifest = Manifest()
    manifest.reset_stale_in_progress("traffic")
    date_str, slot_str = date_slot_strings()
    client = build_client()
    run_id = manifest.start_run("traffic")
    started = time.monotonic()
    ok = failed = skipped = calls = 0

    pairs = [(kind, city) for kind, cities in TRAFFIC_CITIES.items() for city in cities]
    # Live feeds first; the daily static files can wait for a later slot.
    jobs = [
        (
            f"traffic:{date_str}:hour-{slot_str}:{kind}:{city}",
            traffic_raw_path(date_str, slot_str, kind, city),
            kind,
            city,
            True,
        )
        for kind, city in pairs
    ] + [
        (
            f"traffic-static:{date_str}:{kind}:{city}",
            traffic_static_path(kind, city, date_str),
            kind,
            city,
            False,
        )
        for kind, city in pairs
    ]

    for task_id, out_path, kind, city, is_live in jobs:
        label = f"{kind}/{city}" + ("" if is_live else " (static)")
        if out_path.is_file() and not (force and is_live):
            skipped += 1
            continue
        if time.monotonic() - started > TRAFFIC_TIME_BUDGET_SEC:
            failed += 1
            manifest.upsert_task(task_id, "traffic", "failed", last_error="time budget")
            _log(f"FAIL {label}: time budget of {TRAFFIC_TIME_BUDGET_SEC:.0f}s used up")
            continue
        manifest.upsert_task(task_id, "traffic", "in_progress", increment_attempt=True)
        payload: dict[str, Any] | None = None
        try:
            calls += 1
            if is_live:
                body = client.fetch_traffic_live_body(kind, city)
            else:
                body = client.fetch_traffic_static_body(kind, city)
            if not _records(body, _LIVE_KEY[kind] if is_live else None):
                raise EmptyPayloadError("TDX returned no records")
            payload = {"fetched_at": now_local().isoformat(), "body": body}
            _write_gz(out_path, payload)
            manifest.upsert_task(
                task_id, "traffic", "success", output_path=str(out_path)
            )
            ok += 1
        except Exception as exc:
            payload = None
            failed += 1
            manifest.upsert_task(task_id, "traffic", "failed", last_error=str(exc))
            _log(f"FAIL {label}: {exc}")
        if payload is not None:
            try:
                detail = _fresh_summary(kind, city, payload) if is_live else "saved"
            except Exception as exc:  # the raw file is safe; only the summary failed
                detail = f"saved, summary error: {exc}"
            _log(f"OK {label}: {detail}")
        time.sleep(REQUEST_INTERVAL_SEC)

    summary = {
        "cities_ok": ok,
        "cities_failed": failed,
        "cities_skipped": skipped,
        "api_calls": calls,
    }
    manifest.finish_run(run_id, **summary, notes=f"{date_str} hour-{slot_str}")
    rows: dict[str, int] = {}
    try:
        rows = merge_traffic_slot(date_str, slot_str)
    except Exception as exc:
        _log(f"Merge warning: {exc}")
    update_traffic(date_str=date_str, slot_str=slot_str, run_summary=summary, rows=rows)
    _log(
        f"Done hour-{slot_str}: ok={ok} failed={failed} skipped={skipped} "
        f"api_calls={calls} rows={rows}"
    )
    return summary
