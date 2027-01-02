"""Calendar-time portfolio construction and Newey-West (1987) HAC inference
for overlapping event-study holding periods.

Why this exists:
When event holds last H=20..60 trading days, event-level trades overlap in
calendar time and share common market/sector/small-cap shocks. Even day-clustered
standard errors (clustering by signal entry date) ignore serial overlap across
consecutive entry dates and can severely overstate t-statistics. Following
Barber & Lyon (1997), Lyon, Barber & Tsai (1999), and Mitchell & Stafford (2000),
forming a daily calendar-time portfolio of all currently active positions and
testing its daily excess return with Newey-West HAC standard errors eliminates
cross-sectional correlation bias and accounts for residual autocorrelation.

References:
- Newey & West (1987), "A Simple, Positive Semi-Definite, Heteroskedasticity
  and Autocorrelation Consistent Covariance Matrix", Econometrica 55(3), 703-708.
- Barber & Lyon (1997), "Detecting long-run abnormal stock returns", JFE 43(3).
- Lyon, Barber & Tsai (1999), "Improved Methods for Tests of Long-Run Abnormal
  Stock Returns", Journal of Finance 54(1), 165-201.
- Mitchell & Stafford (2000), "Managerial Decisions and Long-Term Stock Price
  Performance", Journal of Business 73(3), 287-329.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable, Mapping, Sequence

import numpy as np
import pandas as pd
from scipy.stats import norm, t as student_t


@dataclass(frozen=True)
class NeweyWestResult:
    """Newey-West HAC test for the mean of a time series."""

    n_obs: int
    mean: float
    std: float
    se_nw: float
    t_stat: float
    p_value_two_sided: float
    lb95: float
    ub95: float
    lags: int
    sharpe_per_period: float
    sharpe_annualized: float | None


@dataclass(frozen=True)
class CalendarTimeResult:
    """Daily calendar-time portfolio excess-return series and HAC inference."""

    daily: pd.DataFrame  # columns: strat_ret, control_ret, excess_ret, n_active
    nw_excess: NeweyWestResult
    nw_strat: NeweyWestResult
    n_events_used: int
    active_days: int
    mean_active_positions: float
    mode: str  # "daily_panel" or "amortized_events"


def default_nw_lags(n_obs: int) -> int:
    """Newey-West (1994) plug-in bandwidth floor(4 * (T/100)^(2/9))."""
    if n_obs <= 1:
        return 0
    return int(math.floor(4.0 * ((n_obs / 100.0) ** (2.0 / 9.0))))


def newey_west_mean_test(
    series: Sequence[float] | np.ndarray | pd.Series,
    lags: int | None = None,
    alpha: float = 0.05,
    periods_per_year: float | None = 252.0,
) -> NeweyWestResult:
    """Compute Newey-West (1987) HAC standard error, t-stat, and one-sided LB95
    for the sample mean of a 1D time series.

    Uses the Bartlett kernel w_l = 1 - l / (L + 1) for l = 1..L, which guarantees
    a positive semi-definite long-run variance estimate.
    """
    arr = np.asarray(series, dtype=float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n < 2:
        raise ValueError(f"Need at least 2 finite observations, got {n}")

    mu = float(np.mean(arr))
    resid = arr - mu
    std = float(np.std(arr, ddof=1))

    l_max = default_nw_lags(n) if lags is None else int(lags)
    l_max = max(0, min(l_max, n - 1))

    # Sample autocovariances gamma_0 + 2 * sum_{l=1..L} w_l * gamma_l
    # Divided by (n - 1) for small-sample degrees-of-freedom adjustment on gamma_0
    gamma0 = float(np.dot(resid, resid)) / n
    lrv = gamma0
    for lag in range(1, l_max + 1):
        weight = 1.0 - lag / (l_max + 1.0)
        gamma_l = float(np.dot(resid[lag:], resid[:-lag])) / n
        lrv += 2.0 * weight * gamma_l

    # Finite-sample adjustment n / (n - 1) and guard against floating-point <= 0
    lrv = max(lrv * (n / (n - 1.0)), 0.0)
    se = math.sqrt(lrv / n)

    if se <= 1e-15:
        t_stat = 0.0 if abs(mu) <= 1e-15 else math.copysign(math.inf, mu)
        p_val = 1.0 if abs(mu) <= 1e-15 else 0.0
        crit = float(student_t.ppf(1.0 - alpha, df=n - 1))
        lb = mu
        ub = mu
    else:
        t_stat = mu / se
        p_val = float(2.0 * student_t.sf(abs(t_stat), df=n - 1))
        crit = float(student_t.ppf(1.0 - alpha, df=n - 1))
        lb = mu - crit * se
        ub = mu + crit * se

    sr_per = 0.0 if std <= 1e-15 else mu / std
    sr_ann = (sr_per * math.sqrt(periods_per_year)) if periods_per_year is not None else None

    return NeweyWestResult(
        n_obs=n,
        mean=mu,
        std=std,
        se_nw=se,
        t_stat=float(t_stat),
        p_value_two_sided=p_val,
        lb95=float(lb),
        ub95=float(ub),
        lags=l_max,
        sharpe_per_period=float(sr_per),
        sharpe_annualized=float(sr_ann) if sr_ann is not None else None,
    )


def build_calendar_time_from_daily_panel(
    events: pd.DataFrame,
    daily_returns: pd.DataFrame,
    control_daily_returns: pd.Series | None = None,
    min_positions: int = 1,
    lags: int | None = None,
    periods_per_year: float = 252.0,
) -> CalendarTimeResult:
    """Build an exact daily mark-to-market calendar-time portfolio from event
    windows and a daily return panel.

    Parameters
    ----------
    events : pd.DataFrame
        Must have columns symbol, entry_date, exit_date. Optional column
        roundtrip_cost (decimal, e.g. 0.015 for 1.5%) is deducted half on
        entry_date and half on exit_date.
    daily_returns : pd.DataFrame
        Index = sorted trading dates (convertible to Timestamp), columns = symbols,
        values = daily simple returns.
    control_daily_returns : pd.Series | None
        Optional daily simple return of the benchmark / same-date random control.
        If None, uses the equal-weight cross-sectional mean of daily_returns
        on each date.
    min_positions : int, default 1
        Drop calendar days with fewer than min_positions active event positions.
    lags : int | None, default None
        Newey-West lags (defaults to automatic plug-in rule).
    """
    required = {"symbol", "entry_date", "exit_date"}
    missing = required - set(events.columns)
    if missing:
        raise ValueError(f"events missing required columns: {sorted(missing)}")

    panel = daily_returns.copy()
    panel.index = pd.to_datetime(panel.index)
    panel = panel.sort_index()
    dates = panel.index

    if control_daily_returns is None:
        ctrl = panel.mean(axis=1, skipna=True)
    else:
        ctrl = control_daily_returns.copy()
        ctrl.index = pd.to_datetime(ctrl.index)
        ctrl = ctrl.reindex(dates)

    # Accumulate sum of daily returns and active position counts per date
    sum_ret = np.zeros(len(dates), dtype=float)
    n_active = np.zeros(len(dates), dtype=int)
    date_to_idx = {d: i for i, d in enumerate(dates)}

    has_cost = "roundtrip_cost" in events.columns
    used = 0
    for row in events.itertuples(index=False):
        sym = getattr(row, "symbol")
        if sym not in panel.columns:
            continue
        start = pd.Timestamp(getattr(row, "entry_date"))
        end = pd.Timestamp(getattr(row, "exit_date"))
        if end < start:
            continue
        i0 = int(dates.searchsorted(start, side="left"))
        i1 = int(dates.searchsorted(end, side="right")) - 1
        if i0 > i1 or i0 >= len(dates) or i1 < 0:
            continue
        col_vals = panel[sym].to_numpy(dtype=float)[i0 : i1 + 1]
        valid = np.isfinite(col_vals)
        if not np.any(valid):
            continue
        used += 1
        cost = float(getattr(row, "roundtrip_cost")) if has_cost else 0.0
        adj = col_vals.copy()
        if cost != 0.0:
            first_v = int(np.argmax(valid))
            last_v = len(valid) - 1 - int(np.argmax(valid[::-1]))
            adj[first_v] -= 0.5 * cost
            adj[last_v] -= 0.5 * cost
        idxs = np.arange(i0, i1 + 1)[valid]
        sum_ret[idxs] += adj[valid]
        n_active[idxs] += 1

    keep = n_active >= min_positions
    if int(np.sum(keep)) < 2:
        raise ValueError(f"Fewer than 2 calendar days with >= {min_positions} active positions.")

    strat_ret = np.zeros(len(dates), dtype=float)
    strat_ret[keep] = sum_ret[keep] / n_active[keep]

    df = pd.DataFrame(
        {
            "strat_ret": strat_ret[keep],
            "control_ret": ctrl.to_numpy(dtype=float)[keep],
            "n_active": n_active[keep],
        },
        index=dates[keep],
    )
    df["excess_ret"] = df["strat_ret"] - df["control_ret"]
    df = df.dropna(subset=["strat_ret", "control_ret", "excess_ret"])

    nw_excess = newey_west_mean_test(df["excess_ret"], lags=lags, periods_per_year=periods_per_year)
    nw_strat = newey_west_mean_test(df["strat_ret"], lags=lags, periods_per_year=periods_per_year)

    return CalendarTimeResult(
        daily=df,
        nw_excess=nw_excess,
        nw_strat=nw_strat,
        n_events_used=used,
        active_days=len(df),
        mean_active_positions=float(df["n_active"].mean()),
        mode="daily_panel",
    )


def build_calendar_time_from_events(
    events: pd.DataFrame,
    trading_days: Sequence[pd.Timestamp] | pd.DatetimeIndex | None = None,
    min_positions: int = 1,
    lags: int | None = None,
    periods_per_year: float = 252.0,
) -> CalendarTimeResult:
    """Build an approximate calendar-time portfolio directly from event-level
    holding-period returns when a full daily price panel is unavailable.

    Each event's holding-period return ret (and control_ret, default 0.0)
    is geometrically amortized across its H active trading days:
        r_daily = (1 + r_hold)^(1/H) - 1
    Note: geometric amortization smooths intrahold path volatility, so daily
    standard deviation is lower than true mark-to-market daily returns; use
    lags >= holding period or prefer build_calendar_time_from_daily_panel
    whenever daily bars are available.

    Parameters
    ----------
    events : pd.DataFrame
        Must contain entry_date, exit_date, ret. Optional control_ret
        (defaults to 0.0).
    """
    required = {"entry_date", "exit_date", "ret"}
    missing = required - set(events.columns)
    if missing:
        raise ValueError(f"events missing required columns: {sorted(missing)}")

    ev = events.copy()
    ev["entry_date"] = pd.to_datetime(ev["entry_date"])
    ev["exit_date"] = pd.to_datetime(ev["exit_date"])
    if "control_ret" not in ev.columns:
        ev["control_ret"] = 0.0

    if trading_days is None:
        start_d = ev["entry_date"].min()
        end_d = ev["exit_date"].max()
        dates = pd.bdate_range(start_d, end_d)
    else:
        dates = pd.DatetimeIndex(pd.to_datetime(trading_days)).sort_values().unique()

    sum_strat = np.zeros(len(dates), dtype=float)
    sum_ctrl = np.zeros(len(dates), dtype=float)
    n_active = np.zeros(len(dates), dtype=int)
    used = 0

    for row in ev.itertuples(index=False):
        s_ret = float(getattr(row, "ret"))
        c_ret = float(getattr(row, "control_ret"))
        if not (math.isfinite(s_ret) and math.isfinite(c_ret)):
            continue
        i0 = int(dates.searchsorted(getattr(row, "entry_date"), side="left"))
        i1 = int(dates.searchsorted(getattr(row, "exit_date"), side="right")) - 1
        if i0 > i1 or i0 >= len(dates) or i1 < 0:
            continue
        h = i1 - i0 + 1
        r_s = (max(1.0 + s_ret, 1e-9) ** (1.0 / h)) - 1.0
        r_c = (max(1.0 + c_ret, 1e-9) ** (1.0 / h)) - 1.0
        sum_strat[i0 : i1 + 1] += r_s
        sum_ctrl[i0 : i1 + 1] += r_c
        n_active[i0 : i1 + 1] += 1
        used += 1

    keep = n_active >= min_positions
    if int(np.sum(keep)) < 2:
        raise ValueError(f"Fewer than 2 calendar days with >= {min_positions} active positions.")

    df = pd.DataFrame(
        {
            "strat_ret": sum_strat[keep] / n_active[keep],
            "control_ret": sum_ctrl[keep] / n_active[keep],
            "n_active": n_active[keep],
        },
        index=dates[keep],
    )
    df["excess_ret"] = df["strat_ret"] - df["control_ret"]

    # For amortized overlapping holds, default lags should be at least median hold if lags is None
    eff_lags = lags
    if eff_lags is None:
        holds = (ev["exit_date"] - ev["entry_date"]).dt.days.clip(lower=1)
        med_hold = int(round(float(holds.median()) * 5.0 / 7.0))
        eff_lags = max(default_nw_lags(len(df)), min(med_hold, len(df) // 4))

    nw_excess = newey_west_mean_test(df["excess_ret"], lags=eff_lags, periods_per_year=periods_per_year)
    nw_strat = newey_west_mean_test(df["strat_ret"], lags=eff_lags, periods_per_year=periods_per_year)

    return CalendarTimeResult(
        daily=df,
        nw_excess=nw_excess,
        nw_strat=nw_strat,
        n_events_used=used,
        active_days=len(df),
        mean_active_positions=float(df["n_active"].mean()),
        mode="amortized_events",
    )
