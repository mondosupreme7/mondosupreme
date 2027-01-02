"""Backtest statistical rigor tools: DSR/PSR, CSCV PBO, and Calendar-Time Newey-West."""

from .dsr import (
    DSRResult,
    deflated_sharpe_ratio,
    effective_n_from_corr,
    effective_n_trials,
    expected_max_sharpe,
    haircut_sharpe_bh,
    haircut_sharpe_bonferroni,
    min_backtest_length,
    min_track_record_length,
    probabilistic_sharpe_ratio,
)
from .pbo import PBOResult, cscv_pbo
from .calendar_time import (
    CalendarTimeResult,
    NeweyWestResult,
    build_calendar_time_from_daily_panel,
    build_calendar_time_from_events,
    newey_west_mean_test,
)

__all__ = [
    "DSRResult",
    "probabilistic_sharpe_ratio",
    "expected_max_sharpe",
    "deflated_sharpe_ratio",
    "min_track_record_length",
    "min_backtest_length",
    "effective_n_from_corr",
    "effective_n_trials",
    "haircut_sharpe_bonferroni",
    "haircut_sharpe_bh",
    "PBOResult",
    "cscv_pbo",
    "NeweyWestResult",
    "CalendarTimeResult",
    "newey_west_mean_test",
    "build_calendar_time_from_daily_panel",
    "build_calendar_time_from_events",
]
