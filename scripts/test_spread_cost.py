#!/usr/bin/env python3
"""Unit tests for the frozen small-cap spread cost helper. No network."""

from __future__ import annotations

import math
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("SP500_CACHE_PATH", str(Path(tempfile.gettempdir()) / "mondo-spread-sp500-cache-absent.json"))

sys.path.insert(0, str(Path(__file__).resolve().parent))

import spread_cost as cost


def _series_from_hlc(highs, lows, closes, volumes=None, start=date(2026, 1, 2)):
    series = {}
    day = start
    for index, close in enumerate(closes):
        while day.weekday() >= 5:
            day += timedelta(days=1)
        bar = {"open": close, "high": highs[index], "low": lows[index], "close": close}
        if volumes is not None:
            bar["volume"] = volumes[index]
        series[day.isoformat()] = bar
        day += timedelta(days=1)
    return series, day


class CorwinSchultzTest(unittest.TestCase):
    def test_negative_spread_clamps_to_zero(self):
        # Tight daily ranges and a wide two-day gap drive alpha negative.
        spread = cost.corwin_schultz_spread(10.0, 9.99, 12.0, 11.99)
        self.assertEqual(spread, 0.0)

    def test_positive_spread_is_finite(self):
        spread = cost.corwin_schultz_spread(10.5, 9.5, 10.6, 9.6)
        self.assertIsNotNone(spread)
        self.assertGreater(spread, 0.0)
        self.assertTrue(math.isfinite(spread))

    def test_half_spread_needs_fifteen_valid_values(self):
        highs = [10.2] * 10
        lows = [9.8] * 10
        self.assertIsNone(cost.half_spread_h(highs, lows))
        highs = [10.0 + (index % 3) * 0.1 for index in range(21)]
        lows = [9.5 + (index % 3) * 0.1 for index in range(21)]
        half = cost.half_spread_h(highs, lows)
        self.assertIsNotNone(half)
        self.assertGreaterEqual(half, 0.0)


class CostFormulaTest(unittest.TestCase):
    def test_floor_binds_when_spread_and_impact_are_small(self):
        rate = cost.cost_side(0.0001, 0.001, 200, 50_000_000)
        self.assertEqual(rate, 0.001)

    def test_formula_matches_prereg(self):
        h = 0.004
        sigma = 0.02
        order = 10_000
        adv = 5_000_000
        impact = 0.10 * sigma * math.sqrt(order / adv)
        expected = max(0.001, 1.5 * h + impact)
        self.assertAlmostEqual(cost.cost_side(h, sigma, order, adv), expected)
        self.assertGreater(expected, 0.001)

    def test_stress_lines_are_1_5x_and_2x(self):
        stress_a, stress_b = cost.stress_figures(0.002)
        self.assertAlmostEqual(stress_a, 0.003)
        self.assertAlmostEqual(stress_b, 0.004)


class MedianDollarVolumeTest(unittest.TestCase):
    def test_median_of_close_times_volume(self):
        closes = [10, 10, 10, 10, 10]
        volumes = [1, 2, 3, 4, 100]
        self.assertEqual(cost.median_dollar_volume(closes, volumes, window=5), 30)
        self.assertIsNone(cost.median_dollar_volume(closes, volumes, window=20))

    def test_twenty_day_median(self):
        closes = [10.0] * 20
        volumes = list(range(1, 21))
        # even window: mean of the 10th and 11th dollar volumes = (100+110)/2
        self.assertEqual(cost.median_dollar_volume(closes, volumes), 105.0)


class AdvCapTest(unittest.TestCase):
    def test_one_percent_of_adv_over_price(self):
        self.assertEqual(cost.adv_share_cap(1_000_000, 10), 1000)
        self.assertEqual(cost.adv_share_cap(20_000_000, 50), 4000)
        self.assertIsNone(cost.adv_share_cap(None, 10))


