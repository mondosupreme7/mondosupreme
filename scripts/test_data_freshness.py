#!/usr/bin/env python3
"""Fail-closed freshness gate. No network."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))

import data_freshness as freshness

EASTERN = ZoneInfo("America/New_York")


def at(stamp):
    return datetime.fromisoformat(stamp).astimezone(EASTERN)


def row(symbol="AAA", price=10.0, last=10.0, bar="2026-12-18"):
    return {
        "symbol": symbol,
        "price": price,
        "barDate": bar,
        "series": {"c": [9.5, last]},
    }


class ExpectedSessionTest(unittest.TestCase):
    def test_friday_evening_expects_friday(self):
        self.assertEqual(
            freshness.expected_stock_session(at("2026-12-18T21:10:00-05:00")).isoformat(),
            "2026-12-18",
        )

    def test_friday_morning_expects_thursday(self):
        self.assertEqual(
            freshness.expected_stock_session(at("2026-12-18T10:00:00-05:00")).isoformat(),
            "2026-12-17",
        )

    def test_saturday_expects_friday(self):
        self.assertEqual(
            freshness.expected_stock_session(at("2026-12-19T02:00:00-05:00")).isoformat(),
            "2026-12-18",
        )

    def test_christmas_expects_prior_session(self):
        self.assertEqual(
            freshness.expected_stock_session(at("2026-12-25T18:00:00-05:00")).isoformat(),
            "2026-12-24",
        )


class GateFailureTest(unittest.TestCase):
    def setUp(self):
        self.now = at("2026-12-18T21:10:00-05:00")

    def test_empty_rows_are_a_failure(self):
        with self.assertRaises(freshness.FreshnessError) as caught:
            freshness.gate_stock_rows([], self.now)
        self.assertIn("empty", str(caught.exception))

    def test_stale_bar_date_fails(self):
        with self.assertRaises(freshness.FreshnessError) as caught:
            freshness.gate_stock_rows([row(bar="2026-12-11")], self.now)
        self.assertIn("older than expected session", str(caught.exception))

    def test_price_series_mismatch_fails(self):
        with self.assertRaises(freshness.FreshnessError) as caught:
            freshness.gate_stock_rows([row(price=61.03, last=66.27)], self.now)
        self.assertIn("differs from series last close", str(caught.exception))

    def test_price_within_tenth_percent_passes(self):
        freshness.gate_stock_rows([row(price=66.27, last=66.30)], self.now)

    def test_missing_series_fails(self):
        bad = row()
        del bad["series"]
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_stock_rows([bad], self.now)

    def test_empty_bars_fail(self):
        with self.assertRaises(freshness.FreshnessError) as caught:
            freshness.gate_daily_bars([], self.now, label="SPY")
        self.assertIn("empty", str(caught.exception))

    def test_timeout_style_missing_symbol_fails(self):
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_bars_by_symbol({"AAA": [{"time": 1, "close": 10}]}, ["AAA", "BBB"], self.now)

    def test_crypto_empty_marks_fail(self):
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_crypto_marks({}, ["BTC"], datetime(2026, 12, 18, 0, 15, tzinfo=timezone.utc))

    def test_crypto_stale_close_fails(self):
        marks = {"BTC": {"closes": [1, 2], "barDate": "2026-12-15"}}
        with self.assertRaises(freshness.FreshnessError) as caught:
            freshness.gate_crypto_marks(marks, ["BTC"], datetime(2026, 12, 18, 0, 15, tzinfo=timezone.utc))
        self.assertIn("older", str(caught.exception))

    def test_crypto_current_close_passes(self):
        marks = {"BTC": {"closes": [1, 2], "barDate": "2026-12-18"}}
        freshness.gate_crypto_marks(marks, ["BTC"], datetime(2026, 12, 18, 0, 15, tzinfo=timezone.utc))

    def test_settlement_missing_session_bar_fails(self):
        book = {"positions": [{"symbol": "AAA", "status": "open"}], "workingOrders": []}
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_ledger_marks(book, {"AAA": {"2026-12-11": {"close": 10}}}, self.now)

    def test_canceled_latest_record_does_not_need_a_bar(self):
        book = {
            "positions": [],
            "workingOrders": [
                {"id": "paper-1", "symbol": "ZD", "status": "working"},
                {"id": "paper-1", "symbol": "ZD", "status": "canceled"},
            ],
        }
        freshness.gate_ledger_marks(book, {}, self.now)

    def test_pending_cancel_still_needs_a_bar(self):
        book = {
            "positions": [],
            "events": [{"type": "mark", "session": "2026-12-10"}],
            "workingOrders": [
                {"id": "paper-1", "symbol": "ZD", "status": "working"},
                {"id": "paper-1", "symbol": "ZD", "status": "canceled", "cancelSession": "2026-12-14"},
            ],
        }
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_ledger_marks(book, {}, self.now)

    def test_expired_latest_record_does_not_need_a_bar(self):
        book = {
            "positions": [],
            "workingOrders": [
                {"id": "paper-1", "symbol": "ZD", "status": "working"},
                {"id": "paper-1", "symbol": "ZD", "status": "expired"},
            ],
        }
        freshness.gate_ledger_marks(book, {}, self.now)

    def test_mark_stale_keeps_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "oversold.json"
            path.write_text(json.dumps({"stocks": [row()], "fetchedAt": "2026-12-11T05:56:41Z"}) + "\n", encoding="utf-8")
            freshness.mark_stale(path, "BANR price differs from series last close")
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["stocks"][0]["price"], 10.0)
            self.assertTrue(saved["stale"])
            self.assertIn("series last close", saved["staleReason"])
            self.assertEqual(saved["fetchedAt"], "2026-12-11T05:56:41Z")


if __name__ == "__main__":
    unittest.main()
