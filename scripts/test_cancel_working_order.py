#!/usr/bin/env python3
"""Cancel path for swing working orders. No network."""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault(
    "BUYS_FEED_PATH",
    str(Path(tempfile.gettempdir()) / "mondo-cancel-working-order-buys.json"),
)
os.environ.setdefault(
    "SP500_CACHE_PATH",
    str(Path(tempfile.gettempdir()) / "mondo-cancel-working-order-sp500.json"),
)

import paper_settlement as settle

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "cancel_working_order.py"
ORDER_ID = "paper-test-ZD"
NOW = datetime.fromisoformat("2026-11-11T09:29:00-05:00")
TOUCH = {"open": 48.20, "high": 49.00, "low": 46.10, "close": 47.55}
QUIET = {"open": 50, "high": 51, "low": 49, "close": 50}


def settle_through(book, now):
    """Mark every completed session before now, with no limit touch."""
    closed = settle.last_closed_session(now)
    marked = settle.last_marked(book)
    if closed is None or (marked is not None and marked >= closed):
        return book
    start = settle.next_nyse_session(marked) if marked is not None else closed
    day = start
    while day is not None and day <= closed:
        book, applied = settle.settle_book(
            book, {"ZD": {day.isoformat(): QUIET}}, at(day.isoformat() + "T16:30:00-05:00")
        )
        if applied != [day.isoformat()]:
            raise AssertionError("could not settle " + day.isoformat())
        day = settle.next_nyse_session(day)
    return book


def at(text):
    return datetime.fromisoformat(text)


