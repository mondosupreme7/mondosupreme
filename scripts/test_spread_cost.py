#!/usr/bin/env python3
"""Unit tests for the frozen small-cap spread cost helper. No network."""

from __future__ import annotations

import math
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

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


class MembershipFlagTest(unittest.TestCase):
    def test_unknown_membership_defaults_to_large_cap(self):
        self.assertTrue(cost.uses_large_cap_path({"symbol": "ZZZZ"}))

    def test_explicit_flag_selects_the_small_cap_path(self):
        self.assertFalse(cost.uses_large_cap_path({"symbol": "ZZZZ", "sp500": False}))
        self.assertTrue(cost.uses_large_cap_path({"symbol": "AAPL", "sp500": True}))

    def test_loaded_members_classify_the_symbol(self):
        members = {"AAPL", "MSFT"}
        self.assertTrue(cost.uses_large_cap_path({"symbol": "AAPL"}, members=members))
        self.assertFalse(cost.uses_large_cap_path({"symbol": "ZD"}, members=members))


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
