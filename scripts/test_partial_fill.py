#!/usr/bin/env python3
"""Partial swing fills. No network."""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault(
    "BUYS_FEED_PATH",
    str(Path(tempfile.gettempdir()) / "mondo-partial-fill-buys.json"),
)

import paper_settlement as settle

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "stocks" / "paper" / "ledger.json"
ORDER_ID = "paper-test-ZD"
TOUCH = {"open": 48.20, "high": 49.00, "low": 46.10, "close": 47.55}
QUIET = {"open": 50.00, "high": 51.00, "low": 49.00, "close": 50.00}


def at(text):
    return datetime.fromisoformat(text)


def book(shares=5, cash=1000):
    return {
        "account": {"startingCash": 1000, "openedOn": "2026-11-09", "goalEquity": 1000000},
        "rules": {"fillWindowTradingDays": 5, "timeStopTradingDays": 8},
        "balances": {"cash": cash, "cashReserved": round(shares * 46.65, 2)},
        "workingOrders": [{
            "id": ORDER_ID,
            "status": "working",
            "side": "buy",
            "symbol": "ZD",
            "name": "ZD Corp",
            "orderType": "limit",
            "limitPrice": 46.65,
            "stop": 42.75,
            "target": 55.81,
            "shares": shares,
            "reservedCash": round(shares * 46.65, 2),
            "riskUsdAtLimit": round(shares * 3.9, 2),
            "firstEligibleSession": "2026-11-11",
            "fillWindowTradingDays": 5,
            "timeStopTradingDaysAfterFill": 8,
        }],
        "openPositions": [],
        "closedTrades": [],
        "events": [{
            "at": "2026-11-10T16:05:00-05:00",
            "session": "2026-11-10",
            "type": "mark",
            "detail": "Marked 2026-11-10.",
        }],
    }


class PartialFillTest(unittest.TestCase):
    def test_full_fill_is_unchanged(self):
        updated, applied = settle.settle_book(
            book(), {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        latest = settle.latest_orders(updated)[0]
        self.assertEqual(latest["status"], "filled")
        self.assertEqual(latest["fillPrice"], 46.65)
        self.assertEqual(updated["openPositions"][0]["shares"], 5)
        self.assertEqual(updated["openPositions"][0]["entryPrice"], 46.65)
        self.assertNotIn("partial", [row.get("status") for row in updated["workingOrders"]])
        self.assertEqual(settle.working_orders(updated), [])

    def test_partial_when_cash_covers_n_of_m_shares(self):
        # 46.65 * 2 = 93.30, so 100 cash covers 2 of 5 shares.
        updated, applied = settle.settle_book(
            book(shares=5, cash=100), {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        partial = [row for row in updated["workingOrders"] if row.get("status") == "partial"][0]
        self.assertEqual(partial["filledQty"], 2)
        self.assertEqual(partial["remainingQty"], 3)
        self.assertEqual(partial["fillPrice"], 46.65)
        latest = settle.latest_orders(updated)[0]
        self.assertEqual(latest["status"], "working")
        self.assertEqual(latest["shares"], 3)
        self.assertEqual(latest["filledQty"], 2)
        self.assertEqual(latest["remainingQty"], 3)
        self.assertTrue(settle.is_working(latest))
        self.assertEqual(updated["openPositions"][0]["shares"], 2)
        self.assertEqual(updated["balances"]["cash"], round(100 - 93.30, 2))
        self.assertGreaterEqual(updated["balances"]["cash"], 0)
        self.assertEqual(len(settle.working_orders(updated)), 1)

    def test_zero_shares_means_no_fill(self):
        updated, applied = settle.settle_book(
            book(shares=5, cash=10), {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertTrue(settle.is_working(settle.latest_orders(updated)[0]))
        self.assertEqual(updated["openPositions"], [])
        self.assertEqual(updated["balances"]["cash"], 10)
        self.assertNotIn("fill", [event["type"] for event in updated["events"]])

    def test_remainder_settles_on_a_later_touch(self):
        first, _applied = settle.settle_book(
            book(shares=5, cash=100), {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T16:30:00-05:00")
        )
        first["balances"]["cash"] = 1000
        later, applied = settle.settle_book(
            first, {"ZD": {"2026-11-12": TOUCH}}, at("2026-11-12T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-12"])
        self.assertEqual(settle.latest_orders(later)[0]["status"], "filled")
        self.assertEqual(later["openPositions"][0]["shares"], 5)
        self.assertEqual(later["openPositions"][0]["entryPrice"], 46.65)
        self.assertEqual(settle.working_orders(later), [])

    def test_cancel_of_a_partially_filled_order(self):
        partial, _applied = settle.settle_book(
            book(shares=5, cash=100), {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T16:30:00-05:00")
        )
        record = settle.cancel_working_order(
            partial, ORDER_ID, "cancel remainder", now=datetime.fromisoformat("2026-11-12T09:00:00-05:00")
        )
        self.assertEqual(record["status"], "canceled")
        self.assertEqual(record["shares"], 3)
        self.assertEqual(settle.latest_orders(partial)[0]["status"], "canceled")
        self.assertEqual(partial["openPositions"][0]["shares"], 2)
        after, applied = settle.settle_book(
            partial, {"ZD": {"2026-11-12": TOUCH}}, at("2026-11-12T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-12"])
        self.assertEqual(after["openPositions"][0]["shares"], 2)
        self.assertEqual(settle.latest_orders(after)[0]["status"], "canceled")

    def test_replay_is_idempotent(self):
        filled, applied = settle.settle_book(
            book(shares=5, cash=100), {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        again, replayed = settle.settle_book(
            filled, {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T17:30:00-05:00")
        )
        self.assertEqual(replayed, [])
        self.assertEqual(again["workingOrders"], filled["workingOrders"])
        self.assertEqual(again["openPositions"], filled["openPositions"])
        self.assertEqual(
            len([row for row in again["workingOrders"] if row.get("status") == "partial"]),
            1,
        )

    def test_guard_and_expiry_are_unchanged(self):
        poor = book(shares=5, cash=10)
        poor["rules"]["costEffectiveFrom"] = "2026-12-14"
        held, applied = settle.settle_book(
            poor, {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertTrue(settle.is_working(settle.latest_orders(held)[0]))
        self.assertEqual(held["balances"]["cash"], 10)
        dates = ["2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17"]
        expired, applied = settle.settle_book(
            poor, {"ZD": {day: TOUCH for day in dates}}, at("2026-11-17T16:30:00-05:00")
        )
        self.assertEqual(applied, dates)
        self.assertEqual(settle.latest_orders(expired)[0]["status"], "expired")
        self.assertEqual(expired["balances"]["cash"], 10)

        original_fit = settle.fit_shares_to_cash
        settle.fit_shares_to_cash = lambda shares, price_cents, rate, cash_cents: int(shares)
        try:
            with self.assertRaises(settle.SettlementError) as raised:
                settle.settle_book(
                    poor, {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T16:30:00-05:00")
                )
            self.assertIn("fill that would push cash below", str(raised.exception))
        finally:
            settle.fit_shares_to_cash = original_fit

    def test_committed_ledger_settlement_is_byte_identical(self):
        original = LEDGER.read_text(encoding="utf-8")
        book = json.loads(original)
        marks = [event["session"] for event in book["events"] if event.get("type") == "mark"]
        updated, applied = settle.settle_book(
            copy.deepcopy(book), {}, at(marks[-1] + "T16:30:00-05:00")
        )
        self.assertEqual(applied, [])
        self.assertEqual(settle.dumps(updated), original)


if __name__ == "__main__":
    unittest.main()
