"""Phase-1 audit: schema, coverage, gaps, out-of-service evidence. Pure functions that
return DataFrames; run_phase1 saves them to results/audit/."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import path


def schema_report(cfg, panel: pd.DataFrame) -> pd.DataFrame:
    proc = sorted((path(cfg, "raw_live").parent / "processed" / "daily").glob("*.parquet"))
    processed = pd.read_parquet(proc[0]) if proc else pd.DataFrame()
    static = pd.read_parquet(path(cfg, "static_master"))
    ts = pd.Series(sorted(panel.ts.unique()))
    dif = ts.diff().dropna()
    rows = [
        ("raw source", "TDX LiveStatus JSON, one file per city per slot folder (hour-HH or hour-HH-MM)"),
        ("raw record fields", "StationID, ChargingPointID, ConnectorID, ConnectorType, ConnectorStatus, "
                              "LastUpdateTime (+ChargedKWH/ChargedPercent on some)"),
        ("ConnectorStatus codes seen", str(sorted(set(np.where(panel[["n_s0", "n_s1", "n_s2", "n_s3"]].sum() > 0,
                                                              [0, 1, 2, 3], -1)) - {-1}))
         + " (1=free, 2=charging, 3=fault per AI/Algorithm/logic.py; 0=offline/unknown); other codes: "
         + str(int(panel.n_sx.sum()))),
        ("processed daily parquet columns", ", ".join(f"{c}:{t}" for c, t in processed.dtypes.astype(str).items())),
        ("static master columns", ", ".join(f"{c}:{t}" for c, t in static.dtypes.astype(str).items())),
        ("panel rows", f"{len(panel):,}"),
        ("stations in live feed", f"{panel.StationID.nunique():,}"),
        ("stations with coordinates (static master)", f"{panel.StationID.drop_duplicates().isin(static.StationID).sum():,}"),
        ("slots (snapshots)", f"{len(ts):,}"),
        ("first / last slot", f"{ts.iloc[0]} / {ts.iloc[-1]}"),
        ("slot interval counts", "; ".join(f"{k}: {v}" for k, v in dif.value_counts().head(6).items())),
        ("first day with 96 slots/day", str(ts[ts.dt.minute.isin([15, 30, 45])].dt.date.min())),
        ("timestamps", "Asia/Taipei local (UTC+8, no DST), taken from slot folder names"),
    ]
    return pd.DataFrame(rows, columns=["item", "value"])


def slots_per_day(panel: pd.DataFrame) -> pd.DataFrame:
    s = pd.Series(sorted(panel.ts.unique()))
    out = s.groupby(s.dt.date).size().rename("slots").to_frame()
    out["stations_median"] = panel.groupby(panel.ts.dt.date).apply(
        lambda g: g.groupby("ts").size().median())
    return out


def gap_analysis(gi, st, A) -> pd.DataFrame:
    obs = A["obs"]
    T, N = obs.shape
    m = np.vstack([np.ones((1, N), bool), obs, np.ones((1, N), bool)]).astype(np.int8)
    d = np.diff(m, axis=0)
    rows = []
    for n in range(N):
        starts = np.where(d[:, n] == -1)[0]
        ends = np.where(d[:, n] == 1)[0]
        lens = ends - starts
        ob = np.where(obs[:, n])[0]
        rows.append(dict(StationID=st.StationID.iat[n], city=st.city.iat[n], observed_frac=obs[:, n].mean(),
                         n_missing=int((~obs[:, n]).sum()), n_gaps=len(lens),
                         longest_gap_h=float(lens.max() * 0.25) if len(lens) else 0.0,
                         first_obs=gi[ob[0]] if len(ob) else pd.NaT, last_obs=gi[ob[-1]] if len(ob) else pd.NaT,
                         frac_oos=A["oos"][:, n].sum() / max(obs[:, n].sum(), 1),
                         frac_full=A["full"][:, n].sum() / max(obs[:, n].sum(), 1),
                         frac_stale=A["stale"][:, n].sum() / max(obs[:, n].sum(), 1)))
    return pd.DataFrame(rows)


def state_runs(A) -> pd.DataFrame:
    """Run lengths (hours) of HAS_FREE / FULL / OOS along time; gaps break runs."""
    obs, free = A["obs"], A["free"]
    state = np.where(~obs, -1, np.where(free > 0, 0, np.where(A["charging"] > 0, 1, 2)))
    T, N = state.shape
    recs = []
    for n in range(N):
        s = state[:, n]
        b = np.r_[0, np.where(np.diff(s) != 0)[0] + 1, T]
        for i in range(len(b) - 1):
            v = s[b[i]]
            if v >= 0:
                recs.append((n, v, b[i + 1] - b[i]))
    r = pd.DataFrame(recs, columns=["n_idx", "state", "steps"])
    r["state"] = r.state.map({0: "HAS_FREE", 1: "FULL", 2: "OOS"})
    r["hours"] = r.steps * 0.25
    return r


def run_summary(runs: pd.DataFrame) -> pd.DataFrame:
    q = runs.groupby("state").hours.quantile([.5, .75, .9, .95, .99]).unstack()
    q.columns = [f"p{int(c * 100)}_h" for c in q.columns]
    q["runs"] = runs.groupby("state").size()
    q["share_time_in_runs_gt24h"] = runs.groupby("state").apply(
        lambda g: g.hours[g.hours > 24].sum() / g.hours.sum())
    return q


def staleness_by_operator(st, A) -> pd.DataFrame:
    op = st.StationID.str.split("-").str[0].where(st.StationID.str.contains("-"), st.StationID.str[:3])
    age = A["age_h"]
    obs = A["obs"]
    rows = []
    for o, idx in op.groupby(op).groups.items():
        idx = np.asarray(list(idx))
        a = age[:, idx][obs[:, idx]]
        lut = age[:, idx]
        rows.append(dict(operator=o, stations=len(idx), age_med_h=np.nanmedian(a), age_p90_h=np.nanquantile(a, .9),
                         frac_age_gt_168h=np.mean(a > 168), frac_full=A["full"][:, idx][obs[:, idx]].mean(),
                         frac_oos=A["oos"][:, idx][obs[:, idx]].mean()))
    return pd.DataFrame(rows).sort_values("stations", ascending=False)


def state_distribution(A) -> pd.DataFrame:
    obs = A["obs"]
    n = obs.sum()
    has_free = (obs & (A["free"] > 0)).sum()
    return pd.DataFrame({
        "state": ["HAS_FREE", "FULL (free=0, charging>0)", "OOS (free=0, charging=0)", "stale feed (>threshold)",
                  "stuck FULL (run>threshold)"],
        "share_of_observed": [has_free / n, A["full"].sum() / n, A["oos"].sum() / n, A["stale"].sum() / n,
                              A["stuck_full"].sum() / n],
    })
