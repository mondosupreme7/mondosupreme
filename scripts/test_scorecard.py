#!/usr/bin/env python3
"""Fixture tests for the daily paper scorecard. No network."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scorecard  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

PLAN = """# Day-trade plan 2026-12-10 (pre-open)

## Names (2 of 10 analyzed)

| Symbol | Gap |
|---|---:|
| ADBE | -6.9% |
| FIG | -3.9% |

## Exact triggers
| XYZ | not a name row |
"""


def write(root: Path, rel: str, data) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def fixture(root: Path) -> None:
    write(root, "stocks/paper/ledger.json", {
        "account": {"startingCash": 1000},
        "openPositions": [],
        "closedTrades": [{
            "symbol": "ABC", "side": "long", "shares": 10, "entryPrice": 50.0, "stop": 48.0,
            "exitAt": "2026-12-10T16:05:00-05:00", "exitPrice": 54.0, "exitReason": "target",
            "realizedPnlUsd": 40.0,
        }],
        "events": [
            {"type": "mark", "session": "2026-12-09", "detail": "Marked 2026-12-09. Equity $1,000.00, cash $1,000.00."},
            {"type": "mark", "session": "2026-12-10", "detail": "Marked 2026-12-10. Equity $1,040.00, cash $1,040.00."},
        ],
    })
    write(root, "stocks/day-trade/book.json", {
        "closedTrades": [
            {"date": "2026-12-10", "symbol": "ADBE", "side": "short", "setup": "VWAP rejection",
             "entry": 201.6741, "exit": 202.8314, "pnl": -19.67, "r": -1.1, "exitReason": "stop"},
        ],
        "openPositions": [],
        "dailyLog": [
            {"date": "2026-12-09", "pnl": -41.83, "equityEnd": 946.23, "processScore": 10},
            {"date": "2026-12-10", "pnl": -19.67, "equityEnd": 926.56, "processScore": 10},
        ],
    })
    write(root, "stocks/day-trade/engine/plans/2026-12-10-preopen.md", PLAN)
    write(root, "stocks/crypto.json", {"updatedAt": "2026-12-10T21:15:59-05:00",
                                       "sleeve": {"equity": 1000, "cash": 1000, "positions": []}})


class Scorecard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        fixture(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_latest_day_books(self):
        card = scorecard.build(self.root)
        self.assertEqual(card["date"], "2026-12-10")
        swing = card["books"]["swing"]
        self.assertEqual(swing["equity"], 1040.0)
        self.assertEqual(swing["dayPnlUsd"], 40.0)
        trade = swing["tradesClosed"][0]
        self.assertEqual((trade["symbol"], trade["entry"], trade["exit"], trade["pnlUsd"]), ("ABC", 50.0, 54.0, 40.0))
        self.assertEqual(trade["rMultiple"], 2.0)
        dt = card["books"]["day-trade"]
        self.assertEqual(dt["dayPnlUsd"], -19.67)
        self.assertEqual(dt["equity"], 926.56)
        self.assertEqual(dt["tradesClosed"][0]["rMultiple"], -1.1)
        self.assertEqual(dt["ideas"], [{"symbol": "ADBE", "triggered": True}, {"symbol": "FIG", "triggered": False}])
        self.assertEqual(card["books"]["crypto"]["equity"], 1000.0)
        self.assertIsNone(card["books"]["crypto"]["dayPnlUsd"])

    def test_recent_newest_first(self):
        card = scorecard.build(self.root)
        self.assertEqual([r["date"] for r in card["recent"]], ["2026-12-10", "2026-12-09"])
        self.assertEqual(card["recent"][1]["day-trade"]["dayPnlUsd"], -41.83)
        self.assertEqual(card["recent"][1]["swing"]["dayPnlUsd"], 0.0)

    def test_missing_numbers_are_null(self):
        book = json.loads((self.root / "stocks/day-trade/book.json").read_text())
        book["dailyLog"] = book["dailyLog"][:1]
        write(self.root, "stocks/day-trade/book.json", book)
        (self.root / "stocks/day-trade/engine/plans/2026-12-10-preopen.md").unlink()
        dt = scorecard.build(self.root)["books"]["day-trade"]
        self.assertFalse(dt["reviewed"])
        self.assertIsNone(dt["dayPnlUsd"])
        self.assertIsNone(dt["ideas"])

    def test_archive_fallback_for_ideas(self):
        (self.root / "stocks/day-trade/engine/plans/2026-12-10-preopen.md").unlink()
        write(self.root, "paper-trading/watchlists/2026-12-10.json",
              {"phase": "pre-open", "names": [{"symbol": "FIG"}]})
        dt = scorecard.build(self.root)["books"]["day-trade"]
        self.assertEqual(dt["ideas"], [{"symbol": "FIG", "triggered": False}])

    def test_write_only_when_changed(self):
        out = self.root / "stocks/scorecard.json"
        card = scorecard.build(self.root)
        self.assertTrue(scorecard.write_if_changed(card, out))
        later = dict(card, generatedAt="2099-01-01T00:00:00-05:00")
        self.assertFalse(scorecard.write_if_changed(later, out))
        self.assertEqual(json.loads(out.read_text())["generatedAt"], card["generatedAt"])

    def test_symbol_fetch_failure_is_flagged(self):
        book = json.loads((self.root / "stocks/day-trade/book.json").read_text())
        book["dailyLog"][1]["dataNotes"] = [{
            "kind": "symbol_bar_fetch_failed",
            "symbol": "ADBE",
            "windowStart": "2026-12-10T11:00:00-05:00",
            "windowEnd": "2026-12-10T11:14:00-05:00",
            "openPosition": True,
        }, "2026-12-10T11:16:00-05:00 data unavailable: quote source unavailable"]
        write(self.root, "stocks/day-trade/book.json", book)
        dt = scorecard.build(self.root)["books"]["day-trade"]
        self.assertEqual(dt["symbolFetchFailures"], [{
            "symbol": "ADBE",
            "windowStart": "2026-12-10T11:00:00-05:00",
            "windowEnd": "2026-12-10T11:14:00-05:00",
            "openPosition": True,
        }])
        self.assertNotIn("symbolFetchFailures", scorecard.build(ROOT)["books"]["day-trade"])

    def test_risk_metrics_are_added_and_old_fields_kept(self):
        card = scorecard.build(self.root)
        dt = card["books"]["day-trade"]
        self.assertEqual(dt["equity"], 926.56)  # existing fields untouched
        m = dt["riskMetrics"]
        self.assertEqual(m["tradeCount"], 1)
        self.assertEqual(m["meanR"], -1.1)
        self.assertIsNone(m["ci95R"])  # one day: no interval
        self.assertIsNone(m["liveMinusBacktestR"])  # no reference file in the fixture
        self.assertFalse(m["enoughTrades"])
        self.assertIn("note", m)
        self.assertEqual(card["books"]["swing"]["riskMetrics"]["meanR"], 2.0)

    def test_gap_to_backtest_uses_the_reference_file(self):
        write(self.root, "paper-trading/practice/backtests/reference_expectancy.json",
              {"day-trade": {"expR": 0.04, "source": "fixture"}})
        m = scorecard.build(self.root)["books"]["day-trade"]["riskMetrics"]
        self.assertEqual(m["backtestExpectancyR"], 0.04)
        self.assertEqual(m["liveMinusBacktestR"], round(-1.1 - 0.04, 4))
        self.assertEqual(m["backtestRef"], "fixture")

    def test_profit_factor_sharpe_and_unproven(self):
        self.assertEqual(scorecard.profit_factor([2.0, -1.0, 1.0, -1.0]), 1.5)  # 3 won / 2 lost
        self.assertIsNone(scorecard.profit_factor([1.0, 2.0]))  # no loser: undefined, not infinity
        self.assertIsNone(scorecard.sharpe([0.01]))
        self.assertIsNone(scorecard.sharpe([0.01, 0.01]))  # zero variance
        # mean 0.01, sample stdev 0.01 -> 1.0 * sqrt(252)
        self.assertEqual(scorecard.sharpe([0.0, 0.01, 0.02]), round(252 ** 0.5, 3))
        self.assertEqual(scorecard.proof_status(149), "unproven")
        self.assertEqual(scorecard.proof_status(150), "evaluated")
        card = scorecard.build(self.root)
        for name in ("swing", "day-trade"):
            m = card["books"][name]["riskMetrics"]
            self.assertEqual(m["status"], "unproven")
            self.assertIn("profitFactor", m)
            self.assertIn("sharpe", m)
        self.assertEqual(card["books"]["day-trade"]["riskMetrics"]["bySetup"]["VWAP rejection"]["status"], "unproven")

    def test_max_drawdown_worked_example(self):
        # 1000 -> 1100 (peak) -> 990 -> 1050 -> 940: worst fall is 1100 -> 940 = 160 = 14.55% of the peak.
        self.assertEqual(scorecard.max_drawdown([1000, 1100, 990, 1050, 940]), (160.0, 14.55))
        self.assertEqual(scorecard.max_drawdown([1000, 1010, 1020]), (0.0, 0.0))
        self.assertEqual(scorecard.max_drawdown([]), (0.0, 0.0))

    def test_day_trade_drawdown_follows_closed_trade_equity(self):
        book = {"account": {"startingEquity": 1000.0}, "closedTrades": [
            {"date": "2026-12-01", "exitAt": "2026-12-01T11:00:00-05:00", "pnl": -20.0, "r": -1.0},
            {"date": "2026-12-02", "exitAt": "2026-12-02T11:00:00-05:00", "pnl": 30.0, "r": 1.5},
            {"date": "2026-12-03", "exitAt": "2026-12-03T11:00:00-05:00", "pnl": -50.0, "r": -2.0}]}
        m = scorecard.day_trade_risk(book, self.root)
        self.assertEqual(m["maxDrawdownUsd"], 50.0)  # peak 1010, trough 960
        self.assertEqual(m["maxDrawdownPct"], round(100 * 50 / 1010, 2))

    def test_clustered_ci_is_by_day_and_repeatable(self):
        rows = [("d1", 1.0), ("d1", 1.0), ("d2", -1.0), ("d3", 2.0), ("d4", 0.5), ("d5", -0.5)]
        a = scorecard.clustered_mean_ci(rows)
        self.assertEqual(a, scorecard.clustered_mean_ci(rows))
        self.assertEqual(a["days"], 5)
        self.assertEqual(a["meanR"], round(3.0 / 6, 4))
        self.assertLessEqual(a["ci95"][0], a["meanR"])
        self.assertGreaterEqual(a["ci95"][1], a["meanR"])
        self.assertEqual(scorecard.clustered_mean_ci([]), {"meanR": None, "ci95": None, "days": 0})

    def test_real_repo_builds(self):
        card = scorecard.build(ROOT)
        self.assertIn("swing", card["books"])
        self.assertLessEqual(len(card["recent"]), scorecard.RECENT_DAYS)
        json.dumps(card)


if __name__ == "__main__":
    unittest.main()