class Sp500ParseTest(unittest.TestCase):
    def test_wikipedia_constituents_table(self):
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        symbols = [letters[i // 26] + letters[i % 26] for i in range(400)]
        rows = "".join(
            f'<tr><td><a href="https://www.nyse.com/quote/XNYS:{symbol}">{symbol}</a></td><td>Name</td></tr>'
            for symbol in symbols
        )
        html = f'<table id="constituents"><tr><th>Symbol</th><th>Security</th></tr>{rows}</table>'
        found = cost.parse_sp500_symbols(html)
        self.assertEqual(found, symbols)
        self.assertEqual(cost.load_sp500_symbols(html=html), set(symbols))


def _complete_members(*extra):
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    names = {letters[i // 26] + letters[i % 26] for i in range(400)}
    names.update(extra)
    return names


class MembershipFlagTest(unittest.TestCase):
    def test_unknown_membership_fails_closed(self):
        cache = Path(tempfile.gettempdir()) / "mondo-spread-unknown-cache.json"
        if cache.exists():
            cache.unlink()
        previous = os.environ.get("SP500_CACHE_PATH")
        os.environ["SP500_CACHE_PATH"] = str(cache)
        cost.reset_sp500_cache()
        try:
            self.assertEqual(cost.membership_status({"symbol": "ZZZZ"}), "unknown")
            self.assertFalse(cost.uses_large_cap_path({"symbol": "ZZZZ"}))
            self.assertFalse(cost.uses_large_cap_path({"symbol": "AAPL", "sp500": True}))
        finally:
            cost.reset_sp500_cache()
            if previous is None:
                os.environ.pop("SP500_CACHE_PATH", None)
            else:
                os.environ["SP500_CACHE_PATH"] = previous

    def test_flags_cannot_override_confirmed_membership(self):
        members = _complete_members("BRK-B", "AAPL")
        self.assertTrue(cost.uses_large_cap_path({"symbol": "BRK.B", "sp500": False}, members=members))
        self.assertTrue(cost.uses_large_cap_path({"symbol": "AAPL", "sp500": False}, members=members))
        self.assertFalse(cost.uses_large_cap_path({"symbol": "ZD", "sp500": True}, members=members))

    def test_partial_list_does_not_confirm_membership(self):
        cache = Path(tempfile.gettempdir()) / "mondo-spread-partial-cache.json"
        if cache.exists():
            cache.unlink()
        previous = os.environ.get("SP500_CACHE_PATH")
        os.environ["SP500_CACHE_PATH"] = str(cache)
        cost.reset_sp500_cache()
        partial = {"AAPL", "MSFT"}
        self.assertEqual(cost.membership_status({"symbol": "AAPL"}, members=partial), "unknown")
        self.assertFalse(cost.uses_large_cap_path({"symbol": "AAPL"}, members=partial))
        self.assertFalse(cost.uses_large_cap_path({"symbol": "ZD"}, members=partial))
        complete = _complete_members("AAPL")
        book = {"sp500Symbols": ["MSFT"]}
        self.assertTrue(cost.uses_large_cap_path({"symbol": "AAPL"}, book=book, members=complete))
        self.assertFalse(cost.uses_large_cap_path({"symbol": "MSFT"}, book=book, members=complete))
        cost.reset_sp500_cache()
        if previous is None:
            os.environ.pop("SP500_CACHE_PATH", None)
        else:
            os.environ["SP500_CACHE_PATH"] = previous

    def test_live_list_cache_fallback_and_no_cache(self):
        import os
        import tempfile
        members = sorted(_complete_members("AAPL"))
        rows = "".join(f"<tr><td>{symbol}</td><td>Name</td></tr>" for symbol in members)
        html = f'<table id="constituents">{rows}</table>'
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder) / "sp500.json"
            old = os.environ.get("SP500_CACHE_PATH")
            os.environ["SP500_CACHE_PATH"] = str(cache)
            cost.reset_sp500_cache()
            try:
                live = cost.load_sp500_symbols(html=html)
                self.assertIn("AAPL", live)
                self.assertTrue(cache.exists())
                cost.reset_sp500_cache()
                cached = cost.read_sp500_disk_cache()
                self.assertIn("AAPL", cached)
                self.assertEqual(cost.membership_status({"symbol": "AAPL"}, members=cached), "member")
                cache.unlink()
                cost.reset_sp500_cache()
                self.assertIsNone(cost.read_sp500_disk_cache())
                self.assertEqual(cost.membership_status({"symbol": "AAPL"}, members=None), "unknown")
            finally:
                cost.reset_sp500_cache()
                if old is None:
                    os.environ.pop("SP500_CACHE_PATH", None)
                else:
                    os.environ["SP500_CACHE_PATH"] = old


class WindowMinimumTest(unittest.TestCase):
    def test_mean_spread_does_not_reach_past_twenty_sessions(self):
        spreads = [0.02] * 10 + [None] * 6 + [0.01] * 14
        # Last 20 sessions hold 14 valid values, below the minimum of 15.
        self.assertIsNone(cost.mean_spread_20(spreads))
        spreads = [0.50] * 5 + [0.01] * 20
        self.assertAlmostEqual(cost.mean_spread_20(spreads), 0.01)

    def test_missing_inputs_do_not_fall_back_to_the_floor(self):
        highs = [10.4] * 10
        lows = [9.6] * 10
        closes = [10.0] * 10
        series, next_day = _series_from_hlc(highs, lows, closes, [1_000_000] * 10)
        estimate = cost.estimate_from_prior_bars(series, next_day, 10_000)
        self.assertIsNone(estimate["cost_side"])
        self.assertFalse(estimate["eligible"])


# Split-adjusted VTGN bars for the 20 sessions ending 2016-06-08, the prior
# close of the 2016-06-09 name-day. Source: Stooq via api.cheapstocks.app.
VTGN_PRIOR = [
    ("2016-05-11", 135.0, 135.0, 122.1, 123.255, 1176),
    ("2016-05-12", 126.6, 126.6, 119.61, 123.3, 3998),
    ("2016-05-13", 120.0, 121.2, 118.68, 119.4, 235),
    ("2016-05-16", 120.0, 120.0, 112.5, 119.7, 113),
    ("2016-05-17", 120.0, 120.0, 115.5, 119.697, 25),
    ("2016-05-18", 120.0, 120.0, 116.4, 116.4, 197),
    ("2016-05-19", 119.4, 119.4, 116.1, 118.2, 55),
    ("2016-05-20", 114.6, 119.4, 114.6, 119.4, 227),
    ("2016-05-23", 119.4, 119.4, 119.4, 119.4, 17),
    ("2016-05-24", 117.003, 119.4, 117.003, 119.4, 28),
    ("2016-05-25", 118.8, 119.4, 116.7, 116.7, 313),
    ("2016-05-26", 119.4, 119.4, 115.503, 115.503, 61),
    ("2016-05-27", 115.503, 118.5, 114.0, 114.9, 85),
    ("2016-05-31", 114.6, 118.5, 114.0, 114.0, 744),
    ("2016-06-01", 118.5, 118.5, 114.0, 114.9, 220),
    ("2016-06-02", 115.5, 117.0, 115.5, 115.5, 360),
    ("2016-06-03", 115.74, 117.6, 115.5, 115.5, 487),
    ("2016-06-06", 117.453, 117.6, 115.5, 115.5, 250),
    ("2016-06-07", 115.5, 117.6, 115.5, 115.8, 209),
    ("2016-06-08", 112.5, 117.6, 111.3, 115.656, 73),
]

# NSCO bars for the sessions ending 2019-08-23, the prior close of 2019-08-26.
# Yahoo files the successor history under CTOS. Volume is the published daily figure.
NSCO_PRIOR = [
    ("2019-08-01", 9.00, 9.00, 8.5600004196167, 8.75, 45500),
    ("2019-08-02", 8.819999694824219, 8.899999618530273, 8.699999809265137, 8.800000190734863, 46200),
    ("2019-08-05", 9.149999618530273, 9.170000076293945, 8.270000457763672, 8.270000457763672, 92000),
    ("2019-08-06", 8.199999809265137, 8.274999618530273, 8.100000381469727, 8.210000038146973, 75600),
    ("2019-08-07", 8.119999885559082, 8.1850004196167, 7.539999961853027, 7.71999979019165, 116000),
    ("2019-08-08", 7.690000057220459, 7.75, 7.579999923706055, 7.71999979019165, 18700),
    ("2019-08-09", 7.71999979019165, 7.757999897003174, 7.360000133514404, 7.420000076293945, 46300),
    ("2019-08-12", 7.690000057220459, 7.789999961853027, 7.5, 7.789999961853027, 67800),
    ("2019-08-13", 7.75, 7.75, 7.179999828338623, 7.190000057220459, 110500),
    ("2019-08-14", 7.150000095367432, 7.289999961853027, 6.814000129699707, 6.96999979019165, 13200),
    ("2019-08-15", 7.00, 7.195000171661377, 6.980000019073486, 7.00, 80000),
    ("2019-08-16", 7.159999847412109, 7.197999954223633, 6.599999904632568, 6.829999923706055, 71000),
    ("2019-08-19", 6.75, 7.00, 6.289999961853027, 6.53000020980835, 57000),
    ("2019-08-20", 6.53000020980835, 7.150000095367432, 6.260000228881836, 6.78000020980835, 37300),
    ("2019-08-21", 7.039999961853027, 7.090000152587891, 6.869999885559082, 6.980000019073486, 58600),
    ("2019-08-22", 6.960000038146973, 7.010000228881836, 6.800000190734863, 6.829999923706055, 102600),
    ("2019-08-23", 6.960000038146973, 6.960000038146973, 6.670000076293945, 6.75, 20600),
]


def _series_from_rows(rows):
    series = {}
    for day, opened, high, low, close, volume in rows:
        series[day] = {"open": opened, "high": high, "low": low, "close": close, "volume": volume}
    return series


class NamedayRegressionTest(unittest.TestCase):
    def test_vtgn_2016_06_09_model_is_1_16_percent_not_the_floor(self):
        estimate = cost.estimate_from_prior_bars(_series_from_rows(VTGN_PRIOR), date(2016, 6, 9), 10_000)
        self.assertTrue(estimate["eligible"])
        self.assertAlmostEqual(estimate["cost_side"] * 100, 1.16, places=2)
        self.assertGreater(estimate["cost_side"], 0.001)

    def test_nsco_2019_08_26_model_is_1_04_percent(self):
        estimate = cost.estimate_from_prior_bars(_series_from_rows(NSCO_PRIOR), date(2019, 8, 26), 10_000)
        self.assertTrue(estimate["eligible"])
        self.assertAlmostEqual(estimate["cost_side"] * 100, 1.04, places=2)
        self.assertGreater(estimate["cost_side"], 0.001)


class PriorBarEstimateTest(unittest.TestCase):
    def test_estimate_uses_bars_before_the_fill_day(self):
        highs = [10.4] * 25
        lows = [9.6] * 25
        closes = [10.0 + 0.01 * index for index in range(25)]
        volumes = [1_000_000] * 25
        series, next_day = _series_from_hlc(highs, lows, closes, volumes)
        estimate = cost.estimate_from_prior_bars(series, next_day, 1000)
        self.assertIsNotNone(estimate["h"])
        self.assertIsNotNone(estimate["sigma20"])
        self.assertIsNotNone(estimate["adv20"])
        self.assertGreaterEqual(estimate["cost_side"], 0.001)
        self.assertAlmostEqual(estimate["stressA"], 1.5 * estimate["cost_side"])
        self.assertAlmostEqual(estimate["stressB"], 2.0 * estimate["cost_side"])


if __name__ == "__main__":
    unittest.main()
