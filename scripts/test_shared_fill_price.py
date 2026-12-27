#!/usr/bin/env python3
"""Picks-journal fill and exit prices match ledger settlement. No network."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from io import StringIO
from contextlib import redirect_stdout
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault(
    "BUYS_FEED_PATH",
    str(Path(tempfile.gettempdir()) / "mondo-shared-fill-price-buys.json"),
)
os.environ.setdefault(
    "SP500_CACHE_PATH",
    str(Path(tempfile.gettempdir()) / "mondo-shared-fill-sp500-cache.json"),
)

import paper_settlement as settle
import swing_fill_price

ROOT = Path(__file__).resolve().parents[1]
EASTERN = ZoneInfo("America/New_York")
LIMIT = 46.65
STOP = 42.75
TARGET = 55.81
ENTRY_LOW = 46.09


def load_scan():
    spec = importlib.util.spec_from_file_location(
        "update_oversold_stocks", ROOT / "scripts" / "update-oversold-stocks.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scan = load_scan()


def at(text):
    return datetime.fromisoformat(text)


def ohlc(open_, high, low, close):
    return {"open": open_, "high": high, "low": low, "close": close}


def journal_bar(day, quote):
    moment = datetime.fromisoformat(day + "T16:00:00").replace(tzinfo=EASTERN)
    bar = dict(quote)
    bar["time"] = int(moment.timestamp())
    bar["volume"] = 1_000_000
    return bar


def _validated_members():
    names = [chr(65 + i // 26) + chr(65 + i % 26) for i in range(490)]
    for symbol in ("AAPL", "MSFT", "BRK-B", "ZD"):
        if symbol not in names:
            names.append(symbol)
    return names


def _write_membership_cache():
    payload = {
        "fetchedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "wikipedia",
        "symbols": _validated_members(),
    }
    Path(os.environ["SP500_CACHE_PATH"]).write_text(json.dumps(payload) + "\n", encoding="utf-8")
    settle.spread_cost.reset_sp500_cache()


_write_membership_cache()


def ledger_book(first="2026-11-11", marked="2026-11-10"):
    _write_membership_cache()
    return {
        "account": {"startingCash": 1000, "openedOn": "2026-11-09", "goalEquity": 1000000},
        "rules": {"fillWindowTradingDays": 5, "timeStopTradingDays": 8},
        "balances": {"cash": 1000},
        "sp500Symbols": _validated_members(),
        "workingOrders": [{
            "id": "paper-test-ZD",
            "status": "working",
            "side": "buy",
            "symbol": "ZD",
            "name": "ZD Corp",
            "orderType": "limit",
            "limitPrice": LIMIT,
            "stop": STOP,
            "target": TARGET,
            "shares": 5,
            "reservedCash": round(5 * LIMIT, 2),
            "riskUsdAtLimit": round(5 * (LIMIT - STOP), 2),
            "firstEligibleSession": first,
            "fillWindowTradingDays": 5,
            "timeStopTradingDaysAfterFill": 8,
        }],
        "openPositions": [],
        "closedTrades": [],
        "events": [{
            "at": marked + "T16:05:00-05:00",
            "session": marked,
            "type": "mark",
            "detail": "Marked " + marked + ".",
        }],
    }


def pick():
    return {
        "status": "open",
        "symbol": "ZD",
        "pickedOn": "2026-11-10",
        "priceAtPick": 50.0,
        "entryLow": ENTRY_LOW,
        "entryHigh": LIMIT,
        "stop": STOP,
        "target": TARGET,
        "entryStyle": "limit",
    }


def journal_pick(sessions):
    bars = [journal_bar(day, quote) for day, quote in sessions]
    with redirect_stdout(StringIO()):
        document = scan.evaluate_picks({"ZD": bars}, {"picks": [pick()]}, save=False)
    return document["picks"][0]


def settle_sessions(sessions, book=None):
    book = ledger_book() if book is None else book
    bars = {"ZD": {day: quote for day, quote in sessions}}
    last = sessions[-1][0]
    updated, applied = settle.settle_book(book, bars, at(last + "T16:30:00-05:00"))
    return updated, applied


def journal_exit_price(sessions, filled_on):
    """Exit price evaluate_picks used, from the same bar_exit the journal calls."""
    filled = None
    for index, (day, quote) in enumerate(sessions):
        if day == filled_on:
            filled = index
            break
    if filled is None:
        return None
    fill_bar = sessions[filled][1]
    from_above = fill_bar["open"] > LIMIT
    for offset, (_day, quote) in enumerate(sessions[filled:]):
        outcome, price = scan.bar_exit(quote, STOP, TARGET, from_above if offset == 0 else False)
        if outcome:
            return price
    return None


class SharedFillPriceTest(unittest.TestCase):
    def assert_same_fill(self, sessions, expected):
        journal = journal_pick(sessions)
        book, applied = settle_sessions(sessions)
        self.assertEqual(applied, [day for day, _quote in sessions])
        ledger_price = book["workingOrders"][-1]["fillPrice"]
        self.assertEqual(journal["fillPrice"], expected)
        self.assertEqual(ledger_price, expected)
        self.assertEqual(journal["fillPrice"], ledger_price)
        return journal, book

    def test_gap_through_the_limit_fills_at_the_open_in_both_books(self):
        sessions = [("2026-11-11", ohlc(45.00, 45.40, 44.80, 45.10))]
        journal, book = self.assert_same_fill(sessions, 45.00)
        self.assertEqual(journal["filledOn"], "2026-11-11")
        self.assertEqual(book["openPositions"][0]["entryPrice"], 45.00)
        self.assertNotEqual(journal["fillPrice"], LIMIT)

    def test_intraday_limit_touch_fills_at_the_limit_in_both_books(self):
        sessions = [("2026-11-11", ohlc(48.20, 49.00, 46.10, 47.55))]
        journal, book = self.assert_same_fill(sessions, LIMIT)
        self.assertEqual(book["openPositions"][0]["entryPrice"], LIMIT)
        self.assertEqual(journal["status"], "open")

    def test_stop_gap_down_exits_at_the_open_in_both_books(self):
        sessions = [
            ("2026-11-11", ohlc(48.20, 49.00, 46.10, 47.55)),
            ("2026-11-12", ohlc(40.00, 41.00, 39.50, 40.20)),
        ]
        journal = journal_pick(sessions)
        book, _applied = settle_sessions(sessions)
        trade = book["closedTrades"][0]
        exit_price = journal_exit_price(sessions, journal["filledOn"])
        self.assertEqual(journal["fillPrice"], trade["entryPrice"])
        self.assertEqual(journal["outcome"], "stopped out")
        self.assertEqual(trade["exitReason"], "stop")
        self.assertEqual(trade["exitPrice"], 40.00)
        self.assertEqual(exit_price, trade["exitPrice"])
        self.assertEqual(exit_price, 40.00)

    def test_target_fill_uses_the_same_price_in_both_books(self):
        sessions = [
            ("2026-11-11", ohlc(48.20, 49.00, 46.10, 47.55)),
            ("2026-11-12", ohlc(52.00, 56.40, 51.50, 55.90)),
        ]
        journal = journal_pick(sessions)
        book, _applied = settle_sessions(sessions)
        trade = book["closedTrades"][0]
        exit_price = journal_exit_price(sessions, journal["filledOn"])
        self.assertEqual(journal["fillPrice"], trade["entryPrice"])
        self.assertEqual(journal["outcome"], "target hit")
        self.assertEqual(trade["exitReason"], "target")
        self.assertEqual(trade["exitPrice"], TARGET)
        self.assertEqual(exit_price, trade["exitPrice"])

    def test_gap_through_the_target_exits_at_the_open_in_both_books(self):
        sessions = [
            ("2026-11-11", ohlc(48.20, 49.00, 46.10, 47.55)),
            ("2026-11-12", ohlc(57.00, 58.00, 56.50, 57.40)),
        ]
        journal = journal_pick(sessions)
        book, _applied = settle_sessions(sessions)
        trade = book["closedTrades"][0]
        exit_price = journal_exit_price(sessions, journal["filledOn"])
        self.assertEqual(journal["outcome"], "target hit")
        self.assertEqual(trade["exitPrice"], 57.00)
        self.assertEqual(exit_price, trade["exitPrice"])

    def test_fill_bar_opened_above_the_limit_targets_the_close_in_both_books(self):
        sessions = [("2026-11-11", ohlc(50.00, 60.00, 46.00, 56.00))]
        journal = journal_pick(sessions)
        book, _applied = settle_sessions(sessions)
        trade = book["closedTrades"][0]
        exit_price = journal_exit_price(sessions, journal["filledOn"])
        self.assertEqual(journal["fillPrice"], LIMIT)
        self.assertEqual(trade["entryPrice"], LIMIT)
        self.assertEqual(journal["outcome"], "target hit")
        self.assertEqual(trade["exitPrice"], TARGET)
        self.assertEqual(exit_price, trade["exitPrice"])
        self.assertNotEqual(exit_price, 50.00)

    def test_slippage_does_not_change_the_shared_fill_price(self):
        sessions = [("2026-12-14", ohlc(48.20, 49.00, 46.10, 47.55))]
        book = ledger_book(first="2026-12-14", marked="2026-12-11")
        journal = journal_pick([("2026-11-11", sessions[0][1])])
        updated, _applied = settle_sessions(sessions, book)
        self.assertEqual(journal["fillPrice"], LIMIT)
        self.assertEqual(updated["workingOrders"][-1]["fillPrice"], LIMIT)
        self.assertEqual(journal["fillPrice"], updated["workingOrders"][-1]["fillPrice"])
        self.assertEqual(updated["openPositions"][0]["entryPrice"], LIMIT)
        self.assertGreater(updated["openPositions"][0]["entryCostUsd"], 0)

    def test_settlement_and_the_journal_call_the_shared_helper(self):
        gap = {"open": 4500, "high": 4540, "low": 4480, "close": 4510}
        self.assertEqual(swing_fill_price.limit_fill_price(gap, 4665), 4500)
        stopped = {"open": 4000, "high": 4100, "low": 3950, "close": 4020}
        self.assertEqual(settle.exit_fill(stopped, 4275, 5581, False), ("stop", 4000))
        quote = ohlc(45.00, 45.40, 44.80, 45.10)
        self.assertEqual(scan.planned_fill(quote, ENTRY_LOW, LIMIT, "limit"), 45.00)
        self.assertIs(settle.swing_fill_price.limit_fill_price, swing_fill_price.limit_fill_price)
        source = (ROOT / "scripts" / "update-oversold-stocks.py").read_text(encoding="utf-8")
        self.assertIn("swing_fill_price.limit_fill_price", source)
        self.assertIn("swing_fill_price.exit_fill", source)


if __name__ == "__main__":
    unittest.main()