def book():
    return {
        "account": {"startingCash": 1000, "openedOn": "2026-11-09", "goalEquity": 1000000},
        "rules": {"fillWindowTradingDays": 5, "timeStopTradingDays": 8},
        "balances": {
            "cash": 1000,
            "cashReserved": 233.25,
            "cashAvailable": 766.75,
            "openRiskUsd": 19.5,
        },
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
            "shares": 5,
            "reservedCash": 233.25,
            "riskUsdAtLimit": 19.5,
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


def load_scan():
    spec = importlib.util.spec_from_file_location(
        "update_oversold_stocks", ROOT / "scripts" / "update-oversold-stocks.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CancelWorkingOrderTest(unittest.TestCase):
    def test_cancel_working_keeps_both_records_and_latest_is_canceled(self):
        original = settle_through(book(), NOW)
        record = settle.cancel_working_order(original, ORDER_ID, "Director cancel", now=NOW)
        self.assertEqual(original["workingOrders"][0]["status"], "working")
        self.assertEqual(len(original["workingOrders"]), 2)
        latest = settle.latest_orders(original)[0]
        self.assertEqual(latest["status"], "canceled")
        self.assertEqual(latest["canceledAt"], "2026-11-11T09:29:00-05:00")
        self.assertEqual(latest["cancelReason"], "Director cancel")
        self.assertEqual(latest["cancelSession"], "2026-11-11")
        self.assertEqual(record["status"], "canceled")
        self.assertEqual(len(settle.working_orders(original)), 1)
        self.assertEqual(original["events"][-1]["type"], "cancel")

    def test_cancel_after_filled_expired_or_canceled_is_refused(self):
        filled, _applied = settle.settle_book(
            book(), {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T16:30:00-05:00")
        )
        with self.assertRaises(settle.CancelError):
            settle.cancel_working_order(filled, ORDER_ID, "too late", now=NOW)
        self.assertEqual(settle.latest_orders(filled)[0]["status"], "filled")

        dates = ["2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17"]
        quiet = {"open": 50, "high": 51, "low": 49, "close": 50}
        expired, _applied = settle.settle_book(
            book(),
            {"ZD": {day: quiet for day in dates}},
            at("2026-11-17T16:30:00-05:00"),
        )
        with self.assertRaises(settle.CancelError):
            settle.cancel_working_order(expired, ORDER_ID, "too late", now=NOW)
        self.assertEqual(settle.latest_orders(expired)[0]["status"], "expired")

        canceled = settle_through(book(), NOW)
        settle.cancel_working_order(canceled, ORDER_ID, "first", now=NOW)
        with self.assertRaises(settle.CancelError):
            settle.cancel_working_order(canceled, ORDER_ID, "second", now=NOW)
        self.assertEqual(
            [row["status"] for row in canceled["workingOrders"] if row.get("id") == ORDER_ID],
            ["working", "canceled"],
        )

    def test_unknown_id_is_refused(self):
        original = settle_through(book(), NOW)
        with self.assertRaises(settle.CancelError):
            settle.cancel_working_order(original, "missing-id", "no such order", now=NOW)
        self.assertEqual(len(original["workingOrders"]), 1)
        self.assertEqual(original["workingOrders"][0]["status"], "working")

    def test_canceled_order_does_not_fill_when_the_limit_is_touched(self):
        canceled = settle_through(book(), NOW)
        settle.cancel_working_order(canceled, ORDER_ID, "pulled", now=NOW)
        settled, applied = settle.settle_book(
            canceled, {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertEqual(settle.latest_orders(settled)[0]["status"], "canceled")
        self.assertEqual(settled["openPositions"], [])
        self.assertNotIn("fill", [event["type"] for event in settled["events"]])
        self.assertEqual(
            [row["status"] for row in settled["workingOrders"] if row.get("id") == ORDER_ID],
            ["working", "canceled"],
        )

    def test_reserved_cash_is_released(self):
        canceled = settle_through(book(), NOW)
        settle.cancel_working_order(canceled, ORDER_ID, "pulled", now=NOW)
        self.assertEqual(canceled["balances"]["cash"], 1000)
        self.assertEqual(canceled["balances"]["cashReserved"], 233.25)
        self.assertEqual(canceled["balances"]["cashAvailable"], 766.75)
        self.assertEqual(canceled["balances"]["openRiskUsd"], 19.5)
        self.assertEqual(canceled["workingOrders"][0]["reservedCash"], 233.25)
        settled, applied = settle.settle_book(
            canceled, {"ZD": {"2026-11-11": QUIET}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertEqual(settled["balances"]["cashReserved"], 0)
        self.assertEqual(settled["balances"]["cashAvailable"], 1000)
        self.assertEqual(settle.working_orders(settled), [])

    def test_screener_count_drops(self):
        scan = load_scan()
        live = settle_through(book(), NOW)
        self.assertEqual(len(scan.swing_working_orders(live)), 1)
        settle.cancel_working_order(live, ORDER_ID, "pulled", now=NOW)
        self.assertEqual(len(scan.swing_working_orders(live)), 1)
        settled, _applied = settle.settle_book(
            live, {"ZD": {"2026-11-11": QUIET}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(len(scan.swing_working_orders(settled)), 0)

    def test_replay_is_idempotent_with_no_duplicate_cancel_records(self):
        canceled = settle_through(book(), NOW)
        settle.cancel_working_order(canceled, ORDER_ID, "pulled", now=NOW)
        settled, _applied = settle.settle_book(
            canceled, {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T16:30:00-05:00")
        )
        again, replayed = settle.settle_book(
            settled, {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T17:30:00-05:00")
        )
        self.assertEqual(replayed, [])
        self.assertEqual(
            [row["status"] for row in again["workingOrders"] if row.get("id") == ORDER_ID],
            ["working", "canceled"],
        )
        self.assertEqual(len([event for event in again["events"] if event.get("type") == "cancel"]), 1)
        with self.assertRaises(settle.CancelError):
            settle.cancel_working_order(again, ORDER_ID, "again", now=NOW)
        self.assertEqual(
            len([row for row in again["workingOrders"] if row.get("status") == "canceled"]),
            1,
        )

    def test_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(json.dumps(settle_through(book(), NOW), indent=2) + "\n", encoding="utf-8")
            before = path.read_text(encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    ORDER_ID,
                    "--reason",
                    "preview",
                    "--dry-run",
                    "--ledger",
                    str(path),
                    "--now",
                    "2026-11-11T09:29:00-05:00",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('"status": "canceled"', result.stdout)
            self.assertIn("Dry run. Ledger not written.", result.stdout)
            self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_cancel_refused_while_unsettled_and_bypass_still_fills_earlier_touch(self):
        quiet = {"open": 50, "high": 51, "low": 49, "close": 50}
        settled, applied = settle.settle_book(
            book(), {"ZD": {"2026-11-11": quiet}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertTrue(settle.is_working(settle.latest_orders(settled)[0]))
        cancel_at = datetime.fromisoformat("2026-11-13T12:00:00-05:00")
        with self.assertRaises(settle.CancelError) as raised:
            settle.cancel_working_order(settled, ORDER_ID, "late", now=cancel_at)
        self.assertIn("settle first", str(raised.exception))
        self.assertEqual(settle.latest_orders(settled)[0]["status"], "working")

        forced = copy.deepcopy(settled)
        settle.cancel_working_order(
            forced, ORDER_ID, "late", now=cancel_at, require_settled=False
        )
        self.assertEqual(settle.latest_orders(forced)[0]["cancelSession"], "2026-11-16")
        caught, applied = settle.settle_book(
            forced,
            {"ZD": {"2026-11-12": TOUCH, "2026-11-13": quiet}},
            at("2026-11-13T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-12", "2026-11-13"])
        self.assertEqual(caught["openPositions"][0]["filledOn"], "2026-11-12")
        self.assertEqual(caught["openPositions"][0]["entryPrice"], 46.65)
        self.assertEqual(settle.latest_orders(caught)[0]["status"], "filled")

    def test_weekend_cancel_session_maps_to_the_next_trading_day(self):
        quiet = {"open": 50, "high": 51, "low": 49, "close": 50}
        settled = book()
        for day in ("2026-11-11", "2026-11-12", "2026-11-13"):
            settled, applied = settle.settle_book(
                settled, {"ZD": {day: quiet}}, at(day + "T16:30:00-05:00")
            )
            self.assertEqual(applied, [day])
        saturday = datetime.fromisoformat("2026-11-14T12:00:00-05:00")
        record = settle.cancel_working_order(settled, ORDER_ID, "weekend", now=saturday)
        self.assertEqual(record["cancelSession"], "2026-11-16")
        self.assertNotEqual(record["cancelSession"], "2026-11-14")
        self.assertEqual(settle.cancel_session_for(saturday).isoformat(), "2026-11-16")

    def test_same_day_cancel_before_settlement_still_wins(self):
        quiet = {"open": 50, "high": 51, "low": 49, "close": 50}
        settled, applied = settle.settle_book(
            book(), {"ZD": {"2026-11-11": quiet}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        cancel_at = datetime.fromisoformat("2026-11-12T09:29:00-05:00")
        record = settle.cancel_working_order(settled, ORDER_ID, "same day", now=cancel_at)
        self.assertEqual(record["cancelSession"], "2026-11-12")
        after, applied = settle.settle_book(
            settled, {"ZD": {"2026-11-12": TOUCH}}, at("2026-11-12T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-12"])
        self.assertEqual(settle.latest_orders(after)[0]["status"], "canceled")
        self.assertEqual(after["openPositions"], [])
        self.assertNotIn("fill", [event["type"] for event in after["events"]])

    def test_cancel_at_1629_still_fills_the_touched_session(self):
        settled, applied = settle.settle_book(
            book(), {"ZD": {"2026-11-11": QUIET}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        cancel_at = datetime.fromisoformat("2026-11-12T16:29:00-05:00")
        record = settle.cancel_working_order(settled, ORDER_ID, "after the touch", now=cancel_at)
        self.assertEqual(record["cancelSession"], "2026-11-13")
        after, applied = settle.settle_book(
            settled, {"ZD": {"2026-11-12": TOUCH}}, at("2026-11-12T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-12"])
        self.assertEqual(after["openPositions"][0]["filledOn"], "2026-11-12")
        self.assertEqual(settle.latest_orders(after)[0]["status"], "filled")

    def test_cancel_at_1559_still_fills_a_morning_touch(self):
        settled, applied = settle.settle_book(
            book(), {"ZD": {"2026-11-11": QUIET}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        cancel_at = datetime.fromisoformat("2026-11-12T15:59:00-05:00")
        record = settle.cancel_working_order(settled, ORDER_ID, "afternoon", now=cancel_at)
        self.assertEqual(record["cancelSession"], "2026-11-13")
        after, applied = settle.settle_book(
            settled, {"ZD": {"2026-11-12": TOUCH}}, at("2026-11-12T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-12"])
        self.assertEqual(after["openPositions"][0]["filledOn"], "2026-11-12")
        self.assertEqual(after["openPositions"][0]["entryPrice"], 46.65)

    def test_preopen_cancel_applies_the_same_day_and_does_not_fill(self):
        settled, applied = settle.settle_book(
            book(), {"ZD": {"2026-11-11": QUIET}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        cancel_at = datetime.fromisoformat("2026-11-12T09:29:00-05:00")
        record = settle.cancel_working_order(settled, ORDER_ID, "pre-open", now=cancel_at)
        self.assertEqual(record["cancelSession"], "2026-11-12")
        after, applied = settle.settle_book(
            settled, {"ZD": {"2026-11-12": TOUCH}}, at("2026-11-12T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-12"])
        self.assertEqual(settle.latest_orders(after)[0]["status"], "canceled")
        self.assertEqual(after["openPositions"], [])
        self.assertNotIn("fill", [event["type"] for event in after["events"]])

    def test_early_close_cancel_after_the_open_rolls_to_the_next_session(self):
        self.assertIn(settle.date(2026, 11, 27), settle.nyse_early_closes(2026))
        settled = book()
        for day in ("2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17",
                    "2026-11-18", "2026-11-19", "2026-11-20", "2026-11-23", "2026-11-24",
                    "2026-11-25"):
            settled, applied = settle.settle_book(
                settled, {"ZD": {day: QUIET}}, at(day + "T16:30:00-05:00")
            )
            self.assertEqual(applied, [day])
        # The fill window is 5 sessions from 11-11, so this book would expire
        # before 11-27. Use a fresh eligible session and settle the prior day.
        live = book()
        live["workingOrders"][0]["firstEligibleSession"] = "2026-11-27"
        live["events"][0]["session"] = "2026-11-25"
        live["events"][0]["at"] = "2026-11-25T16:05:00-05:00"
        live, applied = settle.settle_book(
            live, {"ZD": {"2026-11-25": QUIET}}, at("2026-11-25T16:30:00-05:00")
        )
        # 11-25 is already the mark, and 11-26 is Thanksgiving, so the book is
        # settled through the last completed session before 11-27 10:00.
        cancel_at = datetime.fromisoformat("2026-11-27T10:00:00-05:00")
        record = settle.cancel_working_order(live, ORDER_ID, "early close", now=cancel_at)
        self.assertEqual(record["cancelSession"], "2026-11-30")
        self.assertNotEqual(record["cancelSession"], "2026-11-27")

    def _settled_through_1112(self):
        settled = book()
        for day in ("2026-11-11", "2026-11-12"):
            settled, applied = settle.settle_book(
                settled, {"ZD": {day: QUIET}}, at(day + "T16:30:00-05:00")
            )
            self.assertEqual(applied, [day])
        return settled

    def _abc(self, first):
        return {
            "id": "paper-test-ABC",
            "status": "working",
            "side": "buy",
            "symbol": "ABC",
            "name": "ABC Corp",
            "orderType": "limit",
            "limitPrice": 20.00,
            "stop": 18.00,
            "target": 24.00,
            "shares": 2,
            "reservedCash": 40.00,
            "riskUsdAtLimit": 4.00,
            "firstEligibleSession": first,
            "fillWindowTradingDays": 5,
            "timeStopTradingDaysAfterFill": 8,
        }

    def test_rolled_cancel_still_settles_the_gap_session_and_zd_fills(self):
        settled = self._settled_through_1112()
        cancel_at = datetime.fromisoformat("2026-11-13T11:00:00-05:00")
        record = settle.cancel_working_order(settled, ORDER_ID, "rolled", now=cancel_at)
        self.assertEqual(record["cancelSession"], "2026-11-16")
        settled["workingOrders"].append(self._abc("2026-11-16"))
        after, applied = settle.settle_book(
            settled,
            {"ZD": {"2026-11-13": TOUCH}, "ABC": {"2026-11-13": QUIET}},
            at("2026-11-13T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-13"])
        zd = [row for row in after["openPositions"] if row.get("symbol") == "ZD"]
        self.assertEqual(len(zd), 1)
        self.assertEqual(zd[0]["filledOn"], "2026-11-13")
        self.assertEqual(zd[0]["entryPrice"], 46.65)

    def test_rolled_cancel_without_abc_still_fills_zd(self):
        settled = self._settled_through_1112()
        settle.cancel_working_order(
            settled, ORDER_ID, "rolled", now=datetime.fromisoformat("2026-11-13T11:00:00-05:00")
        )
        after, applied = settle.settle_book(
            settled, {"ZD": {"2026-11-13": TOUCH}}, at("2026-11-13T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-13"])
        self.assertEqual(after["openPositions"][0]["filledOn"], "2026-11-13")

    def test_rolled_cancel_with_abc_eligible_on_the_gap_session_fills_zd(self):
        settled = self._settled_through_1112()
        settle.cancel_working_order(
            settled, ORDER_ID, "rolled", now=datetime.fromisoformat("2026-11-13T11:00:00-05:00")
        )
        settled["workingOrders"].append(self._abc("2026-11-13"))
        after, applied = settle.settle_book(
            settled,
            {"ZD": {"2026-11-13": TOUCH}, "ABC": {"2026-11-13": QUIET}},
            at("2026-11-13T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-13"])
        zd = [row for row in after["openPositions"] if row.get("symbol") == "ZD"]
        self.assertEqual(zd[0]["filledOn"], "2026-11-13")

    def test_pending_cancel_holds_reserved_cash_and_the_slot_until_cancel_session(self):
        scan = load_scan()
        settled = self._settled_through_1112()
        settle.cancel_working_order(
            settled, ORDER_ID, "rolled", now=datetime.fromisoformat("2026-11-13T11:00:00-05:00")
        )
        self.assertEqual(settled["balances"]["cashReserved"], 233.25)
        self.assertEqual(len(scan.swing_working_orders(settled)), 1)
        self.assertEqual(len(settle.working_orders(settled)), 1)
        held, applied = settle.settle_book(
            settled, {"ZD": {"2026-11-13": QUIET}}, at("2026-11-13T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-13"])
        self.assertEqual(held["balances"]["cashReserved"], 233.25)
        self.assertEqual(len(scan.swing_working_orders(held)), 1)
        released, applied = settle.settle_book(
            held, {"ZD": {"2026-11-16": QUIET}}, at("2026-11-16T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-16"])
        self.assertEqual(released["balances"]["cashReserved"], 0)
        self.assertEqual(len(scan.swing_working_orders(released)), 0)
        self.assertEqual(settle.latest_orders(released)[0]["status"], "canceled")
        self.assertEqual(released["openPositions"], [])

    def test_pending_cancel_with_no_touch_releases_at_cancel_session_and_never_fills(self):
        settled = self._settled_through_1112()
        settle.cancel_working_order(
            settled, ORDER_ID, "rolled", now=datetime.fromisoformat("2026-11-13T11:00:00-05:00")
        )
        after, applied = settle.settle_book(
            settled,
            {"ZD": {"2026-11-13": QUIET, "2026-11-16": TOUCH}},
            at("2026-11-16T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-13", "2026-11-16"])
        self.assertEqual(settle.latest_orders(after)[0]["status"], "canceled")
        self.assertEqual(after["openPositions"], [])
        self.assertNotIn("fill", [event["type"] for event in after["events"]])
        self.assertEqual(after["balances"]["cashReserved"], 0)

    def test_negative_cash_guard_and_expiry_are_unchanged(self):
        poor = book()
        poor["rules"]["costEffectiveFrom"] = "2026-12-14"
        poor["balances"]["cash"] = 10
        held, applied = settle.settle_book(
            poor, {"ZD": {"2026-11-11": TOUCH}}, at("2026-11-11T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertTrue(settle.is_working(settle.latest_orders(held)[0]))
        self.assertEqual(held["balances"]["cash"], 10)
        self.assertEqual(held["openPositions"], [])

        dates = ["2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17"]
        expired, applied = settle.settle_book(
            poor,
            {"ZD": {day: TOUCH for day in dates}},
            at("2026-11-17T16:30:00-05:00"),
        )
        self.assertEqual(applied, dates)
        latest = settle.latest_orders(expired)[0]
        self.assertEqual(latest["status"], "expired")
        self.assertEqual(latest["expiredOn"], "2026-11-17")
        self.assertEqual(expired["balances"]["cash"], 10)


if __name__ == "__main__":
    unittest.main()
