"""Historical flip-rate baseline: P(flip | station, day-type, time-of-day) from training
rows, with hierarchical beta-binomial shrinkage as the fallback for sparse cells:

  global(tod) -> station -> station x tod -> station x daytype x tod

Each level is (pos + m * parent) / (n + m). Granularity (daytype in {dow7, wkday2},
tod in {hour, slot15}) and prior strength m are chosen on the validation Brier score.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from .metrics import brier


def _keys(ts: pd.Series, daytype: str, tod: str):
    ts = pd.DatetimeIndex(ts)
    d = ts.dayofweek.values if daytype == "dow7" else (ts.dayofweek.values >= 5).astype(int)
    t = ts.hour.values if tod == "hour" else ts.hour.values * 4 + ts.minute.values // 15
    return d, t


class HistoricalRate:
    def __init__(self, daytype="dow7", tod="hour", m=20.0):
        self.daytype, self.tod, self.m = daytype, tod, float(m)

    def fit(self, df: pd.DataFrame, ycol: str, fit_end: pd.Timestamp):
        assert df.ts.max() <= fit_end, "historical baseline must only see rows up to fit_end"
        self.fit_end = fit_end
        d, t = _keys(df.ts, self.daytype, self.tod)
        f = pd.DataFrame({"s": df.StationID.values, "d": d, "t": t, "y": df[ycol].values})
        m = self.m
        g_t = f.groupby("t").y.agg(["sum", "count"])
        self.p_global_t = (g_t["sum"] / g_t["count"]).to_dict()
        self.p_global = f.y.mean()
        g_s = f.groupby("s").y.agg(["sum", "count"])
        self.p_s = ((g_s["sum"] + m * self.p_global) / (g_s["count"] + m)).to_dict()
        g_st = f.groupby(["s", "t"]).y.agg(["sum", "count"]).reset_index()
        par = g_st.s.map(self.p_s) * 0.5 + g_st.t.map(self.p_global_t) * 0.5
        g_st["p"] = (g_st["sum"] + m * par) / (g_st["count"] + m)
        self.p_st = dict(zip(zip(g_st.s, g_st.t), g_st.p))
        g_sdt = f.groupby(["s", "d", "t"]).y.agg(["sum", "count"]).reset_index()
        par = np.array([self.p_st[(s, t)] for s, t in zip(g_sdt.s, g_sdt.t)])
        g_sdt["p"] = (g_sdt["sum"] + m * par) / (g_sdt["count"] + m)
        self.p_sdt = dict(zip(zip(g_sdt.s, g_sdt.d, g_sdt.t), g_sdt.p))
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        d, t = _keys(df.ts, self.daytype, self.tod)
        out = np.empty(len(df))
        for i, (s, dd, tt) in enumerate(zip(df.StationID.values, d, t)):
            v = self.p_sdt.get((s, dd, tt))
            if v is None:
                v = self.p_st.get((s, tt))
            if v is None:
                ps = self.p_s.get(s)
                pg = self.p_global_t.get(tt, self.p_global)
                v = pg if ps is None else 0.5 * ps + 0.5 * pg
            out[i] = v
        return out


def tune(train: pd.DataFrame, val: pd.DataFrame, ycol: str, fit_end, m_grid) -> tuple[dict, pd.DataFrame]:
    rows = []
    for daytype, tod, m in itertools.product(["dow7", "wkday2"], ["hour", "slot15"], m_grid):
        h = HistoricalRate(daytype, tod, m).fit(train, ycol, fit_end)
        rows.append(dict(daytype=daytype, tod=tod, m=m, val_brier=brier(val[ycol], h.predict(val))))
    r = pd.DataFrame(rows).sort_values("val_brier")
    best = r.iloc[0].to_dict()
    return best, r
