#!/usr/bin/env python3
"""Study A: time-series trend-following across 16 liquid futures, volatility-targeted.

Rules are locked in PREREG.md (incl. Amendments 1 and 2). Nothing is computed unless a mode is requested:

  python study.py --check                 load data and print coverage only (no returns)
  python study.py --roll-qa               rebuild the dev roll log and compare with rolls_dev_log.csv
                                          (price/volume data only, no strategy returns)
  python study.py --run dev               dev run, 2001-01..2015-12 (only once this study is active)
  python study.py --run test --test       the single holdout run, 2016-01..2026-11

Dates >= 2016-01-01 are refused unless --test is passed, and --test is meant for the single holdout run.

Data: Yahoo v8 chart API daily JSON saved under ../scratch/ (direct HTTP, never yfinance).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

NY = ZoneInfo("America/New_York")
HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "scratch"
HOLDOUT_START = pd.Timestamp("2016-01-01")
DEV = (pd.Timestamp("2001-01-01"), pd.Timestamp("2015-12-31"))
TEST = (pd.Timestamp("2016-01-01"), pd.Timestamp("2026-11-30"))
RECENT = (pd.Timestamp("2025-07-01"), pd.Timestamp("2026-11-30"))
PREREG_SHA256 = "f8eb8608232e19b91d01e64517142c4c82abf74c59ae7fe385317c02f99f61ea"  # incl. Amendment 2

UNIVERSE = ["ES=F", "NQ=F", "YM=F", "ZN=F", "ZB=F", "CL=F", "NG=F", "GC=F",
            "SI=F", "HG=F", "ZC=F", "ZS=F", "ZW=F", "6E=F", "6J=F", "6B=F"]
EXCLUDED = ["RTY=F", "PL=F", "ZT=F", "ZF=F"]
REF = {
    "ES=F": ["SPY", "NQ=F"], "NQ=F": ["^NDX", "ES=F"], "YM=F": ["SPY", "ES=F"],
    "ZN=F": ["IEF", "ZB=F"], "ZB=F": ["TLT", "ZN=F"],
    "6E=F": ["FXE", "6B=F"], "6J=F": ["FXY", "6E=F"], "6B=F": ["FXB", "6E=F"],
    "GC=F": ["GLD", "SI=F"], "SI=F": ["SLV", "GC=F"], "HG=F": ["GC=F", "SI=F"],
    "CL=F": ["HO=F", "RB=F"], "NG=F": ["HO=F", "CL=F"],
    "ZC=F": ["ZW=F", "ZS=F"], "ZW=F": ["ZC=F", "ZS=F"], "ZS=F": ["ZC=F", "ZW=F"],
}
VOLCONF = {"ZN=F", "ZB=F", "ZC=F", "ZS=F", "ZW=F"}
COSTS = {"base": 0.0005, "stress": 0.0010, "extra": 0.0015}  # per side on traded notional, plus 1 tick per side
GATE_MAX_UNIDENTIFIED = 0.10

# 1 tick, in the units Yahoo quotes (grains in cents/bushel).
TICK = {
    "ES=F": 0.25, "NQ=F": 0.25, "YM=F": 1.0,
    "ZN=F": 1.0 / 64, "ZB=F": 1.0 / 32,
    "CL=F": 0.01, "NG=F": 0.001,
    "GC=F": 0.10, "SI=F": 0.005, "HG=F": 0.0005,
    "ZC=F": 0.25, "ZS=F": 0.25, "ZW=F": 0.25,
    "6E=F": 0.00005, "6J=F": 0.0000005, "6B=F": 0.0001,
}

N_MARKETS = 16
TARGET_VOL = 0.10
GROSS_CAP = 4.0
VOL_DAYS = 60
ANN = 252.0
RANDOM_SIGN_DRAWS = 1000
RANDOM_SEED = 20261222
RANDOM_SIGN_BAR_PCT = 95  # Amendment 2: beat the 95th percentile of the draws (median reported only)
# Amendment 2: 60-day annualized vol floor (5%), applied before dividing in A5 scaling and in
# section 6 position sizing. The 40/90-day neighbor windows and the 63-day A6 overlay are not floored.
VOL_FLOOR_ANN = 0.05

# PREREG section 8. Only A1 is judged against the pass bar; A2-A6 are reported, not promoted.
VARIANTS = {
    "A1": dict(signal="sign", lookbacks=(12,), freq="M", overlay=False),
    "A2": dict(signal="sign", lookbacks=(3,), freq="M", overlay=False),
    "A3": dict(signal="avg_sign", lookbacks=(1, 3, 12), freq="M", overlay=False),
    "A4": dict(signal="sign", lookbacks=(12,), freq="W", overlay=False),
    "A5": dict(signal="volscaled", lookbacks=(12,), freq="M", overlay=False),
    "A6": dict(signal="sign", lookbacks=(12,), freq="M", overlay=True),
}
# PREREG section 10 item 8: +/-1-step neighbours of A1.
NEIGHBORS = {
    "A1_lb9": dict(signal="sign", lookbacks=(9,), freq="M", overlay=False),
    "A1_lb15": dict(signal="sign", lookbacks=(15,), freq="M", overlay=False),
    "A1_vol40": dict(signal="sign", lookbacks=(12,), freq="M", overlay=False, vol_days=40),
    "A1_vol90": dict(signal="sign", lookbacks=(12,), freq="M", overlay=False, vol_days=90),
}


class HoldoutError(RuntimeError):
    pass


def guard_dates(index: pd.DatetimeIndex, allow_test: bool) -> None:
    """Refuse any date on or after 2016-01-01 unless the holdout run was requested."""
    if not allow_test and len(index) and index.max() >= HOLDOUT_START:
        raise HoldoutError("dates >= 2016-01-01 are locked; pass --test only for the single holdout run")


def prereg_ok(path: Path = HERE / "PREREG.md") -> bool:
    return hashlib.sha256(path.read_bytes()).hexdigest() == PREREG_SHA256


# ---------------------------------------------------------------- loader
def load(symbol: str, allow_test: bool = False, src: Path = SRC) -> pd.DataFrame:
    """Load saved Yahoo v8 daily bars. Without allow_test, rows >= 2016-01-01 are dropped at load."""
    path = Path(src) / ("yahoo_" + symbol.replace("^", "%5E") + ".json")
    res = json.load(open(path))["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    idx = pd.to_datetime([dt.datetime.fromtimestamp(t, NY).date() for t in res["timestamp"]])
    cols = {k: q[k] for k in ["open", "high", "low", "close", "volume"]}
    if "adjclose" in res["indicators"]:
        cols["adjclose"] = res["indicators"]["adjclose"][0]["adjclose"]
    df = pd.DataFrame(cols, index=idx, dtype=float)
    df = df[~df.index.duplicated()].sort_index()
    if not allow_test:
        df = df[df.index < HOLDOUT_START]
    guard_dates(df.index, allow_test)
    return df


def clean_bad_prints(close: pd.Series) -> pd.Series:
    """Drop isolated closes with |move| > 8% that reverse by > 8% next session (PREREG section 4)."""
    c = close[close.notna()]
    r = np.log(c.where(c > 0)).diff()
    bad = (r.abs() > 0.08) & (np.sign(r) != np.sign(r.shift(-1))) & (r.shift(-1).abs() > 0.08)
    return c[~bad.reindex(c.index).fillna(False)]


def px(close: pd.Series) -> pd.Series:
    """Cleaned closes with zero prints removed (same series the dev roll QA used)."""
    c = clean_bad_prints(close)
    return c[c != 0]


# ---------------------------------------------------------------- roll calendar (PREREG section 5, steps 1-2)
Q = [3, 6, 9, 12]
# kind, delivery months, splice offset in sessions relative to the exchange LTD (fixed vendor convention)
SPEC = {
    "ES=F": ("eq", Q, 0), "NQ=F": ("eq", Q, 0), "YM=F": ("eq", Q, 0),
    "ZN=F": ("tsy", Q, 1), "ZB=F": ("tsy", Q, 1),
    "6E=F": ("fx", Q, 1), "6J=F": ("fx", Q, 1), "6B=F": ("fx", Q, 1),
    "CL=F": ("cl", list(range(1, 13)), 1), "NG=F": ("ng", list(range(1, 13)), 1),
    "GC=F": ("metal", [2, 4, 6, 8, 12], 0), "SI=F": ("metal", [3, 5, 7, 9, 12], 0),
    "HG=F": ("metal", [3, 5, 7, 9, 12], 0),
    "ZC=F": ("grain", [3, 5, 7, 9, 12], 0), "ZW=F": ("grain", [3, 5, 7, 9, 12], 0),
    "ZS=F": ("grain", [1, 3, 5, 7, 8, 9, 11], 0),
}


def third_weekday(y, m, wd):
    d = pd.Timestamp(y, m, 1)
    return d + pd.Timedelta(days=(wd - d.weekday()) % 7) + pd.Timedelta(days=14)


def _prev(d, cal, n):
    if d is None:
        return None
    p = cal[cal < d]
    return p[-n] if len(p) >= n else None


def _onprev(d, cal):
    if d in cal:
        return d
    p = cal[cal < d]
    return p[-1] if len(p) else None


def shift_sessions(d, cal, n):
    if d is None:
        return None
    i = cal.get_loc(d) + n
    return cal[i] if 0 <= i < len(cal) else None


def ltd_of(kind, y, m, cal):
    """Exchange last trading day of delivery month (y, m) on session calendar `cal`."""
    if kind == "eq":  # third Friday (prior session if it is a holiday)
        return _onprev(third_weekday(y, m, 4), cal)
    if kind == "fx":  # 2 business days before the third Wednesday
        return _prev(third_weekday(y, m, 2), cal, 2)
    if kind == "tsy":  # 7th business day before the last business day of the delivery month
        mend = pd.Timestamp(y, m, 1) + pd.offsets.MonthEnd(0)
        lb = cal[cal <= mend]
        return _prev(lb[-1], cal, 7) if len(lb) else None
    if kind == "cl":  # 3 business days before the 25th of the prior month (prior business day if the 25th is not one)
        pm = pd.Timestamp(y, m, 1) - pd.offsets.MonthBegin(1)
        d25 = pd.Timestamp(pm.year, pm.month, 25)
        if d25 in cal:
            return _prev(d25, cal, 3)
        p = cal[cal < d25]
        return _prev(p[-1], cal, 3) if len(p) else None
    if kind == "ng":  # 3 business days before the 1st calendar day of the delivery month
        return _prev(pd.Timestamp(y, m, 1), cal, 3)
    if kind == "metal":  # third-last business day of the delivery month
        mend = pd.Timestamp(y, m, 1) + pd.offsets.MonthEnd(0)
        return _prev(mend + pd.Timedelta(days=1), cal, 3)
    if kind == "grain":  # business day before the 15th of the delivery month
        return _prev(pd.Timestamp(y, m, 15), cal, 1)
    raise ValueError(kind)


def expected_rolls(symbol: str, cal: pd.DatetimeIndex, start, end) -> list[tuple]:
    """[(contract month, LTD, expected splice day)] with the expected splice day inside [start, end]."""
    kind, months, off = SPEC[symbol]
    out = []
    for y in range(max(start.year - 1, cal[0].year), end.year + 1):
        for m in months:
            ltd = ltd_of(kind, y, m, cal)
            if ltd is None:
                continue
            e = shift_sessions(ltd, cal, off)
            if e is None:
                continue
            if start <= e <= end:
                out.append((pd.Timestamp(y, m, 1), ltd, e))
    return out


# ---------------------------------------------------------------- basis and jumps (section 5, steps 3-5)
def basis(fut: pd.Series, ref_primary: pd.Series, ref_fallback: pd.Series,
          names: tuple = ("primary", "fallback")) -> tuple[pd.Series, pd.Series]:
    """Log futures minus log reference, stitched on returns so a reference switch is not a jump.
    Primary reference forward-filled from its first date; fallback only before the primary exists."""
    f = np.log(fut.where(fut > 0))
    cal = f.index
    p = np.log(ref_primary.where(ref_primary > 0))
    r = p.reindex(cal.union(p.index)).ffill().reindex(cal)
    alt = np.log(ref_fallback.where(ref_fallback > 0)).reindex(cal)
    used = pd.Series(names[0], index=cal, dtype=object)
    miss = r.isna()
    r = r.where(~miss, alt)
    used[miss] = names[1]
    d = f.diff() - r.diff()
    d[used != used.shift(1)] = 0.0
    b = d.fillna(0).cumsum()
    b[f.isna()] = np.nan
    return b, used


K_JUMP = 3


def raw_persistent_change(b: pd.Series, k: int = K_JUMP) -> pd.Series:
    """median(b[t:t+k]) - median(b[t-k:t]) without the reversal filter ('measured persistent change')."""
    n = len(b)
    out = np.full(n, np.nan)
    v = b.values
    for t in range(k, n - k + 1):
        pre, post = v[t - k:t], v[t:t + k]
        if np.isfinite(pre).sum() < 2 or np.isfinite(post).sum() < 2:
            continue
        out[t] = np.nanmedian(post) - np.nanmedian(pre)
    return pd.Series(out, index=b.index)


def persistent_jumps(b: pd.Series, k: int = K_JUMP) -> pd.Series:
    """J_t = median(b[t:t+k]) - median(b[t-k:t]); 0 if the day's own basis change has the opposite sign
    or is less than half of |J| (reversal or bad print)."""
    J = raw_persistent_change(b, k)
    D = b.diff()
    v, d = J.values.copy(), D.values
    for t in range(len(v)):
        if not np.isfinite(v[t]):
            continue
        if not np.isfinite(d[t]):
            v[t] = np.nan
            continue
        if np.sign(d[t]) != np.sign(v[t]) or abs(d[t]) < 0.5 * abs(v[t]):
            v[t] = 0.0
    return pd.Series(v, index=b.index)


LO, HI = -10, 8        # displacement search range
PRE, POST = 3, 3       # detection window
ZT, ZT_DISP = 2.5, 3.0
MIN_ABS = 0.15         # percent
VR = 10.0


def identify_rolls(symbol: str, fut_close: pd.Series, fut_volume: pd.Series, ref_primary: pd.Series,
                   ref_fallback: pd.Series, start, end, ref_names=("primary", "fallback")) -> pd.DataFrame:
    """Roll log for one market, PREREG section 5 step 6 (a port of the dev roll-QA code).
    Extra columns used by the back-adjustment: splice_date and adjust_log."""
    f = px(fut_close)
    cal = f.index
    b, used = basis(f, px(ref_primary), px(ref_fallback), ref_names)
    raw = fut_close.reindex(cal)
    vol = fut_volume.reindex(cal).fillna(0)
    J = persistent_jumps(b)
    st = max(pd.Timestamp(start), f.index[0] + pd.Timedelta(days=40))
    er = expected_rolls(symbol, cal, st, pd.Timestamp(end))
    inwin = pd.Series(False, index=cal)
    for _, _, e in er:
        i = cal.get_loc(e)
        inwin.iloc[max(i + LO - 3, 0):i + HI + 4] = True
    rows = []
    for _, _, e in er:
        i = cal.get_loc(e)
        a0, a1 = max(i - 130, 0), min(i + 40, len(cal))
        loc, lw = J.iloc[a0:a1], inwin.iloc[a0:a1]
        sc = loc[~lw].abs().replace(0, np.nan).median() * 1.4826
        thr = max(ZT * sc, MIN_ABS / 100)
        win = J.iloc[max(i - PRE, 0):i + POST + 1].dropna()
        suff = (raw.iloc[max(i - PRE - K_JUMP, 0):i + POST + K_JUMP + 1].notna().mean() >= 0.8
                and b.iloc[max(i - PRE - K_JUMP, 0):i + POST + K_JUMP + 1].notna().mean() >= 0.8)
        cand = win[win.abs() >= thr]
        det, gap, method = None, np.nan, ""
        if len(cand):
            det = cand.abs().idxmax()
            gap = J[det]
            method = "price gap"
        elif symbol in VOLCONF:
            for k in range(i - PRE - 1, i + POST + 1):
                pri = vol.iloc[k - 10:k].median()
                aft = vol.iloc[k:k + 3].median()
                if aft > VR * max(pri, 1):
                    det = cal[k + 1] if k + 1 < len(cal) else cal[k]
                    method = "volume switch"
                    gap = J.get(det, np.nan)
                    if not np.isfinite(gap) or gap == 0:
                        kk = cal.get_loc(det)
                        gap = b.iloc[kk:kk + K_JUMP].median() - b.iloc[kk - K_JUMP:kk].median()
                    break
        disp_date = None
        if det is None:
            outer = J.iloc[max(i + LO, 0):i + HI + 1].dropna()
            outer = outer[(outer.index < win.index[0]) | (outer.index > win.index[-1])] if len(win) else outer
            big = outer[outer.abs() >= max(ZT_DISP * sc, MIN_ABS / 100)]
            if len(big):
                disp_date = big.abs().idxmax()
        if not suff:
            ident, method, det = "no", "missing data", None
        elif det is not None:
            ident = "yes"
        elif disp_date is not None:
            ident, method, det = "no", "jump displaced from calendar", disp_date
            gap = J[disp_date]
        else:
            ident, method, det = "yes", "calendar (gap below detection)", e
            gap = b.iloc[i:i + K_JUMP].median() - b.iloc[i - K_JUMP:i].median()
        # Back-adjustment splice: detected day when identified by gap/volume; expected day otherwise
        # (calendar rolls, and unidentified rolls per step 7).
        if ident == "yes" and method in ("price gap", "volume switch"):
            splice, adj = det, gap
        else:
            splice = e
            adj = b.iloc[i:i + K_JUMP].median() - b.iloc[i - K_JUMP:i].median()
        rows.append(dict(
            symbol=symbol.replace("=F", ""), expected_roll_date=e.date(),
            detected_date=(det.date() if det is not None else ""),
            gap_pct=(round(gap * 100, 3) if np.isfinite(gap) else ""),
            identified=ident, method=method, ref=used.iloc[i],
            splice_date=splice.date(), adjust_log=float(adj) if np.isfinite(adj) else 0.0))
    return pd.DataFrame(rows)


def calendar_only_rolls(symbol: str, fut_close: pd.Series, ref_primary: pd.Series, ref_fallback: pd.Series,
                        start, end, shift: int = 0) -> pd.DataFrame:
    """Amendment 1: calendar-only expected splice days shifted by `shift` sessions (-1 or +1), with no
    gap detection. Adjustment = measured persistent change at the shifted day."""
    f = px(fut_close)
    cal = f.index
    b, _ = basis(f, px(ref_primary), px(ref_fallback))
    Jr = raw_persistent_change(b)
    st = max(pd.Timestamp(start), f.index[0] + pd.Timedelta(days=40))
    rows = []
    for _, _, e in expected_rolls(symbol, cal, st, pd.Timestamp(end)):
        d = shift_sessions(e, cal, shift)
        if d is None:
            continue
        j = Jr.get(d, np.nan)
        rows.append(dict(symbol=symbol.replace("=F", ""), expected_roll_date=e.date(), splice_date=d.date(),
                         identified="yes", method="calendar-only shift %+d" % shift,
                         adjust_log=float(j) if np.isfinite(j) else 0.0))
    return pd.DataFrame(rows)


def roll_gate(roll_log: pd.DataFrame) -> dict:
    """Proceed only if <= 10% of rolls are unidentified, overall and in 2001-04."""
    bad = float((roll_log["identified"] != "yes").mean())
    early = roll_log[pd.to_datetime(roll_log["expected_roll_date"]) <= "2004-12-31"]
    bad_early = float((early["identified"] != "yes").mean()) if len(early) else 0.0
    strict = float(roll_log["method"].isin(["price gap", "volume switch"]).mean())
    return dict(rolls=int(len(roll_log)), unidentified=bad, rolls_2001_04=int(len(early)),
                unidentified_2001_04=bad_early, strict_confirmed=strict,
                passes=bool(bad <= GATE_MAX_UNIDENTIFIED and bad_early <= GATE_MAX_UNIDENTIFIED))


# ---------------------------------------------------------------- back-adjustment (section 5, step 7)
def ratio_back_adjust(close: pd.Series, splices: pd.DataFrame) -> pd.Series:
    """For each splice day d, prices strictly before d are multiplied by exp(J_d) (new/old level).
    Returns within a contract are unchanged. Non-positive prices (CL on 2020-04-20) make a ratio
    undefined; there the price difference is carried onto the adjusted level instead."""
    c = close.astype(float)
    idx = c.index
    add = pd.Series(0.0, index=idx)
    for d, j in zip(pd.to_datetime(splices["splice_date"]), splices["adjust_log"].astype(float)):
        if d in add.index and np.isfinite(j):
            add.loc[d] += j
    after = add[::-1].cumsum()[::-1] - add          # sum of J over splices strictly after t
    factor = np.exp(after)
    factor_prev = np.exp(after + add)               # factor applied to prices before t (incl. splice day t-1 -> t)
    v = c.values
    adj = np.full(len(c), np.nan)
    last = None
    for t in range(len(c)):
        if not np.isfinite(v[t]):
            continue
        if last is None or (v[t] > 0 and v[last] > 0):
            adj[t] = v[t] * factor.iloc[t]
        else:
            adj[t] = adj[last] + (v[t] - v[last]) * factor_prev.iloc[t]
        last = t
    return pd.Series(adj, index=idx)


def adjusted_returns(close: pd.Series, adj: pd.Series) -> pd.Series:
    """Daily simple return of the held contract from the back-adjusted series."""
    r = adj / adj.shift(1) - 1.0
    bad = ((close <= 0) | (close.shift(1) <= 0)) & close.notna() & close.shift(1).notna()
    if bad.any():
        r[bad] = (adj.diff() / adj.shift(1).abs())[bad]
    return r


# ---------------------------------------------------------------- signals and sizing (sections 6, 8)
def period_ends(index: pd.DatetimeIndex, freq: str = "M") -> pd.DatetimeIndex:
    """Last session of each calendar month ('M') or week ending Friday ('W')."""
    s = pd.Series(index, index=index)
    key = index.to_period("M" if freq == "M" else "W-FRI")
    return pd.DatetimeIndex(s.groupby(key).max().values)


def trend_signal(adj_close: pd.Series, lookback_months: int = 12) -> pd.Series:
    """A1: sign of the trailing 12-month roll-adjusted return at each month-end."""
    m = adj_close.resample("ME").last()
    return np.sign(m / m.shift(lookback_months) - 1.0)


def _asof(adj: pd.Series, when: pd.DatetimeIndex) -> np.ndarray:
    """Last valid value at or before each date in `when` (NaN before the first observation)."""
    a = adj.dropna()
    pos = a.index.searchsorted(when, side="right") - 1
    vals = np.where(pos >= 0, a.values[np.clip(pos, 0, None)], np.nan)
    return vals


def signal_at(adj: pd.Series, dates: pd.DatetimeIndex, kind: str, lookbacks, sigma_ann: pd.Series) -> pd.Series:
    """Signal per market at the signal dates. kind: sign | avg_sign | volscaled."""
    now = _asof(adj, dates)
    parts = []
    for lb in lookbacks:
        past = _asof(adj, dates - pd.DateOffset(months=lb))
        with np.errstate(invalid="ignore", divide="ignore"):
            ret = np.where(past > 0, now / past - 1.0, np.nan)
        if kind == "volscaled":
            # A5 (Amendment 2): 12-month return divided by the 60-day annualized volatility, clipped to
            # [-1, 1]; the volatility is floored at VOL_FLOOR_ANN (5%) before dividing.
            sig = sigma_ann.reindex(dates).values
            sig = np.where(np.isnan(sig), np.nan, np.maximum(sig, VOL_FLOOR_ANN))
            with np.errstate(invalid="ignore", divide="ignore"):
                z = ret / np.where(sig > 0, sig * np.sqrt(lb / 12.0), np.nan)
            parts.append(np.clip(z, -1.0, 1.0))
        else:
            parts.append(np.sign(ret))
    return pd.Series(np.mean(parts, axis=0), index=dates)


def position_weights(signals: pd.DataFrame, sigma_ann: pd.DataFrame, target: float = TARGET_VOL,
                     gross_cap: float = GROSS_CAP) -> pd.DataFrame:
    """w_i = signal_i x (target / 16) / sigma_i; gross exposure capped at gross_cap. Missing -> 0."""
    w = signals * (target / N_MARKETS) / sigma_ann.where(sigma_ann > 0)
    w = w.replace([np.inf, -np.inf], np.nan).fillna(0.0)
    gross = w.abs().sum(axis=1)
    scale = (gross_cap / gross.where(gross > 0)).clip(upper=1.0).fillna(1.0)
    return w.mul(scale, axis=0)


# ---------------------------------------------------------------- backtest engine (sections 6-7)
def build_targets(weights: pd.DataFrame, cal: pd.DatetimeIndex) -> dict:
    """Execute at the close of the session after each signal date."""
    out = {}
    for d, row in weights.iterrows():
        j = cal.searchsorted(d, side="right")
        if j < len(cal):
            out[cal[j]] = row.values.astype(float)
    return out


def simulate(targets: dict, rets: pd.DataFrame, side_cost: pd.DataFrame, roll_sides: pd.DataFrame,
             overlay: bool = False, overlay_days: int = 63) -> dict:
    """Daily simulation on the master calendar.
    - The position held over day t (close t-1 -> close t) is the position set at the close of t-1.
    - Weights drift with returns between rebalances; a rebalance trades drifted -> target at the close.
    - Cost per side = pct cost + 1 tick / price, charged on traded notional.
    - A roll on day t costs 2 sides on the position held over day t.
    - overlay (A6): daily leverage = 10% / 63-day realized vol of the unlevered strategy's daily gross
      returns through the prior close.
    Returns full-sample daily gross return, cost and turnover series, plus execution dates."""
    idx = rets.index
    R = rets.fillna(0.0).values
    SC = side_cost.reindex(index=idx, columns=rets.columns).values
    RS = roll_sides.reindex(index=idx, columns=rets.columns).fillna(0.0).values
    n = R.shape[1]
    h = np.zeros(n)
    gross = np.zeros(len(idx))
    cost = np.zeros(len(idx))
    lev = 1.0
    base_hist: list[float] = []
    execs = []
    for t, d in enumerate(idx):
        rp = float(h @ R[t])
        denom = 1.0 + rp
        hd = h * (1.0 + R[t]) / denom if denom != 0 else h.copy()
        c = 0.0
        if d in targets:
            tgt = targets[d] * lev
            c += float(np.nansum(np.abs(tgt - hd) * SC[t]))
            hd = tgt.copy()
            execs.append(d)
        c += float(np.nansum(np.abs(hd) * RS[t] * SC[t]))
        h = hd
        gross[t] = rp
        cost[t] = c
        if overlay:
            base_hist.append(rp / lev if lev else rp)
            if len(base_hist) >= overlay_days:
                pv = float(np.std(base_hist[-overlay_days:], ddof=1) * np.sqrt(ANN))
                lev = min(TARGET_VOL / pv, GROSS_CAP) if pv > 0 else 1.0
    return dict(gross=pd.Series(gross, index=idx), cost=pd.Series(cost, index=idx),
                execs=pd.DatetimeIndex(execs))


# ---------------------------------------------------------------- metrics (sections 10-11)
def sharpe_monthly(daily: pd.Series) -> float:
    m = (1.0 + daily).groupby(daily.index.to_period("M")).prod() - 1.0
    sd = m.std(ddof=1)
    return float(m.mean() / sd * np.sqrt(12)) if len(m) > 2 and sd > 0 else np.nan


def clustered_lb(daily: pd.Series, cluster: str = "D") -> float:
    """95% lower bound of the mean daily excess return. 'D': one cluster per day (plain SE).
    'M': month clusters, cluster-robust SE."""
    x = daily.dropna()
    n = len(x)
    if n < 3:
        return np.nan
    mu = float(x.mean())
    if cluster == "D":
        se = float(x.std(ddof=1) / np.sqrt(n))
    else:
        g = (x - mu).groupby(x.index.to_period("M")).sum()
        G = len(g)
        se = float(np.sqrt((g ** 2).sum() * G / (G - 1)) / n)
    return mu - 1.96 * se


def quarters_positive(daily: pd.Series) -> tuple[int, int]:
    q = (1.0 + daily).groupby(daily.index.to_period("Q")).prod() - 1.0
    return int((q > 0).sum()), int(len(q))


def window(s: pd.Series, span) -> pd.Series:
    return s[(s.index >= span[0]) & (s.index <= span[1])]


def summarize_run(nets: dict, execs: pd.DatetimeIndex, span) -> dict:
    net = window(nets["base"], span)
    stress = window(nets.get("stress", nets["base"]), span)
    extra = window(nets.get("extra", nets["base"]), span)
    qp, qn = quarters_positive(net)
    ex = execs[(execs >= span[0]) & (execs <= span[1])]
    months = len(pd.DatetimeIndex(ex).to_period("M").unique())
    half = net.index[len(net) // 2] if len(net) else None
    halves = ([float((1 + net[net.index < half]).prod() - 1), float((1 + net[net.index >= half]).prod() - 1)]
              if half is not None else [np.nan, np.nan])
    return dict(
        monthly_rebalances=int(months), executions=int(len(ex)),
        sharpe_base=sharpe_monthly(net),
        sharpe_stress=sharpe_monthly(stress),
        sharpe_extra=sharpe_monthly(extra),
        total_base=float((1 + net).prod() - 1),
        total_stress=float((1 + stress).prod() - 1),
        mean_daily_base=float(net.mean()) if len(net) else np.nan,
        mean_daily_stress=float(stress.mean()) if len(stress) else np.nan,
        lb95_day=clustered_lb(net, "D"),
        lb95_month=clustered_lb(net, "M"),
        quarters_positive=qp, quarters=qn,
        halves_total=halves,
    )


# ---------------------------------------------------------------- data assembly
def master_calendar(closes: dict) -> pd.DatetimeIndex:
    idx = None
    for s in UNIVERSE:
        i = closes[s].dropna().index
        idx = i if idx is None else idx.union(i)
    return pd.DatetimeIndex(idx).sort_values()


def load_market_data(allow_test: bool, src: Path = SRC) -> dict:
    """Load futures and reference bars. Without allow_test every series is cut before 2016-01-01."""
    fut = {s: load(s, allow_test, src) for s in UNIVERSE}
    refs = sorted({r for s in UNIVERSE for r in REF[s]} - set(UNIVERSE))
    ref = {s: load(s, allow_test, src) for s in refs}
    for s in UNIVERSE:
        ref[s] = fut[s]
    etf = {s: load(s, allow_test, src) for s in ['SPY', 'IEF']}
    for _, df in list(fut.items()) + list(ref.items()) + list(etf.items()):
        guard_dates(df.index, allow_test)
    return dict(fut=fut, ref=ref, etf=etf)


def build_rolls(data: dict, start, end, mode: str = 'detect', shift: int = 0) -> pd.DataFrame:
    logs = []
    for s in UNIVERSE:
        f = data['fut'][s]
        p, q = REF[s]
        if mode == 'detect':
            logs.append(identify_rolls(s, f['close'], f['volume'], data['ref'][p]['close'],
                                       data['ref'][q]['close'], start, end, (p, q)))
        else:
            logs.append(calendar_only_rolls(s, f['close'], data['ref'][p]['close'],
                                            data['ref'][q]['close'], start, end, shift))
    return pd.concat(logs, ignore_index=True)


def build_panel(data: dict, rolls: pd.DataFrame, allow_test: bool) -> dict:
    """Back-adjusted closes, daily held-contract returns, raw closes and roll flags on the master calendar."""
    closes = {s: px(data['fut'][s]['close']) for s in UNIVERSE}
    cal = master_calendar(closes)
    guard_dates(cal, allow_test)
    adj, rets, raw, rollflag = {}, {}, {}, {}
    for s in UNIVERSE:
        c = closes[s]
        rl = rolls[rolls['symbol'] == s.replace('=F', '')]
        a = ratio_back_adjust(c, rl)
        r = adjusted_returns(c, a)
        adj[s] = a.reindex(cal)
        rets[s] = r.reindex(cal)
        raw[s] = c.reindex(cal)
        fl = pd.Series(0.0, index=cal)
        for d in pd.to_datetime(rl['splice_date']):
            j = cal.searchsorted(d)
            if j < len(cal):
                fl.iloc[j] = 2.0  # each roll = 2 sides
        rollflag[s] = fl
    return dict(cal=cal, adj=pd.DataFrame(adj), rets=pd.DataFrame(rets), raw=pd.DataFrame(raw),
                rollflag=pd.DataFrame(rollflag))


def side_costs(panel: dict, pct: float, ticks: bool = True) -> pd.DataFrame:
    raw = panel['raw'].ffill()
    out = pd.DataFrame(pct, index=raw.index, columns=raw.columns)
    if ticks:
        for s in raw.columns:
            out[s] = out[s] + TICK[s] / raw[s].abs().where(raw[s].abs() > 0)
    return out.fillna(pct)


def sigma_ann(rets: pd.DataFrame, days: int) -> pd.DataFrame:
    return rets.rolling(days, min_periods=days).std(ddof=1) * np.sqrt(ANN)


# ---------------------------------------------------------------- strategy runs
def run_variant(panel: dict, spec: dict, span, costs: dict = COSTS, targets_override=None,
                ticks: bool = True) -> dict:
    cal = panel['cal']
    vol_days = spec.get('vol_days', VOL_DAYS)
    sig_adj = panel['adj'].ffill()
    ends = period_ends(cal, spec['freq'])
    sg_asof = sigma_ann(panel['rets'], vol_days).ffill()
    if vol_days == VOL_DAYS:
        # Amendment 2: floor the 60-day vol used for section 6 sizing (and A5) at 5% annualized.
        sg_asof = sg_asof.clip(lower=VOL_FLOOR_ANN)
    if targets_override is None:
        S = pd.DataFrame({s: signal_at(sig_adj[s], ends, spec['signal'], spec['lookbacks'], sg_asof[s])
                          for s in panel['adj'].columns})
    else:
        S = targets_override
    W = position_weights(S, sg_asof.reindex(ends))
    tg = build_targets(W, cal)
    nets, res = {}, None
    for name, pct in costs.items():
        res = simulate(tg, panel['rets'], side_costs(panel, pct, ticks=ticks), panel['rollflag'],
                       overlay=spec.get('overlay', False))
        nets[name] = res['gross'] - res['cost']
    out = summarize_run(nets, res['execs'], span)
    out['_nets'] = nets
    return out


def long_only_targets(panel: dict, ends: pd.DatetimeIndex) -> pd.DataFrame:
    """Control 1: long-only equal-risk (inverse-vol) basket of the same markets."""
    return panel['adj'].ffill().reindex(ends).notna().astype(float)


def run_6040(data: dict, panel: dict, span) -> dict:
    """Control 3: 60/40 SPY/IEF, monthly rebalance at the next close, total returns (adjclose),
    same per-side pct costs, no futures ticks or rolls."""
    cal = panel['cal']
    px2 = {}
    for s in ['SPY', 'IEF']:
        df = data['etf'][s]
        px2[s] = (df['adjclose'] if 'adjclose' in df else df['close']).reindex(cal).ffill()
    P = pd.DataFrame(px2)
    rets = P.pct_change(fill_method=None)
    ends = period_ends(cal, 'M')
    W = pd.DataFrame({'SPY': 0.6, 'IEF': 0.4}, index=ends)
    W[P.reindex(ends).isna()] = 0.0
    tg = build_targets(W, cal)
    nets = {}
    zero_roll = pd.DataFrame(0.0, index=cal, columns=P.columns)
    for name, pct in COSTS.items():
        sc = pd.DataFrame(pct, index=cal, columns=P.columns)
        res = simulate(tg, rets, sc, zero_roll)
        nets[name] = res['gross'] - res['cost']
    return summarize_run(nets, res['execs'], span)


def run_random_sign(panel: dict, span, draws: int = RANDOM_SIGN_DRAWS, seed: int = RANDOM_SEED) -> dict:
    """Control 2: random-sign control, `draws` draws, same volatility targeting, base costs."""
    rng = np.random.default_rng(seed)
    ends = period_ends(panel['cal'], 'M')
    cols = list(panel['adj'].columns)
    avail = panel['adj'].ffill().reindex(ends).notna().values
    sharpes = []
    for _ in range(draws):
        S = pd.DataFrame(rng.choice([-1.0, 1.0], size=(len(ends), len(cols))) * avail, index=ends, columns=cols)
        r = run_variant(panel, VARIANTS['A1'], span, costs={'base': COSTS['base']}, targets_override=S)
        sharpes.append(r['sharpe_base'])
    sh = np.array(sharpes, dtype=float)
    return dict(draws=int(draws), median=float(np.nanmedian(sh)), p95=float(np.nanpercentile(sh, RANDOM_SIGN_BAR_PCT)),
                _sharpes=sh)


def beats_random_sign(primary_sharpe: float, rs: dict) -> bool:
    """Amendment 2: the primary beats the random-sign control only if its net Sharpe is strictly above
    the 95th percentile of the draws. The median is reported, not used as the bar."""
    bar = rs['p95']
    return bool(np.isfinite(primary_sharpe) and np.isfinite(bar) and primary_sharpe > bar)


def amendment1_check(primary_by_window: dict, shifted_by_window: dict) -> dict:
    """Amendment 1, as clarified by Amendment 2: FAIL if, in either the -1-day or the +1-day shifted run,
    in any scored window where the primary passes, either the net Sharpe or the net mean excess return
    is <= 0. Reading used here: scored at the 0.10% verdict floor; a non-finite value counts as a flip."""
    flips = []
    for wname, p in primary_by_window.items():
        if not (p['sharpe_stress'] > 0):
            continue
        for shift, s in shifted_by_window[wname].items():
            if not (s['sharpe_stress'] > 0) or not (s['mean_daily_stress'] > 0):
                flips.append((wname, shift))
    return dict(flips=flips, passes=not flips)


def strip(d: dict) -> dict:
    return {k: v for k, v in d.items() if not k.startswith('_')}


def run_study(mode: str, allow_test: bool, src: Path = SRC, draws: int = RANDOM_SIGN_DRAWS) -> dict:
    """Full study run. mode 'dev' scores 2001-2015; mode 'test' scores 2016-01..2026-11 and the recent check."""
    if mode == 'test' and not allow_test:
        raise HoldoutError('the test run needs --test')
    if not prereg_ok():
        raise RuntimeError('PREREG.md hash does not match the locked Amendment 2 hash; refusing to run')
    data = load_market_data(allow_test, src)
    last = TEST[1] if allow_test else DEV[1]
    rolls = build_rolls(data, DEV[0], last, 'detect')
    gate = roll_gate(rolls[pd.to_datetime(rolls['expected_roll_date']) <= DEV[1]])
    gate_test = (roll_gate(rolls[pd.to_datetime(rolls['expected_roll_date']) >= TEST[0]])
                 if allow_test else None)
    panel = build_panel(data, rolls, allow_test)
    spans = {'dev': DEV} if mode == 'dev' else {'test': TEST, 'recent': RECENT}
    shifted = {}
    for sh in (-1, 1):
        rl = build_rolls(data, DEV[0], last, 'calendar', sh)
        shifted[sh] = build_panel(data, rl, allow_test)
    report = dict(mode=mode, roll_gate_dev=gate, windows={})
    if gate_test is not None:
        report['roll_gate_test'] = gate_test
    prim_stress, shift_stress = {}, {}
    for wname, span in spans.items():
        w = {}
        for v, spec in list(VARIANTS.items()) + list(NEIGHBORS.items()):
            w[v] = strip(run_variant(panel, spec, span))
        w['control_long_only'] = strip(run_variant(
            panel, VARIANTS['A1'], span,
            targets_override=long_only_targets(panel, period_ends(panel['cal'], 'M'))))
        rs = run_random_sign(panel, span, draws)
        w['control_random_sign'] = strip(rs)
        w['control_6040'] = strip(run_6040(data, panel, span))
        w['amend1'] = {}
        shift_stress[wname] = {}
        for sh, pnl in shifted.items():
            r = run_variant(pnl, VARIANTS['A1'], span)
            w['amend1']['shift%+d' % sh] = strip(r)
            shift_stress[wname][sh] = r
        prim = run_variant(panel, VARIANTS['A1'], span)
        prim_stress[wname] = prim
        a1 = w['A1']
        if mode == 'dev':
            w['dev_screen'] = dict(
                sharpe_stress=a1['sharpe_stress'],
                stop=bool(a1['sharpe_stress'] <= 0.10 or not gate['passes'] or a1['monthly_rebalances'] < 75))
        else:
            checks = {
                '1_rebalances>=120': a1['monthly_rebalances'] >= 120,
                '2_net_sharpe>=0.40': a1['sharpe_base'] >= 0.40,
                '3_lb95_day>0': a1['lb95_day'] > 0,
                '4_positive_at_0.10pct': a1['total_stress'] > 0,
                '5_most_quarters_positive': a1['quarters_positive'] > a1['quarters'] / 2,
                '7_beats_controls': (a1['sharpe_base'] > w['control_long_only']['sharpe_base']
                                      and beats_random_sign(a1['sharpe_base'], rs)
                                      and a1['sharpe_base'] > w['control_6040']['sharpe_base']),
                '8_halves_positive': all(h > 0 for h in a1['halves_total']),
                '8_neighbors_positive': all(w[k]['total_base'] > 0 for k in NEIGHBORS),
            }
            if wname == 'test':
                checks['6_recent_positive'] = run_variant(panel, VARIANTS['A1'], RECENT)['total_base'] > 0
            w['pass_bar'] = {k: bool(v) for k, v in checks.items()}
        report['windows'][wname] = w
    report['amendment1'] = amendment1_check(prim_stress, shift_stress)
    return report


# ---------------------------------------------------------------- roll QA comparison (no returns)
def roll_qa(src: Path = SRC) -> dict:
    data = load_market_data(False, src)
    rolls = build_rolls(data, DEV[0], DEV[1], 'detect')
    out = dict(gate=roll_gate(rolls))
    ref_path = HERE / 'rolls_dev_log.csv'
    if not ref_path.exists():
        ref_path = HERE / 'rolls_dev.csv'
    L = pd.read_csv(ref_path, keep_default_na=False)
    cols = list(L.columns)
    A = rolls[cols].reset_index(drop=True)
    mism = {}
    if len(A) == len(L):
        for c in cols:
            if c == 'gap_pct':
                a = pd.to_numeric(A[c], errors='coerce')
                b = pd.to_numeric(L[c], errors='coerce')
                mism[c] = int((~(np.isclose(a, b, atol=1.1e-3) | (a.isna() & b.isna()))).sum())
            else:
                mism[c] = int((A[c].astype(str).values != L[c].astype(str).values).sum())
    out.update(rows_built=int(len(A)), rows_logged=int(len(L)), mismatches=mism, compared_with=ref_path.name)
    return out


def coverage(allow_test: bool, src: Path = SRC) -> None:
    for s in UNIVERSE:
        df = load(s, allow_test, src)
        print(s, len(df), df.index.min().date() if len(df) else '-', df.index.max().date() if len(df) else '-')


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--test', action='store_true', help='allow 2016+ dates (single holdout run only)')
    ap.add_argument('--check', action='store_true', help='load data and print coverage only')
    ap.add_argument('--roll-qa', action='store_true', help='rebuild dev roll log and compare (no returns)')
    ap.add_argument('--run', choices=['dev', 'test'], help='run the study (only when it is the active study)')
    ap.add_argument('--src', default=str(SRC), help='folder with saved Yahoo v8 JSON')
    ap.add_argument('--draws', type=int, default=RANDOM_SIGN_DRAWS)
    a = ap.parse_args(argv)
    src = Path(a.src)
    if a.run == 'test' and not a.test:
        print('refused: the test run needs --test', file=sys.stderr)
        return 2
    if a.check:
        coverage(a.test, src)
        return 0
    if a.roll_qa:
        if a.test:
            print('refused: roll QA here is the dev check only', file=sys.stderr)
            return 2
        print(json.dumps(roll_qa(src), indent=2, default=str))
        return 0
    if a.run:
        rep = run_study(a.run, a.test, src, a.draws)
        print(json.dumps(rep, indent=2, default=str))
        return 0
    print('No mode given: nothing is run. Use --check, --roll-qa, or --run dev|test. See PREREG.md.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
