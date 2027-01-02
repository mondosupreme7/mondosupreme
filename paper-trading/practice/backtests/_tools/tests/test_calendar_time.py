"""Unit tests for calendar_time.py (Calendar-time portfolio + Newey-West HAC)."""

import math
import unittest
import numpy as np
import pandas as pd

from _tools.calendar_time import (
    build_calendar_time_from_daily_panel,
    build_calendar_time_from_events,
    newey_west_mean_test,
)


class TestCalendarTime(unittest.TestCase):
    def test_newey_west_zero_lags_matches_ols(self):
        rng = np.random.default_rng(10)
        x = rng.normal(0.001, 0.01, size=250)
        res = newey_west_mean_test(x, lags=0)
        ols_se = float(np.std(x, ddof=1) / math.sqrt(len(x)))
        self.assertAlmostEqual(res.se_nw, ols_se, places=10)
        self.assertAlmostEqual(res.t_stat, float(np.mean(x)) / ols_se, places=10)

    def test_newey_west_inflates_se_under_positive_autocorrelation(self):
        rng = np.random.default_rng(20)
        n = 500
        eps = rng.normal(0.0, 0.01, size=n)
        x = np.zeros(n)
        rho = 0.7
        for i in range(1, n):
            x[i] = rho * x[i - 1] + eps[i]
        res0 = newey_west_mean_test(x, lags=0)
        res_nw = newey_west_mean_test(x, lags=10)
        # Positive autocorrelation -> HAC SE must be substantially larger than OLS SE
        self.assertGreater(res_nw.se_nw, res0.se_nw * 1.5)

    def test_daily_panel_exact_excess_return_and_costs(self):
        dates = pd.bdate_range("2020-01-02", periods=10)
        # Stock A earns +2% every day, Stock B earns 0% every day; control earns 0%
        panel = pd.DataFrame({"A": 0.02, "B": 0.0}, index=dates)
        ctrl = pd.Series(0.0, index=dates)
        events = pd.DataFrame(
            [
                {"symbol": "A", "entry_date": dates[0], "exit_date": dates[9], "roundtrip_cost": 0.0},
            ]
        )
        res = build_calendar_time_from_daily_panel(events, panel, control_daily_returns=ctrl, lags=0)
        self.assertEqual(res.active_days, 10)
        self.assertAlmostEqual(res.nw_excess.mean, 0.02, places=10)
        self.assertEqual(res.mode, "daily_panel")

        # Now apply a 2% roundtrip cost across 10 days -> mean daily return drops by 0.2%
        events_cost = pd.DataFrame(
            [
                {"symbol": "A", "entry_date": dates[0], "exit_date": dates[9], "roundtrip_cost": 0.02},
            ]
        )
        res_cost = build_calendar_time_from_daily_panel(events_cost, panel, control_daily_returns=ctrl, lags=0)
        self.assertAlmostEqual(res_cost.nw_excess.mean, 0.018, places=10)

    def test_amortized_events_overlapping_holds_deflates_naive_t(self):
        # Simulate 200 overlapping 40-day holds driven by a common random walk shock
        # with zero true alpha: calendar-time NW should NOT show extreme false significance
        rng = np.random.default_rng(77)
        dates = pd.bdate_range("2016-01-04", periods=500)
        mkt_daily = rng.normal(0.0, 0.012, size=len(dates))
        # Generate overlapping 40-day events where each event shares the common factor
        rows = []
        for i in range(0, 440, 2):
            hold_ret = float(np.prod(1.0 + mkt_daily[i : i + 40]) - 1.0)
            rows.append(
                {
                    "entry_date": dates[i],
                    "exit_date": dates[i + 39],
                    "ret": hold_ret,
                    "control_ret": 0.0,
                }
            )
        ev_df = pd.DataFrame(rows)
        cal = build_calendar_time_from_events(ev_df, trading_days=dates)
        # Naive event-level t-stat treats 220 overlapping holds as independent
        naive_t = abs(ev_df["ret"].mean() / (ev_df["ret"].std(ddof=1) / math.sqrt(len(ev_df))))
        self.assertGreater(naive_t, abs(cal.nw_excess.t_stat))
        self.assertEqual(cal.mode, "amortized_events")
        self.assertEqual(cal.n_events_used, len(ev_df))


if __name__ == "__main__":
    unittest.main()
