#!/usr/bin/env python3
"""Study A: futures trend-following. SKELETON ONLY.

Planning stage: no strategy returns or backtests have been run.
Rules are locked in PREREG.md. Dates >= 2016-01-01 are refused unless --test is passed,
and --test is meant for the single holdout run.

Data: Yahoo v8 chart API daily JSON saved under ../scratch/ (direct HTTP, never yfinance).
"""
from __future__ import annotations

import argparse
import datetime as dt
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
COSTS = {"base": 0.0005, "stress": 0.0010, "extra": 0.0015}  # per side; plus 1 tick per side
GATE_MAX_UNIDENTIFIED = 0.10


class HoldoutError(RuntimeError):
    pass


def guard_dates(index: pd.DatetimeIndex, allow_test: bool) -> None:
    """Refuse any date on or after 2016-01-01 unless the holdout run was requested."""
    if not allow_test and len(index) and index.max() >= HOLDOUT_START:
        raise HoldoutError("dates >= 2016-01-01 are locked; pass --test only for the single holdout run")


# ---------------------------------------------------------------- loader
def load(symbol: str, allow_test: bool = False, src: Path = SRC) -> pd.DataFrame:
    """Load saved Yahoo v8 daily bars. Without allow_test, rows >= 2016-01-01 are dropped at load."""
    path = src / ("yahoo_" + symbol.replace("^", "%5E") + ".json")
    res = json.load(open(path))["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    idx = pd.to_datetime([dt.datetime.fromtimestamp(t, NY).date() for t in res["timestamp"]])
    df = pd.DataFrame({k: q[k] for k in ["open", "high", "low", "close", "volume"]}, index=idx, dtype=float)
    df = df[~df.index.duplicated()].sort_index()
    if not allow_test:
        df = df[df.index < HOLDOUT_START]
    guard_dates(df.index, allow_test)
    return df


def clean_bad_prints(close: pd.Series) -> pd.Series:
    """Drop isolated closes with |move| > 8% that reverse by > 8% next session."""
    r = np.log(close.where(close > 0)).diff()
    bad = (r.abs() > 0.08) & (np.sign(r) != np.sign(r.shift(-1))) & (r.shift(-1).abs() > 0.08)
    return close[~bad.fillna(False)]


# ---------------------------------------------------------------- roll calendar
def _bd_before(d, cal, n):
    p = cal[cal < d]
    return p[-n] if len(p) >= n else None


def third_weekday(y, m, wd):
    d = pd.Timestamp(y, m, 1)
    return d + pd.Timedelta(days=(wd - d.weekday()) % 7) + pd.Timedelta(days=14)


def expected_rolls(symbol: str, cal: pd.DatetimeIndex, start, end) -> pd.DataFrame:
    """Exchange-calendar expected splice days. TODO: port the locked calendar from scratch/cal2.py
    (LTD rules and vendor splice offsets in PREREG.md section 5) before the dev run."""
    raise NotImplementedError("calendar port pending; see PREREG.md section 5")


# ---------------------------------------------------------------- roll adjust
def basis(fut: pd.Series, ref_primary: pd.Series, ref_fallback: pd.Series) -> pd.Series:
    """Log futures minus log reference, stitched on returns so a reference switch is not a jump."""
    f = np.log(fut.where(fut > 0))
    cal = f.index
    p = np.log(ref_primary.where(ref_primary > 0))
    r = p.reindex(cal.union(p.index)).ffill().reindex(cal)
    alt = np.log(ref_fallback.where(ref_fallback > 0)).reindex(cal)
    used = pd.Series(0, index=cal)
    miss = r.isna()
    r = r.where(~miss, alt)
    used[miss] = 1
    d = f.diff() - r.diff()
    d[used != used.shift(1)] = 0.0
    b = d.fillna(0).cumsum()
    b[f.isna()] = np.nan
    return b


def persistent_jumps(b: pd.Series, k: int = 3) -> pd.Series:
    """J_t = median(b[t:t+k]) - median(b[t-k:t]); zeroed on reversal or bad print."""
    raise NotImplementedError("see scratch/qa2.py jumps(); port before the dev run")


def identify_rolls(symbol: str, allow_test: bool = False) -> pd.DataFrame:
    """Return the roll log with the PREREG section 5 columns. Dev QA already produced rolls_dev.csv."""
    raise NotImplementedError("port from scratch/qa2.py; test-window rolls only with --test")


def roll_gate(roll_log: pd.DataFrame) -> bool:
    """True if the study may proceed (<= 10% unidentified, overall and in 2001-04)."""
    bad = (roll_log["identified"] != "yes").mean()
    early = roll_log[pd.to_datetime(roll_log["expected_roll_date"]) <= "2004-12-31"]
    bad_early = (early["identified"] != "yes").mean() if len(early) else 0.0
    return bad <= GATE_MAX_UNIDENTIFIED and bad_early <= GATE_MAX_UNIDENTIFIED


def ratio_back_adjust(close: pd.Series, roll_log: pd.DataFrame) -> pd.Series:
    """Ratio back-adjustment: remove each splice-day basis jump from all earlier prices."""
    raise NotImplementedError("ratio back-adjustment; see PREREG.md section 5 step 7")


# ---------------------------------------------------------------- signal
def trend_signal(adj_close: pd.Series, lookback_months: int = 12) -> pd.Series:
    """A1: sign of the trailing 12-month roll-adjusted return at each month-end."""
    m = adj_close.resample("ME").last()
    return np.sign(m / m.shift(lookback_months) - 1.0)


def position_weights(signals: pd.DataFrame, adj_returns: pd.DataFrame, vol_days: int = 60,
                     target: float = 0.10, gross_cap: float = 4.0) -> pd.DataFrame:
    """w_i = sign_i x (target / N) / sigma_i, gross capped."""
    raise NotImplementedError("position sizing")


# ---------------------------------------------------------------- backtest
def backtest(weights: pd.DataFrame, adj_returns: pd.DataFrame, roll_log: pd.DataFrame,
             cost_per_side: float = COSTS["base"], ticks: bool = True) -> pd.Series:
    """Monthly rebalance at next close, costs per side plus 1 tick, rolls as 2 sides.
    NOT RUN. Do not call during planning."""
    raise NotImplementedError("backtest intentionally not implemented/run at planning stage")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--test", action="store_true", help="allow 2016+ dates (single holdout run only)")
    ap.add_argument("--check", action="store_true", help="load dev data and print coverage only")
    a = ap.parse_args(argv)
    if a.check:
        for s in UNIVERSE:
            df = load(s, allow_test=a.test)
            print(s, len(df), df.index.min().date() if len(df) else "-", df.index.max().date() if len(df) else "-")
        return 0
    print("Skeleton only: no backtest is run. See PREREG.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
