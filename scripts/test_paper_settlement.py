#!/usr/bin/env python3
"""Fixture tests for paper-book settlement. No network."""

from __future__ import annotations

import copy
import json
import os
import re
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from io import StringIO
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault(
    "BUYS_FEED_PATH",
    str(Path(tempfile.gettempdir()) / "mondo-paper-settlement-buys.json"),
)

os.environ.setdefault("SP500_CACHE_PATH", str(Path(tempfile.gettempdir()) / "mondo-sp500-cache-absent.json"))

import paper_settlement as settle

EASTERN = ZoneInfo("America/New_York")
LEDGER = Path(__file__).resolve().parents[1] / "stocks" / "paper" / "ledger.json"
PRODUCTION_TEXT = LEDGER.read_text(encoding="utf-8")


def at(text):
    return datetime.fromisoformat(text)


def bar(open_, high, low, close):
    return {"open": open_, "high": high, "low": low, "close": close}


def quiet(day):
    return bar(50, 51, 49, 50)


TERMINAL_ORDER = {"expired", "canceled", "cancelled", "filled", "rejected"}
TERMINAL_FIELDS = ("at", "expiredOn", "reason", "filledOn", "filledAt", "fillPrice", "filled")


def opening_order(order):
    """The order as placed, before a later expired or filled record.

    Production stores the latest record for an id. Replay still needs the
    working buy limit. Terminal fields stay off that opening copy. This does
    not rewrite the production file.
    """
    status = str(order.get("status") or "working").lower()
    if status not in TERMINAL_ORDER:
        return order
    opening = {key: value for key, value in order.items() if key not in TERMINAL_FIELDS}
    opening["status"] = "working"
    note = str(opening.get("note") or "")
    if note.startswith(("Expired", "Filled", "Canceled", "Cancelled")):
        del opening["note"]
    return opening


def load_book():
    """Opening book for a scenario.

    Settlement tests replay the working buy limit, before later marks, the
    expiry, and the stretch restart. The production file keeps only the
    latest record for each order id. This does not rewrite that file.
    """
    book = json.loads(PRODUCTION_TEXT)
    book["events"] = [
        event for event in book["events"]
        if event.get("type") not in {"mark", "fill", "exit", "expiry", "stretch_goal_restarted", "stretch_goal_reset"}
    ]
    seen = set()
    original = []
    for order in book.get("workingOrders") or []:
        if not isinstance(order, dict):
            continue
        order_id = order.get("id")
        if order_id:
            if order_id in seen:
                continue
            seen.add(order_id)
        original.append(opening_order(order))
    book["workingOrders"] = original
    book["openPositions"] = []
    book["closedTrades"] = []
    return book


def types(book):
    return [event["type"] for event in book["events"]]


# Settlement writes one mark event per session. Dollar amounts inside the
# detail are the equity and cash figures; the event itself has no separate
# numeric equity or cash fields.
DAY = r"\d{4}-\d{2}-\d{2}"
MONEY = r"-?\$[0-9]{1,3}(?:,[0-9]{3})*\.[0-9]{2}"
MARK_DETAIL = re.compile(
    r"Marked (?P<day>" + DAY + r")\. "
    r"Equity (?P<equity>" + MONEY + r"), "
    r"cash (?P<cash>" + MONEY + r"), "
    r"reserved (?P<reserved>" + MONEY + r"), "
    r"available (?P<available>" + MONEY + r"), "
    r"market value (?P<market>" + MONEY + r"), "
    r"open risk (?P<risk>" + MONEY + r")\. "
    r"Versus start (?P<versus>" + MONEY + r")\. "
    r"Goal progress (?P<progress>-?[0-9]+\.[0-9]{2})%"
    r"(?:\. Marks .+)?\."
)
NON_NEGATIVE = ("equity", "cash", "reserved", "available", "market", "risk")


def as_money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def dollars(token):
    return Decimal(token.replace("$", "").replace(",", ""))


def book_start_text(book):
    account = book.get("account")
    if not isinstance(account, dict):
        return None
    raw = account.get("openedOn")
    if raw is None or raw == "":
        return None
    return raw


class PaperSettlementTest(unittest.TestCase):
    def book(self):
        return load_book()

    def assert_history_kept(self, original, updated):
        self.assertEqual(updated["events"][:2], original["events"])
        self.assertIn("\u2013", updated["events"][1]["detail"])
        self.assertEqual(updated["workingOrders"][0], original["workingOrders"][0])
        self.assertEqual(updated["skippedFromJournal"], original["skippedFromJournal"])
        self.assertEqual(updated["policy"], original["policy"])
        self.assertEqual(updated["schemaVersion"], 1)

    def test_calendar_matches_the_published_nyse_list(self):
        self.assertEqual(settle.nyse_closures(2026), {
            date(2026, 1, 1),
            date(2026, 1, 19),
            date(2026, 2, 16),
            date(2026, 4, 3),
            date(2026, 5, 25),
            date(2026, 6, 19),
            date(2026, 7, 3),
            date(2026, 9, 7),
            date(2026, 11, 26),
            date(2026, 12, 25),
        })
        self.assertEqual(settle.nyse_closures(2027), {
            date(2027, 1, 1),
            date(2027, 1, 18),
            date(2027, 2, 15),
            date(2027, 3, 26),
            date(2027, 5, 31),
            date(2027, 6, 18),
            date(2027, 7, 5),
            date(2027, 9, 6),
            date(2027, 11, 25),
            date(2027, 12, 24),
        })
        self.assertEqual(settle.nyse_closures(2028), {
            date(2028, 1, 17),
            date(2028, 2, 21),
            date(2028, 4, 14),
            date(2028, 5, 29),
            date(2028, 6, 19),
            date(2028, 7, 4),
            date(2028, 9, 4),
            date(2028, 11, 23),
            date(2028, 12, 25),
        })
        self.assertNotIn(date(2027, 12, 31), settle.nyse_closures(2027))
        self.assertNotIn(date(2028, 1, 1), settle.nyse_closures(2028))

    def test_veterans_day_is_a_session_and_early_closes_stay_open(self):
        self.assertTrue(settle.is_nyse_session(date(2026, 11, 11)))
        self.assertTrue(settle.is_nyse_session(date(2026, 10, 12)))
        self.assertTrue(settle.is_nyse_session(date(2026, 11, 27)))
        self.assertTrue(settle.is_nyse_session(date(2026, 12, 24)))
        self.assertTrue(settle.is_nyse_session(date(2028, 7, 3)))
        self.assertFalse(settle.is_nyse_session(date(2026, 11, 26)))
        self.assertFalse(settle.is_nyse_session(date(2026, 11, 14)))
        self.assertFalse(settle.is_nyse_session(date(2026, 11, 15)))
        self.assertEqual(
            [day.isoformat() for day in settle.session_dates(date(2026, 11, 11), date(2026, 11, 17))],
            ["2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17"],
        )

    def test_early_close_stamp_is_five_minutes_after_the_one_oclock_close(self):
        self.assertEqual(settle.nyse_early_closes(2026), {
            date(2026, 11, 27),
            date(2026, 12, 24),
        })
        self.assertEqual(settle.nyse_early_closes(2027), {
            date(2027, 11, 26),
        })
        self.assertEqual(settle.nyse_early_closes(2028), {
            date(2028, 7, 3),
            date(2028, 11, 24),
        })
        self.assertNotIn(date(2026, 7, 2), settle.nyse_early_closes(2026))
        self.assertNotIn(date(2027, 7, 2), settle.nyse_early_closes(2027))
        self.assertTrue(settle.is_nyse_session(date(2026, 7, 2)))
        self.assertTrue(settle.is_nyse_session(date(2027, 7, 2)))
        self.assertIn(date(2027, 12, 24), settle.nyse_closures(2027))
        self.assertNotIn(date(2027, 12, 24), settle.nyse_early_closes(2027))
        self.assertFalse(settle.is_nyse_session(date(2027, 12, 24)))
        self.assertEqual(settle.session_stamp(date(2026, 11, 27)), "2026-11-27T13:05:00-05:00")
        self.assertEqual(settle.session_stamp(date(2026, 12, 24)), "2026-12-24T13:05:00-05:00")
        self.assertEqual(settle.session_stamp(date(2026, 7, 2)), "2026-07-02T16:05:00-04:00")
        self.assertEqual(settle.session_stamp(date(2027, 7, 2)), "2027-07-02T16:05:00-04:00")
        self.assertEqual(settle.session_stamp(date(2027, 11, 26)), "2027-11-26T13:05:00-05:00")
        self.assertEqual(settle.session_stamp(date(2028, 7, 3)), "2028-07-03T13:05:00-04:00")
        self.assertEqual(settle.session_stamp(date(2026, 11, 25)), "2026-11-25T16:05:00-05:00")

        book = self.book()
        book["workingOrders"][0]["firstEligibleSession"] = "2026-11-27"
        updated, applied = settle.settle_book(
            book,
            {"ZD": {"2026-11-27": quiet("2026-11-27")}},
            at("2026-11-27T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-27"])
        self.assertEqual(updated["balances"]["asOf"], "2026-11-27T13:05:00-05:00")
        marks = [event for event in updated["events"] if event["type"] == "mark"]
        self.assertEqual([event["at"] for event in marks], ["2026-11-27T13:05:00-05:00"])
        self.assertEqual(updated["balances"]["cash"], 1000)
        self.assertEqual(updated["balances"]["equity"], 1000)

    def test_schedule_gate_is_dst_safe(self):
        book = self.book()
        winter_early = at("2026-11-11T20:30:00+00:00")
        winter_close = at("2026-11-11T21:30:00+00:00")
        summer_close = at("2026-07-15T20:30:00+00:00")
        summer_late = at("2026-07-15T21:30:00+00:00")
        self.assertEqual(settle.last_closed_session(winter_early), date(2026, 11, 10))
        self.assertEqual(settle.sessions_due(book, winter_early), [])
        self.assertEqual(settle.last_closed_session(winter_close), date(2026, 11, 11))
        self.assertEqual(settle.last_closed_session(summer_close), date(2026, 7, 15))
        self.assertEqual(settle.last_closed_session(summer_late), date(2026, 7, 15))
        self.assertEqual(settle.last_closed_session(at("2026-07-15T16:29:00-04:00")), date(2026, 7, 14))
        self.assertEqual(settle.last_closed_session(at("2026-11-14T12:00:00-05:00")), date(2026, 11, 13))
        self.assertEqual(settle.last_closed_session(at("2026-04-03T16:30:00-04:00")), date(2026, 4, 2))
        self.assertEqual(settle.session_stamp(date(2026, 11, 11)), "2026-11-11T16:05:00-05:00")
        self.assertEqual(settle.session_stamp(date(2026, 7, 15)), "2026-07-15T16:05:00-04:00")
        self.assertEqual(settle.chart_session_date(1794321000), date(2026, 11, 10))
        self.assertEqual(settle.chart_session_date(1793367000), date(2026, 10, 30))

    def test_fill_at_the_limit_when_the_session_trades_down_to_it(self):
        original = self.book()
        bars = {"ZD": {"2026-11-11": bar(48.20, 49.00, 46.10, 47.55)}}
        updated, applied = settle.settle_book(original, bars, at("2026-11-11T16:30:00-05:00"))
        self.assertEqual(applied, ["2026-11-11"])
        self.assert_history_kept(original, updated)
        self.assertEqual(len(updated["workingOrders"]), 2)
        filled = updated["workingOrders"][1]
        self.assertEqual(filled["status"], "filled")
        self.assertEqual(filled["fillPrice"], 46.65)
        self.assertNotEqual(filled["fillPrice"], 47.55)
        self.assertEqual(filled["filledOn"], "2026-11-11")
        self.assertEqual(updated["openPositions"][0]["entryPrice"], 46.65)
        self.assertEqual(updated["openPositions"][0]["mark"], 47.55)
        self.assertEqual(updated["openPositions"][0]["unrealizedPnlUsd"], 4.5)
        self.assertEqual(updated["closedTrades"], [])
        balances = updated["balances"]
        self.assertEqual(balances["cash"], 766.75)
        self.assertEqual(balances["cashReserved"], 0)
        self.assertEqual(balances["cashAvailable"], 766.75)
        self.assertEqual(balances["marketValue"], 237.75)
        self.assertEqual(balances["equity"], 1004.5)
        self.assertEqual(balances["openRiskUsd"], 19.5)
        self.assertEqual(balances["versusStartUsd"], 4.5)
        self.assertEqual(balances["asOf"], "2026-11-11T16:05:00-05:00")
        self.assertEqual(types(updated), ["account_opened", "order_placed", "fill", "stretch_goal_started", "mark"])
        self.assertIn("Goal progress 0.10%", updated["events"][-1]["detail"])
        self.assertIn("Marks ZD 47.55", updated["events"][-1]["detail"])

    def test_yahoo_float_at_the_limit_still_fills(self):
        bars = {"ZD": {"2026-11-11": bar(50, 51, 46.650001525878906, 49)}}
        updated, _applied = settle.settle_book(self.book(), bars, at("2026-11-11T16:30:00-05:00"))
        self.assertEqual(updated["workingOrders"][1]["fillPrice"], 46.65)
        self.assertEqual(settle.to_cents(46.650001525878906), 4665)

    def test_fill_at_the_open_when_the_open_is_below_the_limit(self):
        bars = {"ZD": {"2026-11-11": bar(46.00, 47.00, 45.50, 46.40)}}
        updated, _applied = settle.settle_book(self.book(), bars, at("2026-11-11T16:30:00-05:00"))
        self.assertEqual(updated["openPositions"][0]["entryPrice"], 46)
        self.assertEqual(updated["balances"]["cash"], 770)
        self.assertEqual(updated["balances"]["openRiskUsd"], 16.25)
        self.assertEqual(updated["balances"]["marketValue"], 232)
        self.assertEqual(updated["balances"]["equity"], 1002)
        self.assertEqual(updated["openPositions"][0]["unrealizedPnlUsd"], 2)

    def test_no_fill_when_the_low_stays_above_the_limit(self):
        original = self.book()
        bars = {"ZD": {"2026-11-11": bar(50.10, 51.40, 46.66, 49.80)}}
        updated, applied = settle.settle_book(original, bars, at("2026-11-11T16:30:00-05:00"))
        self.assertEqual(applied, ["2026-11-11"])
        self.assertEqual(updated["workingOrders"], original["workingOrders"])
        self.assertEqual(updated["openPositions"], [])
        self.assertEqual(updated["closedTrades"], [])
        self.assertEqual(types(updated), ["account_opened", "order_placed", "mark"])
        balances = updated["balances"]
        self.assertEqual(balances["cash"], 1000)
        self.assertEqual(balances["cashReserved"], 233.25)
        self.assertEqual(balances["cashAvailable"], 766.75)
        self.assertEqual(balances["marketValue"], 0)
        self.assertEqual(balances["equity"], 1000)
        self.assertEqual(balances["openRiskUsd"], 19.5)
        self.assertEqual(balances["versusStartUsd"], 0)
        self.assertIn("Goal progress 0.10%", updated["events"][-1]["detail"])

    def test_signal_session_and_an_open_session_do_not_fill(self):
        original = self.book()
        touch = bar(50, 51, 40, 50.56)
        bars = {"ZD": {"2026-11-10": touch, "2026-11-11": touch}}
        morning, applied = settle.settle_book(original, bars, at("2026-11-11T07:44:00-05:00"))
        self.assertEqual(applied, [])
        self.assertEqual(morning["events"], original["events"])
        self.assertEqual(morning["workingOrders"], original["workingOrders"])
        self.assertEqual(morning["balances"], original["balances"])
        later_bars = {
            "ZD": {
                "2026-11-10": touch,
                "2026-11-11": bar(51, 52, 48, 49),
            }
        }
        updated, applied = settle.settle_book(original, later_bars, at("2026-11-11T16:30:00-05:00"))
        self.assertEqual(applied, ["2026-11-11"])
        self.assertEqual(len(updated["workingOrders"]), 1)
        self.assertEqual(updated["workingOrders"][0]["status"], "working")
        self.assertEqual(updated["openPositions"], [])
        self.assertEqual(updated["balances"]["cash"], 1000)
        self.assertNotIn("fill", types(updated))

    def test_stop_then_a_later_session(self):
        book = self.filled()
        bars = {"ZD": {"2026-11-12": bar(45, 45.50, 42, 43)}}
        updated, applied = settle.settle_book(book, bars, at("2026-11-12T16:30:00-05:00"))
        self.assertEqual(applied, ["2026-11-12"])
        self.assertEqual(updated["openPositions"], [])
        trade = updated["closedTrades"][0]
        self.assertEqual(trade["exitReason"], "stop")
        self.assertEqual(trade["exitPrice"], 42.75)
        self.assertEqual(trade["entryPrice"], 46.65)
        self.assertEqual(trade["realizedPnlUsd"], -19.5)
        self.assertEqual(trade["realizedPnlPct"], -8.36)
        self.assertEqual(trade["cashAfter"], 980.5)
        self.assertEqual(trade["equityAfter"], 980.5)
        self.assertEqual(updated["balances"]["cash"], 980.5)
        self.assertEqual(updated["balances"]["equity"], 980.5)
        self.assertEqual(updated["balances"]["marketValue"], 0)
        self.assertEqual(updated["balances"]["openRiskUsd"], 0)
        self.assertEqual(updated["balances"]["versusStartUsd"], -19.5)
        exit_event = next(event for event in updated["events"] if event["type"] == "exit")
        self.assertEqual(exit_event["exitReason"], "stop")
        self.assertEqual(exit_event["session"], "2026-11-12")

    def test_target_on_a_later_session(self):
        book = self.filled()
        bars = {"ZD": {"2026-11-12": bar(54, 56.20, 53, 55.90)}}
        updated, _applied = settle.settle_book(book, bars, at("2026-11-12T16:30:00-05:00"))
        trade = updated["closedTrades"][0]
        self.assertEqual(trade["exitReason"], "target")
        self.assertEqual(trade["exitPrice"], 55.81)
        self.assertEqual(trade["realizedPnlUsd"], 45.8)
        self.assertEqual(trade["realizedPnlPct"], 19.64)
        self.assertEqual(updated["balances"]["cash"], 1045.8)
        self.assertEqual(updated["balances"]["equity"], 1045.8)
        self.assertEqual(updated["balances"]["versusStartUsd"], 45.8)

    def test_gap_down_through_the_stop_and_gap_through_the_target(self):
        book = self.filled()
        stopped, _applied = settle.settle_book(
            book,
            {"ZD": {"2026-11-12": bar(40, 41, 39.50, 40.20)}},
            at("2026-11-12T16:30:00-05:00"),
        )
        stop = stopped["closedTrades"][0]
        self.assertEqual(stop["exitReason"], "stop")
        self.assertEqual(stop["exitPrice"], 40)
        self.assertEqual(stop["realizedPnlUsd"], -33.25)
        self.assertEqual(stopped["balances"]["cash"], 966.75)
        targeted, _applied = settle.settle_book(
            book,
            {"ZD": {"2026-11-12": bar(57, 58, 56.50, 57.40)}},
            at("2026-11-12T16:30:00-05:00"),
        )
        target = targeted["closedTrades"][0]
        self.assertEqual(target["exitReason"], "target")
        self.assertEqual(target["exitPrice"], 57)
        self.assertEqual(target["realizedPnlUsd"], 51.75)
        self.assertEqual(targeted["balances"]["cash"], 1051.75)
        self.assertNotIn("target", [event["exitReason"] for event in stopped["events"] if event["type"] == "exit"])

    def test_same_bar_stop_and_target_stop_wins(self):
        book = self.filled()
        inside, _applied = settle.settle_book(
            book,
            {"ZD": {"2026-11-12": bar(50, 60, 42, 48)}},
            at("2026-11-12T16:30:00-05:00"),
        )
        trade = inside["closedTrades"][0]
        self.assertEqual(trade["exitReason"], "stop")
        self.assertEqual(trade["exitPrice"], 42.75)
        self.assertNotEqual(trade["exitPrice"], 55.81)
        self.assertEqual(inside["balances"]["cash"], 980.5)
        gapped, _applied = settle.settle_book(
            book,
            {"ZD": {"2026-11-12": bar(40, 60, 39, 41)}},
            at("2026-11-12T16:30:00-05:00"),
        )
        gap = gapped["closedTrades"][0]
        self.assertEqual(gap["exitReason"], "stop")
        self.assertEqual(gap["exitPrice"], 40)
        self.assertEqual(gapped["balances"]["equity"], 966.75)

    def test_fill_bar_does_not_sell_the_high_that_printed_before_the_limit(self):
        held, _applied = settle.settle_book(
            self.book(),
            {"ZD": {"2026-11-11": bar(50, 60, 46, 49)}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(held["closedTrades"], [])
        self.assertEqual(held["openPositions"][0]["entryPrice"], 46.65)
        self.assertEqual(held["openPositions"][0]["mark"], 49)
        sold, _applied = settle.settle_book(
            self.book(),
            {"ZD": {"2026-11-11": bar(50, 60, 46, 56)}},
            at("2026-11-11T16:30:00-05:00"),
        )
        trade = sold["closedTrades"][0]
        self.assertEqual(trade["exitReason"], "target")
        self.assertEqual(trade["exitPrice"], 55.81)
        self.assertEqual(sold["balances"]["cash"], 1045.8)
        stopped, _applied = settle.settle_book(
            self.book(),
            {"ZD": {"2026-11-11": bar(50, 51, 40, 42)}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(stopped["closedTrades"][0]["exitReason"], "stop")
        self.assertEqual(stopped["closedTrades"][0]["exitPrice"], 42.75)

    def test_gap_through_the_limit_and_the_stop_on_the_fill_bar(self):
        updated, _applied = settle.settle_book(
            self.book(),
            {"ZD": {"2026-11-11": bar(40, 41, 39, 40.50)}},
            at("2026-11-11T16:30:00-05:00"),
        )
        trade = updated["closedTrades"][0]
        self.assertEqual(updated["workingOrders"][1]["fillPrice"], 40)
        self.assertEqual(trade["entryPrice"], 40)
        self.assertEqual(trade["exitReason"], "stop")
        self.assertEqual(trade["exitPrice"], 40)
        self.assertEqual(trade["realizedPnlUsd"], 0)
        self.assertEqual(updated["balances"]["cash"], 1000)
        self.assertEqual(updated["balances"]["equity"], 1000)
        self.assertEqual(updated["openPositions"], [])

    def test_expiry_after_five_trading_sessions_and_a_last_day_fill(self):
        dates = ["2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17"]
        quiet_bars = {"ZD": {day: quiet(day) for day in dates}}
        early, applied = settle.settle_book(self.book(), quiet_bars, at("2026-11-16T16:30:00-05:00"))
        self.assertEqual(applied, dates[:4])
        self.assertTrue(settle.is_working(early["workingOrders"][-1]))
        self.assertEqual(early["balances"]["cashReserved"], 233.25)
        self.assertNotIn("expiry", types(early))
        done, applied = settle.settle_book(early, quiet_bars, at("2026-11-17T16:30:00-05:00"))
        self.assertEqual(applied, ["2026-11-17"])
        self.assertEqual(done["workingOrders"][-1]["status"], "expired")
        self.assertEqual(done["workingOrders"][-1]["reason"], "Expired unfilled. Not a fill.")
        self.assertNotIn("fillPrice", done["workingOrders"][-1])
        self.assertEqual(done["openPositions"], [])
        self.assertEqual(done["closedTrades"], [])
        expiry = [event for event in done["events"] if event["type"] == "expiry"]
        self.assertEqual([event["session"] for event in expiry], ["2026-11-17"])
        self.assertIn("Not a fill", expiry[0]["detail"])
        self.assertEqual(done["balances"]["cash"], 1000)
        self.assertEqual(done["balances"]["cashReserved"], 0)
        self.assertEqual(done["balances"]["cashAvailable"], 1000)
        self.assertEqual(done["balances"]["equity"], 1000)
        self.assertEqual(done["balances"]["openRiskUsd"], 0)
        again, applied = settle.settle_book(done, quiet_bars, at("2026-11-17T17:30:00-05:00"))
        self.assertEqual(applied, [])
        self.assertEqual(again["events"], done["events"])

        touch = {"ZD": {day: quiet(day) for day in dates}}
        touch["ZD"]["2026-11-17"] = bar(48, 49, 46.20, 47)
        filled, _applied = settle.settle_book(self.book(), touch, at("2026-11-17T16:30:00-05:00"))
        self.assertEqual(filled["workingOrders"][-1]["status"], "filled")
        self.assertEqual(filled["workingOrders"][-1]["fillPrice"], 46.65)
        self.assertNotIn("expiry", types(filled))
        self.assertEqual(filled["openPositions"][0]["filledOn"], "2026-11-17")

    def test_flat_book_catches_up_the_next_closed_session_once(self):
        dates = ["2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17"]
        quiet_bars = {"ZD": {day: quiet(day) for day in dates}}
        done, applied = settle.settle_book(self.book(), quiet_bars, at("2026-11-17T16:30:00-05:00"))
        self.assertEqual(applied, dates)
        self.assertEqual(done["workingOrders"][-1]["status"], "expired")
        self.assertEqual(settle.sessions_due(done, at("2026-11-18T16:29:00-05:00")), [])
        self.assertEqual(
            settle.sessions_due(done, at("2026-11-18T16:30:00-05:00")),
            [date(2026, 11, 18)],
        )
        # Midday on the 19th the 18th has closed and the 19th has not.
        caught, applied = settle.settle_book(done, {}, at("2026-11-19T12:02:00-05:00"))
        self.assertEqual(applied, ["2026-11-18"])
        self.assertEqual(caught["workingOrders"], done["workingOrders"])
        self.assertEqual(caught["openPositions"], [])
        self.assertEqual(caught["closedTrades"], [])
        self.assertEqual(caught["balances"]["cash"], 1000)
        self.assertEqual(caught["balances"]["cashReserved"], 0)
        self.assertEqual(caught["balances"]["cashAvailable"], 1000)
        self.assertEqual(caught["balances"]["equity"], 1000)
        self.assertEqual(caught["balances"]["marketValue"], 0)
        self.assertEqual(caught["balances"]["openRiskUsd"], 0)
        self.assertEqual(caught["balances"]["versusStartUsd"], 0)
        self.assertEqual(caught["balances"]["asOf"], "2026-11-18T16:05:00-05:00")
        self.assertEqual(caught["events"][-1]["type"], "mark")
        self.assertEqual(caught["events"][-1]["session"], "2026-11-18")
        self.assertIn("Equity $1,000.00", caught["events"][-1]["detail"])
        self.assertIn("open risk $0.00", caught["events"][-1]["detail"])
        self.assertNotIn("fill", types(caught))
        again, applied = settle.settle_book(caught, {}, at("2026-11-19T16:29:00-05:00"))
        self.assertEqual(applied, [])
        self.assertEqual(again["events"], caught["events"])
        self.assertEqual(settle.sessions_due(caught, at("2026-11-19T16:29:00-05:00")), [])
        self.assertEqual(
            settle.sessions_due(caught, at("2026-11-19T16:30:00-05:00")),
            [date(2026, 11, 19)],
        )

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(settle.dumps(done), encoding="utf-8")

            def boom(_symbols):
                raise AssertionError("a flat book must not request quotes")

            self.assertEqual(settle.settle_path(path, at("2026-11-19T12:02:00-05:00"), fetch=boom), 0)
            written = json.loads(path.read_text(encoding="utf-8"))
            marks = [event["session"] for event in written["events"] if event.get("type") == "mark"]
            self.assertEqual(marks[-1], "2026-11-18")
            self.assertEqual(marks.count("2026-11-18"), 1)
            before = path.read_bytes()
            self.assertEqual(settle.settle_path(path, at("2026-11-19T12:02:00-05:00"), fetch=boom), 0)
            self.assertEqual(path.read_bytes(), before)

    def test_fill_window_and_time_stop_come_from_the_order(self):
        book = self.book()
        book["workingOrders"][0]["fillWindowTradingDays"] = 1
        expired, _applied = settle.settle_book(
            book,
            {"ZD": {"2026-11-11": quiet("2026-11-11")}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(expired["workingOrders"][-1]["status"], "expired")
        book = self.book()
        book["workingOrders"][0]["timeStopTradingDaysAfterFill"] = 1
        stopped, _applied = settle.settle_book(
            book,
            {"ZD": {"2026-11-11": bar(48.20, 49, 46.10, 47.55)}},
            at("2026-11-11T16:30:00-05:00"),
        )
        trade = stopped["closedTrades"][0]
        self.assertEqual(trade["exitReason"], "time")
        self.assertEqual(trade["exitPrice"], 47.55)
        self.assertNotEqual(trade["exitPrice"], 49)
        self.assertEqual(trade["realizedPnlUsd"], 4.5)
        exit_event = next(event for event in stopped["events"] if event.get("type") == "exit")
        self.assertIn("not a stop and not a target", exit_event["detail"])

    def test_time_stop_on_the_eighth_session_and_a_stop_that_wins_that_day(self):
        days = [
            "2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16",
            "2026-11-17", "2026-11-18", "2026-11-19", "2026-11-20",
        ]
        bars = {"ZD": {day: bar(50, 52, 48, 51.25) for day in days}}
        bars["ZD"]["2026-11-11"] = bar(48.20, 49, 46.10, 47.55)
        updated, applied = settle.settle_book(self.book(), bars, at("2026-11-20T16:30:00-05:00"))
        self.assertEqual(applied, days)
        exits = [event for event in updated["events"] if event["type"] == "exit"]
        self.assertEqual(len(exits), 1)
        self.assertEqual(exits[0]["session"], "2026-11-20")
        self.assertEqual(exits[0]["exitReason"], "time")
        self.assertEqual(exits[0]["price"], 51.25)
        self.assertEqual(updated["closedTrades"][0]["realizedPnlUsd"], 23)
        self.assertEqual(updated["balances"]["cash"], 1023)
        self.assertEqual(updated["balances"]["equity"], 1023)
        self.assertEqual(updated["openPositions"], [])
        stopped_bars = {"ZD": dict(bars["ZD"])}
        stopped_bars["ZD"]["2026-11-20"] = bar(45, 46, 42, 43)
        stopped, _applied = settle.settle_book(self.book(), stopped_bars, at("2026-11-20T16:30:00-05:00"))
        self.assertEqual(stopped["closedTrades"][0]["exitReason"], "stop")
        self.assertEqual(stopped["closedTrades"][0]["exitPrice"], 42.75)
        self.assertNotEqual(stopped["closedTrades"][0]["exitReason"], "time")

    def test_thanksgiving_does_not_count_toward_the_fill_window(self):
        book = self.book()
        book["workingOrders"][0]["firstEligibleSession"] = "2026-11-23"
        dates = ["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-27", "2026-11-30"]
        bars = {"ZD": {day: quiet(day) for day in dates}}
        early, applied = settle.settle_book(book, bars, at("2026-11-27T16:30:00-05:00"))
        self.assertEqual(applied, dates[:4])
        self.assertNotIn("2026-11-26", applied)
        self.assertTrue(settle.is_working(early["workingOrders"][-1]))
        done, applied = settle.settle_book(early, bars, at("2026-11-30T16:30:00-05:00"))
        self.assertEqual(applied, ["2026-11-30"])
        self.assertEqual(done["workingOrders"][-1]["status"], "expired")
        self.assertEqual(done["workingOrders"][-1]["expiredOn"], "2026-11-30")

    def test_rerun_does_not_post_a_second_fill_or_mark(self):
        bars = {"ZD": {"2026-11-11": bar(48.20, 49, 46.10, 47.55)}}
        now = at("2026-11-11T16:30:00-05:00")
        once, applied = settle.settle_book(self.book(), bars, now)
        self.assertEqual(applied, ["2026-11-11"])
        twice, applied = settle.settle_book(once, bars, at("2026-11-11T17:30:00-05:00"))
        self.assertEqual(applied, [])
        self.assertEqual(twice["events"], once["events"])
        self.assertEqual(twice["workingOrders"], once["workingOrders"])
        self.assertEqual(twice["openPositions"], once["openPositions"])
        morning, applied = settle.settle_book(once, bars, at("2026-11-12T07:44:00-05:00"))
        self.assertEqual(applied, [])
        self.assertEqual(len([event for event in morning["events"] if event["type"] == "fill"]), 1)
        self.assertEqual(len([event for event in morning["events"] if event["type"] == "mark"]), 1)

    def test_quote_failure_and_a_bad_bar_do_not_write(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(settle.dumps(self.book()), encoding="utf-8")
            before = path.read_bytes()
            real_fetch = settle.fetch_yahoo

            def boom(_symbols):
                raise settle.SettlementError("quote source failed (HTTP 503)")

            with self.assertRaises(settle.SettlementError):
                settle.settle_path(path, at("2026-11-11T16:30:00-05:00"), fetch=boom)
            self.assertEqual(path.read_bytes(), before)

            def missing(_symbols):
                return {"ZD": {}}

            with self.assertRaises(settle.SettlementError):
                settle.settle_path(path, at("2026-11-11T16:30:00-05:00"), fetch=missing)
            self.assertEqual(path.read_bytes(), before)

            def crossed(_symbols):
                return {"ZD": {"2026-11-11": bar(10, 9, 8, 9)}}

            with self.assertRaises(settle.SettlementError):
                settle.settle_path(path, at("2026-11-11T16:30:00-05:00"), fetch=crossed)
            self.assertEqual(path.read_bytes(), before)
            settle.fetch_yahoo = boom
            try:
                self.assertEqual(settle.main(["--ledger", str(path), "--now", "2026-11-11T16:30:00-05:00"]), 1)
            finally:
                settle.fetch_yahoo = real_fetch
            marked = json.loads(path.read_text(encoding="utf-8"))
            original = json.loads(before.decode("utf-8"))
            self.assertTrue(marked.get("stale"))
            self.assertEqual(
                [{key: value for key, value in order.items() if key not in {"stale", "staleReason", "staleAt"}}
                 for order in marked.get("workingOrders") or []],
                original.get("workingOrders"),
            )
            self.assertEqual(marked.get("events"), original.get("events"))
            self.assertEqual(marked.get("balances"), original.get("balances"))

    def test_main_before_the_close_leaves_the_copy_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(PRODUCTION_TEXT, encoding="utf-8")
            before = path.read_bytes()
            code = settle.main(["--ledger", str(path), "--now", "2026-11-11T07:44:00-05:00"])
            self.assertEqual(code, 0)
            self.assertEqual(path.read_bytes(), before)

    def test_stretch_goal_is_pending_until_the_first_fill(self):
        book = json.loads(PRODUCTION_TEXT)
        goal = book["goal"]
        self.assertEqual(goal["status"], "pending")
        self.assertIsNone(goal["startDate"])
        self.assertIsNone(goal["targetDate"])
        self.assertIsNone(goal["baselineEquity"])
        self.assertIsNone(goal["startEquity"])
        self.assertEqual(goal["target"], 1000000)
        self.assertTrue(settle.goal_is_pending(goal))
        history = book["goalHistory"]
        self.assertEqual(len(history), 2)
        prior = history[0]
        self.assertEqual(prior["startDate"], "2026-11-12")
        self.assertEqual(prior["targetDate"], "2026-12-11")
        self.assertEqual(prior["status"], "ended")
        self.assertEqual(prior["endedOn"], "2026-11-19")
        self.assertEqual(prior["endingEquity"], 1000)
        self.assertEqual(prior["closedTrades"], 0)
        reset = history[1]
        self.assertEqual(reset["startDate"], "2026-11-19")
        self.assertEqual(reset["targetDate"], "2026-12-18")
        self.assertEqual(reset["baselineEquity"], 1000)
        self.assertEqual(reset["target"], 1000000)
        self.assertEqual(reset["status"], "ended")
        self.assertEqual(reset["endedOn"], "2026-12-03")
        self.assertEqual(reset["reason"], "reset: clock starts at first trade")
        self.assertEqual(reset["endingEquity"], 1000)
        self.assertEqual(reset["outcome"], "flat")
        self.assertEqual(reset["closedTrades"], 0)
        resets = [event for event in book["events"] if event.get("type") == "stretch_goal_reset"]
        self.assertEqual(len(resets), 1)
        self.assertEqual(resets[0]["reason"], "reset: clock starts at first trade")
        self.assertEqual(resets[0]["endingEquity"], 1000)
        self.assertIn("not a daily mark", resets[0]["detail"])
        # The dated run's session math stays available for a started clock. It is not the active goal.
        dated = {
            "startDate": "2026-11-19",
            "baselineEquity": 1000,
            "target": 1000000,
            "targetDate": "2026-12-18",
        }
        sessions = settle.stretch_sessions(dated)
        self.assertEqual(len(sessions), 20)
        self.assertEqual(sessions[0], date(2026, 11, 20))
        self.assertEqual(sessions[-1], date(2026, 12, 18))
        self.assertNotIn(date(2026, 11, 26), sessions)
        self.assertIn(date(2026, 11, 27), sessions)
        ratio = (dated["target"] / dated["baselineEquity"]) ** (1 / len(sessions))
        self.assertAlmostEqual(ratio, 1000 ** (1 / 20), places=10)
        original = self.book()
        updated, applied = settle.settle_book(
            original,
            {"ZD": {"2026-11-11": bar(50.10, 51.40, 46.66, 49.80)}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertEqual(updated["goal"], original["goal"])
        self.assertEqual(updated["goal"]["status"], "pending")
        self.assertIsNone(updated["goal"]["startDate"])
        self.assertEqual(updated["goalHistory"], original["goalHistory"])
        self.assertNotIn("stretch_goal_started", types(updated))

    def test_first_fill_starts_the_stretch_clock_and_a_later_fill_does_not(self):
        opened = self.filled()
        goal = opened["goal"]
        self.assertEqual(goal["status"], "active")
        self.assertEqual(goal["startDate"], "2026-11-11")
        self.assertEqual(goal["startEquity"], 1000)
        self.assertEqual(goal["baselineEquity"], 1000)
        self.assertEqual(goal["target"], 1000000)
        deadline = settle.stretch_deadline(date(2026, 11, 11))
        self.assertEqual(goal["targetDate"], deadline.isoformat())
        self.assertEqual(len(settle.stretch_sessions(goal)), 20)
        started = [event for event in opened["events"] if event.get("type") == "stretch_goal_started"]
        self.assertEqual(len(started), 1)
        self.assertEqual(started[0]["session"], "2026-11-11")
        self.assertEqual(started[0]["startEquity"], 1000)
        self.assertIn("not a daily mark", started[0]["detail"])
        # The same position is already open. The next session must not move the clock.
        moved, _applied = settle.settle_book(
            opened,
            {"ZD": {"2026-11-12": bar(47, 48, 46.8, 47.4)}},
            at("2026-11-12T16:30:00-05:00"),
        )
        self.assertEqual(moved["goal"]["startDate"], "2026-11-11")
        self.assertEqual(moved["goal"]["targetDate"], goal["targetDate"])
        self.assertEqual(moved["goal"]["startEquity"], 1000)
        self.assertEqual(
            len([event for event in moved["events"] if event.get("type") == "stretch_goal_started"]),
            1,
        )
        # An expiry is not a fill, so a pending book stays pending.
        expired, applied = settle.settle_book(
            self.book(),
            {"ZD": {day: bar(50, 51, 47, 49) for day in (
                "2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17",
            )}},
            at("2026-11-17T16:30:00-05:00"),
        )
        self.assertEqual(applied[-1], "2026-11-17")
        self.assertEqual(expired["goal"]["status"], "pending")
        self.assertIsNone(expired["goal"]["startDate"])
        self.assertNotIn("stretch_goal_started", types(expired))

    def test_close_writes_exit_time_result_balance_reason_and_book_percent(self):
        opened = self.filled()
        self.assertEqual(opened["openPositions"][0]["entryAt"], "2026-11-11T16:05:00-05:00")
        self.assertEqual(opened["openPositions"][0]["bookPctAtEntry"], 23.33)
        self.assertEqual(opened["workingOrders"][-1]["bookPctAtEntry"], 23.33)
        updated, applied = settle.settle_book(
            opened,
            {"ZD": {"2026-11-12": bar(45, 45.50, 42, 43)}},
            at("2026-11-12T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-12"])
        trade = updated["closedTrades"][0]
        self.assertEqual(trade["entryAt"], "2026-11-11T16:05:00-05:00")
        self.assertEqual(trade["exitAt"], "2026-11-12T16:05:00-05:00")
        self.assertEqual(trade["realizedPnlUsd"], -19.5)
        self.assertEqual(trade["realizedPnlPct"], -8.36)
        self.assertEqual(trade["equityAfter"], 980.5)
        self.assertEqual(trade["cashAfter"], 980.5)
        self.assertEqual(trade["bookPctAtEntry"], 23.33)
        self.assertEqual(trade["riskPctAtLimit"], 1.95)
        self.assertEqual(trade["riskUsdAtLimit"], 19.5)
        self.assertEqual(trade["reason"], "Stop. The session low was at or below the stop.")
        self.assertEqual(trade["exitReason"], "stop")
        targeted, _applied = settle.settle_book(
            opened,
            {"ZD": {"2026-11-12": bar(54, 56.20, 53, 55.90)}},
            at("2026-11-12T16:30:00-05:00"),
        )
        self.assertEqual(targeted["closedTrades"][0]["reason"], "Target. The session high reached the target.")
        self.assertEqual(targeted["closedTrades"][0]["equityAfter"], 1045.8)
        self.assertEqual(targeted["closedTrades"][0]["exitAt"], "2026-11-12T16:05:00-05:00")
        self.assertEqual(
            settle.exit_reason_line("target", True),
            "Target. The close reached the target after the limit filled below the open.",
        )
        self.assertEqual(
            settle.exit_reason_line("time", False),
            "Time stop. Still open when the time stop came due, so the exit is the close.",
        )
        self.assertEqual(updated["goal"], opened["goal"])

    def test_new_paper_orders_risk_half_a_percent_and_the_zd_order_stays(self):
        book = json.loads(PRODUCTION_TEXT)
        order = book["workingOrders"][0]
        self.assertEqual(order["shares"], 5)
        self.assertEqual(order["riskUsdAtLimit"], 19.5)
        self.assertEqual(order["riskPctAtLimit"], 1.95)
        self.assertEqual(order["limitPrice"], 46.65)
        minimum, maximum = settle.paper_risk_band(book["rules"])
        self.assertEqual(minimum, Decimal("0.5"))
        self.assertEqual(maximum, Decimal("0.5"))
        prior_min, prior_max = settle.paper_risk_band(book["rules"], session="2026-12-10")
        self.assertEqual(prior_min, 25)
        self.assertEqual(prior_max, 50)
        opened_min, opened_max = settle.paper_risk_band(book["rules"], session="2026-12-11")
        self.assertEqual(opened_min, Decimal("0.5"))
        self.assertEqual(opened_max, Decimal("0.5"))
        self.assertEqual(settle.swing_strength(36), 0)
        self.assertEqual(settle.swing_strength(100), 1)
        self.assertEqual(settle.swing_strength(None), 0)

        # floor(0.005 * 10000 / 10) = 5. Strength does not change a fixed fraction.
        sized = settle.size_paper_order(10000, 10000, 20, 10, strength=0)
        self.assertEqual(sized["riskTargetPct"], 0.5)
        self.assertEqual(sized["shares"], 5)
        self.assertEqual(sized["riskUsd"], 50)
        self.assertEqual(sized["riskPct"], 0.5)
        self.assertEqual(sized["bookPct"], 1)
        self.assertEqual(sized["notional"], 100)
        self.assertFalse(sized["cappedByCash"])
        self.assertFalse(sized["cappedByBook"])
        self.assertIn("0.50%", sized["reason"])
        strong = settle.size_paper_order(10000, 10000, 20, 10, strength=1)
        self.assertEqual(strong["shares"], sized["shares"])
        self.assertEqual(strong["riskTargetPct"], 0.5)

        # Same inputs on the prior schedule still use the ledger's old band.
        prior = settle.size_paper_order(10000, 10000, 20, 10, strength=0, session="2026-12-10")
        self.assertEqual(prior["shares"], 250)
        self.assertEqual(prior["riskTargetPct"], 25)
        self.assertEqual(prior["riskPct"], 25)

        # Cash cap binds: risk wants 5 shares ($100); $80 cash buys 4.
        cash_capped = settle.size_paper_order(10000, 80, 20, 10, strength=0)
        self.assertEqual(cash_capped["shares"], 4)
        self.assertEqual(cash_capped["notional"], 80)
        self.assertEqual(cash_capped["riskUsd"], 40)
        self.assertTrue(cash_capped["cappedByCash"])
        self.assertLessEqual(cash_capped["notional"], 80)

        # No leverage. Cash above equity cannot buy past 100% of the book.
        no_leverage = settle.size_paper_order(1000, 5000, 10, 9.99, strength=1)
        self.assertEqual(no_leverage["shares"], 100)
        self.assertEqual(no_leverage["notional"], 1000)
        self.assertTrue(no_leverage["cappedByBook"])
        self.assertLessEqual(no_leverage["notional"], 1000)
        self.assertLessEqual(no_leverage["notional"], 5000)
        self.assertIn("No margin", no_leverage["reason"])

        # The percent is the ledger field. 1% on the same prices is 10 shares, not 5.
        one_pct = {
            "minRiskPerTradePct": 1,
            "maxRiskPerTradePct": 1,
            "riskPerTradePct": 1,
        }
        read = settle.size_paper_order(10000, 10000, 20, 10, rules=one_pct)
        self.assertEqual(read["shares"], 10)
        self.assertEqual(read["riskTargetPct"], 1)

        zero_risk = settle.size_paper_order(1000, 1000, 200, 100)
        self.assertEqual(zero_risk["shares"], 0)
        self.assertIn("risk budget", zero_risk["reason"])
        zero_cash = settle.size_paper_order(100000, 0, 20, 10)
        self.assertEqual(zero_cash["shares"], 0)
        self.assertTrue(zero_cash["cappedByCash"])
        self.assertIn("available cash", zero_cash["reason"])
        self.assertEqual(settle.size_paper_order(1000, 1000, 40, 40)["shares"], 0)

        updated, _applied = settle.settle_book(
            self.book(),
            {"ZD": {"2026-11-11": bar(48.20, 49, 46.10, 47.55)}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(updated["workingOrders"][0]["shares"], 5)
        self.assertEqual(updated["workingOrders"][0]["riskPctAtLimit"], 1.95)
        self.assertEqual(updated["workingOrders"][0]["riskUsdAtLimit"], 19.5)
        self.assertEqual(updated["openPositions"][0]["shares"], 5)
        self.assertEqual(updated["openPositions"][0]["riskPctAtLimit"], 1.95)
        self.assertEqual(updated["rules"]["minRiskPerTradePct"], 0.5)
        self.assertEqual(updated["rules"]["maxRiskPerTradePct"], 0.5)
        self.assertEqual(updated["rules"]["riskPerTradePct"], 0.5)

    def iso_day(self, value, label):
        self.assertIsInstance(value, str, label + " must be a YYYY-MM-DD string")
        self.assertRegex(value, r"\A" + DAY + r"\Z", label + " must be YYYY-MM-DD")
        try:
            return date.fromisoformat(value)
        except ValueError:
            self.fail(label + " must be a real calendar date")

    def assert_daily_marks(self, book):
        events = book.get("events") or []
        marks = [event for event in events if isinstance(event, dict) and event.get("type") == "mark"]
        self.assertGreaterEqual(len(marks), 1, "marks exist")
        today = datetime.now(EASTERN).date()
        dates = []
        last = None
        for event in marks:
            day = self.iso_day(event.get("session"), "mark session")
            self.assertLess(day.weekday(), 5, "mark date is not a weekday")
            self.assertLessEqual(day, today, "mark date is after today")
            if dates:
                self.assertGreater(day, dates[-1], "mark dates must be strictly ascending and unique")
            dates.append(day)
            self.assertIsInstance(event.get("at"), str, "mark at must be a timestamp")
            self.assertEqual(event["at"], settle.session_stamp(day), "mark at must be the session stamp")
            self.assertEqual(event.get("type"), "mark")
            self.assertIsInstance(event.get("detail"), str, "mark detail must be a string")
            parsed = MARK_DETAIL.fullmatch(event["detail"])
            self.assertIsNotNone(
                parsed,
                "mark detail is missing equity, cash, or the other mark fields: " + event["detail"],
            )
            self.assertEqual(parsed.group("day"), day.isoformat(), "mark detail date")
            amounts = {name: dollars(parsed.group(name)) for name in (
                "equity", "cash", "reserved", "available", "market", "risk", "versus",
            )}
            amounts["progress"] = Decimal(parsed.group("progress"))
            for name in NON_NEGATIVE:
                self.assertGreaterEqual(amounts[name], 0, name + " must be numeric and non-negative")
            self.assertEqual(amounts["equity"], amounts["cash"] + amounts["market"], "equity")
            self.assertEqual(amounts["cash"], amounts["reserved"] + amounts["available"], "cash")
            account = book.get("account") if isinstance(book.get("account"), dict) else {}
            starting = account.get("startingCash")
            if isinstance(starting, (int, float)) and not isinstance(starting, bool):
                self.assertEqual(
                    amounts["versus"],
                    amounts["equity"] - Decimal(str(starting)),
                    "versus start",
                )
            last = amounts
        raw_start = book_start_text(book)
        if raw_start is not None:
            start = self.iso_day(raw_start, "book start")
            self.assertGreaterEqual(dates[0], start, "first mark is before the book start")
        balances = book.get("balances")
        self.assertIsInstance(balances, dict)
        snapshot = {
            "equity": "equity",
            "cash": "cash",
            "cashReserved": "reserved",
            "cashAvailable": "available",
            "marketValue": "market",
            "openRiskUsd": "risk",
            "versusStartUsd": "versus",
            "goalProgressPct": "progress",
        }
        for key, name in snapshot.items():
            value = balances.get(key)
            self.assertIsInstance(value, (int, float), key)
            self.assertNotIsInstance(value, bool, key)
            if name in NON_NEGATIVE:
                self.assertGreaterEqual(value, 0, key)
            self.assertEqual(as_money(value), as_money(last[name]), key)
        self.assertEqual(balances.get("asOf"), marks[-1]["at"])
        self.assertIsInstance(balances.get("markSource"), str)
        self.assertTrue(balances["markSource"].strip())

    def book_marked(self, days, detail_edit=None):
        book = json.loads(PRODUCTION_TEXT)
        source = next(event for event in book["events"] if event.get("type") == "mark")
        marks = []
        for day in days:
            copy = json.loads(json.dumps(source))
            text = day if isinstance(day, str) else day.isoformat()
            copy["detail"] = copy["detail"].replace(copy["session"], text, 1)
            if detail_edit is not None:
                copy["detail"] = detail_edit(copy["detail"])
            copy["session"] = text
            if re.fullmatch(DAY, text):
                try:
                    copy["at"] = settle.session_stamp(date.fromisoformat(text))
                except ValueError:
                    pass
            marks.append(copy)
        book["events"] = [event for event in book["events"] if event.get("type") != "mark"] + marks
        return book

    def assert_marks_fail(self, days, message, detail_edit=None):
        with self.assertRaisesRegex(AssertionError, message):
            self.assert_daily_marks(self.book_marked(days, detail_edit))

    def test_daily_mark_rules_reject_a_bad_session(self):
        saturday = date(2026, 11, 7)
        self.assertEqual(saturday.weekday(), 5)
        self.assert_marks_fail([saturday], "weekday")
        future = datetime.now(EASTERN).date() + timedelta(days=1)
        while future.weekday() >= 5:
            future += timedelta(days=1)
        self.assert_marks_fail([future], "after today")
        opened = date.fromisoformat(json.loads(PRODUCTION_TEXT)["account"]["openedOn"])
        early = opened - timedelta(days=1)
        while early.weekday() >= 5:
            early -= timedelta(days=1)
        self.assertLess(early, opened)
        self.assertLessEqual(early, datetime.now(EASTERN).date())
        self.assert_marks_fail([early], "book start")
        self.assert_marks_fail([date(2026, 11, 11), date(2026, 11, 11)], "strictly ascending and unique")
        self.assert_marks_fail([date(2026, 11, 12), date(2026, 11, 11)], "strictly ascending and unique")
        self.assert_marks_fail(["2026-02-31"], "real calendar date")
        self.assert_marks_fail(["2026/11/11"], "YYYY-MM-DD")
        self.assert_marks_fail(
            [date(2026, 11, 11)],
            "non-negative",
            lambda detail: detail.replace("Equity $1,000.00", "Equity -$1.00", 1),
        )
        book = json.loads(PRODUCTION_TEXT)
        book["events"] = [event for event in book["events"] if event.get("type") != "mark"]
        with self.assertRaisesRegex(AssertionError, "marks exist"):
            self.assert_daily_marks(book)

    def test_production_ledger_zd_order_is_expired_once(self):
        self.assertEqual(LEDGER.read_text(encoding="utf-8"), PRODUCTION_TEXT)
        book = json.loads(PRODUCTION_TEXT)
        orders = [order for order in book["workingOrders"] if isinstance(order, dict)]
        self.assertEqual(len(orders), 1)
        order = orders[0]
        self.assertEqual(order["id"], "paper-2026-11-10-ZD")
        self.assertEqual(order["status"], "expired")
        self.assertEqual(order["symbol"], "ZD")
        self.assertEqual(order["limitPrice"], 46.65)
        self.assertEqual(order["shares"], 5)
        self.assertEqual(order["firstEligibleSession"], "2026-11-11")
        self.assertEqual(order["expiredOn"], "2026-11-17")
        self.assertNotIn("fillPrice", order)
        self.assertEqual(
            [item for item in orders if str(item.get("status") or "").lower() == "working"],
            [],
        )
        self.assertEqual(book["openPositions"], [])
        self.assertEqual(book["closedTrades"], [])
        self.assertEqual(book["balances"]["cash"], 1000)
        self.assertEqual(book["balances"]["cashReserved"], 0)
        self.assertEqual(book["balances"]["openRiskUsd"], 0)
        # Later sessions append marks. The reset stays in the book, and it is not the last event once a session mark follows it.
        event_types = types(book)
        self.assertEqual(event_types[:2], ["account_opened", "order_placed"])
        self.assertGreaterEqual(len(event_types), 3)
        self.assertIn("stretch_goal_restarted", event_types)
        self.assertIn("stretch_goal_reset", event_types)
        reset_at = event_types.index("stretch_goal_reset")
        self.assertEqual(set(event_types[2:reset_at]), {"mark", "expiry", "stretch_goal_restarted"})
        self.assertTrue(all(kind == "mark" for kind in event_types[reset_at + 1:]))
        self.assertIn(event_types[-1], ("mark", "stretch_goal_reset"))
        self.assertNotIn("fill", event_types)
        marks = [event["session"] for event in book["events"] if event.get("type") == "mark"]
        self.assertIn("2026-11-17", marks)
        self.assertIn("2026-11-18", marks)
        nov18 = next(event for event in book["events"] if event.get("session") == "2026-11-18")
        self.assertEqual(nov18["type"], "mark")
        self.assertIn("Equity $1,000.00", nov18["detail"])
        self.assertIn("open risk $0.00", nov18["detail"])
        self.assert_daily_marks(book)
        self.assertEqual(settle.dumps(book), PRODUCTION_TEXT)

    def filled(self):
        book, applied = settle.settle_book(
            self.book(),
            {"ZD": {"2026-11-11": bar(48.20, 49, 46.10, 47.55)}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertEqual(book["openPositions"][0]["entryPrice"], 46.65)
        return book




# ---- 0.05% per side swing costs (measurement only). Worked example (also asserted below): buy 20 shares of XYZ, limit 46.65, stop
# 42.75, target 55.81. A session opens 48.20 and trades down to 46.10, so the
# limit fills at min(open, limit) = 46.65. Notional $933.00, entry cost 0.05% =
# $0.47 (46.65 cents rounded half up). Next session the high reaches 56.40 and
# the target exits at max(open, target) = 55.81. Proceeds $1,116.20, exit cost
# $0.56. Gross P&L $183.20, costs $1.03, net $182.17. The gates, the fill rule,
# the exit rule and the share count are the same as with no costs.
# 
def complete_sp500_list(*extra):
    """A validated membership list so a fixture name can stay on the large-cap path."""
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    names = [letters[i // 26] + letters[i % 26] for i in range(490)]
    for symbol in ("AAPL", "MSFT", "BRK-B", *extra):
        if symbol not in names:
            names.append(symbol)
    return names


def write_sp500_test_cache(*extra, path=None):
    """Write a fresh validated cache. Book lists are not membership."""
    cache = Path(path or os.environ["SP500_CACHE_PATH"])
    payload = {
        "fetchedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "wikipedia",
        "symbols": complete_sp500_list(*extra),
    }
    cache.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    settle.spread_cost.reset_sp500_cache()
    return cache


write_sp500_test_cache("XYZ", "ZD", "ABC")


def cost_book(shares=20, first="2026-12-14", cash=1000):
    write_sp500_test_cache("XYZ", "ZD", "ABC")
    return {
        "account": {"startingCash": 1000, "openedOn": "2026-12-09", "goalEquity": 1000000},
        "rules": {"fillWindowTradingDays": 5, "timeStopTradingDays": 8},
        "balances": {"cash": cash},
        "sp500Symbols": complete_sp500_list("XYZ"),
        "workingOrders": [{
            "id": "paper-test-XYZ", "status": "working", "side": "buy", "symbol": "XYZ", "name": "XYZ Corp",
            "orderType": "limit", "limitPrice": 46.65, "stop": 42.75, "target": 55.81, "shares": shares,
            "reservedCash": round(shares * 46.65, 2), "riskUsdAtLimit": round(shares * 3.9, 2),
            "firstEligibleSession": first, "fillWindowTradingDays": 5, "timeStopTradingDaysAfterFill": 8,
        }],
        "openPositions": [],
        "closedTrades": [],
        "events": [{"at": "2026-12-10T16:05:00-05:00", "session": "2026-12-10", "type": "mark", "detail": "Marked 2026-12-10."}],
    }


def run_cost_sessions(book, sessions):
    out = copy.deepcopy(book)
    for day, quote in sessions:
        out, _ = settle.settle_book(out, {"XYZ": {day: quote}}, at(day + "T16:30:00-05:00"))
    return out


class SwingCostsTest(unittest.TestCase):
    def test_worked_example_net_of_costs(self):
        book = run_cost_sessions(cost_book(), [("2026-12-14", bar(48.20, 49, 46.10, 47.55)), ("2026-12-15", bar(52, 56.40, 51.5, 55.9))])
        trade = book["closedTrades"][0]
        self.assertEqual(trade["entryPrice"], 46.65)       # raw price, gates untouched
        self.assertEqual(trade["exitPrice"], 55.81)
        self.assertEqual(trade["shares"], 20)
        self.assertEqual(trade["grossPnlUsd"], 183.2)
        self.assertEqual(trade["costUsd"], 1.03)            # 0.47 in, 0.56 out
        self.assertEqual(trade["realizedPnlUsd"], 182.17)
        self.assertEqual(trade["costPerSidePct"], 0.05)
        self.assertEqual(book["balances"]["cash"], 1182.17)
        self.assertEqual(book["balances"]["equity"], 1182.17)

    def test_cost_is_cash_so_a_cheap_stock_is_not_rounded_to_zero(self):
        self.assertEqual(settle.leg_cost_cents(10000, settle.Decimal("0.0005")), 5)    # $100 notional -> $0.05
        self.assertEqual(settle.leg_cost_cents(600, settle.Decimal("0.0005")), 0)      # $6 notional is under half a cent
        self.assertEqual(settle.leg_cost_cents(60000, settle.Decimal("0.0005")), 30)   # $600 -> $0.30

    def test_fill_and_open_mark_carry_the_entry_cost(self):
        book = run_cost_sessions(cost_book(), [("2026-12-14", bar(48.20, 49, 46.10, 47.55))])
        pos = book["openPositions"][0]
        self.assertEqual(pos["entryPrice"], 46.65)
        self.assertEqual(pos["entryCostUsd"], 0.47)
        self.assertEqual(book["balances"]["cash"], round(1000 - 933.00 - 0.47, 2))
        self.assertEqual(pos["unrealizedPnlUsd"], round((47.55 - 46.65) * 20 - 0.47, 2))
        self.assertEqual(book["balances"]["equity"], round(1000 - 0.47 + (47.55 - 46.65) * 20, 2))

    def test_stop_and_time_stop_also_pay_the_exit_cost(self):
        book = run_cost_sessions(cost_book(), [("2026-12-14", bar(48.20, 49, 46.10, 47.55)), ("2026-12-15", bar(46, 46.5, 42, 43))])
        trade = book["closedTrades"][0]
        self.assertEqual(trade["exitReason"], "stop")
        self.assertEqual(trade["exitPrice"], 42.75)  # min(open 46, stop 42.75); raw price
        gross = (42.75 - 46.65) * 20
        self.assertEqual(trade["grossPnlUsd"], round(gross, 2))
        self.assertEqual(trade["costUsd"], round(0.47 + 0.43, 2))   # 855.00 * 0.0005 = 0.4275 -> 0.43
        self.assertEqual(trade["realizedPnlUsd"], round(gross - 0.90, 2))

    def test_sessions_before_the_effective_date_pay_nothing(self):
        book = cost_book(first="2026-12-11")
        book["events"][0].update(session="2026-12-09", at="2026-12-09T16:05:00-05:00")
        book = run_cost_sessions(book, [("2026-12-11", bar(48.20, 49, 46.10, 47.55))])
        pos = book["openPositions"][0]
        self.assertNotIn("entryCostUsd", pos)
        self.assertEqual(book["balances"]["cash"], 67.0)  # 1000 - 933.00, no cost

    def test_cost_can_never_push_cash_negative_it_trims_the_fill(self):
        # 21 shares x 46.65 = 979.65 fits 1000 cash but with cost 0.49 still fits; use a tight cash balance.
        book = cost_book(shares=21, cash=980)
        book = run_cost_sessions(book, [("2026-12-14", bar(48.20, 49, 46.10, 47.55))])
        pos = book["openPositions"][0]
        self.assertEqual(pos["shares"], 20)
        self.assertGreaterEqual(book["balances"]["cash"], 0)
        partial = [o for o in book["workingOrders"] if o.get("status") == "partial"][0]
        self.assertEqual(partial["costTrimmedFromShares"], 21)
        self.assertEqual(partial["filledQty"], 20)
        self.assertEqual(partial["remainingQty"], 1)
        latest = settle.latest_orders(book)[0]
        self.assertEqual(latest["status"], "working")
        self.assertEqual(latest["shares"], 1)
        self.assertTrue(settle.is_working(latest))

    def test_fills_that_fit_are_not_trimmed(self):
        book = run_cost_sessions(cost_book(shares=21, cash=1000), [("2026-12-14", bar(48.20, 49, 46.10, 47.55))])
        self.assertEqual(book["openPositions"][0]["shares"], 21)

    def test_rules_can_override_the_rate(self):
        book = cost_book(); book["rules"]["slippagePerSidePct"] = 0.10
        book = run_cost_sessions(book, [("2026-12-14", bar(48.20, 49, 46.10, 47.55))])
        self.assertEqual(book["openPositions"][0]["entryCostUsd"], 0.93)  # 933.00 * 0.001


KEY = "TESTALPACAKEY000111222"
SECRET = "TESTALPACASECRET333444555"
SETTLE_NOW = at("2026-11-11T16:30:00-05:00")
SETTLE_DAY = date(2026, 11, 11)


class Response:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class Opener:
    def __init__(self, handler):
        self.handler = handler
        self.urls = []

    def open(self, request, timeout=30):
        self.urls.append(request.full_url)
        result = self.handler(request, len(self.urls))
        if isinstance(result, Exception):
            raise result
        return Response(result)


def http_error(request, code, reason="missing"):
    return urllib.error.HTTPError(request.full_url, code, reason, None, None)


def yahoo_chart_bytes(day, opened, high, low, close):
    stamp = int(datetime(day.year, day.month, day.day, 9, 30, tzinfo=EASTERN).timestamp())
    payload = {
        "chart": {
            "result": [{
                "meta": {"currency": "USD"},
                "timestamp": [stamp],
                "indicators": {"quote": [{
                    "open": [opened],
                    "high": [high],
                    "low": [low],
                    "close": [close],
                }]},
            }]
        }
    }
    return json.dumps(payload).encode()


def alpaca_sip_bytes(symbol, day, opened, high, low, close):
    stamp = datetime(day.year, day.month, day.day, 5, 0, tzinfo=ZoneInfo("UTC")).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    payload = {
        "bars": {
            symbol: [{
                "t": stamp,
                "o": opened,
                "h": high,
                "l": low,
                "c": close,
                "v": 1_000_000,
            }]
        },
        "next_page_token": None,
    }
    return json.dumps(payload).encode()


class SettlementSourceFallbackTest(unittest.TestCase):
    def setUp(self):
        import alpaca_data
        import daily_bar_fill

        self._saved = {
            name: os.environ.get(name)
            for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")
        }
        os.environ["ALPACA_API_KEY_ID"] = KEY
        os.environ["ALPACA_API_SECRET_KEY"] = SECRET
        alpaca_data.reset()
        daily_bar_fill.reset_fill_state()
        settle.LAST_SOURCES = {}

    def tearDown(self):
        import alpaca_data
        import daily_bar_fill

        for name, value in self._saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        alpaca_data.reset()
        daily_bar_fill.reset_fill_state()
        settle.LAST_SOURCES = {}

    def fetch_with(self, opener):
        def fetch(symbols):
            return settle.fetch_yahoo(
                symbols,
                now=SETTLE_NOW,
                due=[SETTLE_DAY],
                opener=opener,
                alpaca_opener=opener,
                pause=lambda _seconds: None,
            )

        return fetch

    def test_yahoo_ok_uses_yahoo(self):
        yahoo = yahoo_chart_bytes(SETTLE_DAY, 48.20, 49.00, 46.10, 47.55)

        def handler(request, _n):
            if "data.alpaca.markets" in request.full_url:
                raise AssertionError("Yahoo succeeded, so Alpaca must not be called")
            if "finance.yahoo.com" in request.full_url:
                return yahoo
            raise AssertionError(request.full_url)

        opener = Opener(handler)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(settle.dumps(load_book()), encoding="utf-8")
            buf = StringIO()
            with redirect_stdout(buf):
                code = settle.settle_path(path, SETTLE_NOW, fetch=self.fetch_with(opener))
            self.assertEqual(code, 0)
            written = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(written["workingOrders"][-1]["status"], "filled")
            self.assertEqual(written["workingOrders"][-1]["fillPrice"], 46.65)
            self.assertEqual(written["openPositions"][0]["mark"], 47.55)
            self.assertEqual(settle.LAST_SOURCES.get("ZD"), "yahoo")
            output = buf.getvalue()
            self.assertIn("settlement source ZD yahoo", output)
            self.assertNotIn("alpaca_sip_fallback", output)
            self.assertNotIn(KEY, output)
            self.assertNotIn(SECRET, output)
            self.assertTrue(any("finance.yahoo.com" in url for url in opener.urls))
            self.assertFalse(any("data.alpaca.markets" in url for url in opener.urls))
            self.assertFalse(any("paper-api.alpaca.markets" in url for url in opener.urls))

    def test_yahoo_missing_uses_alpaca(self):
        alpaca = alpaca_sip_bytes("ZD", SETTLE_DAY, 48.20, 49.00, 46.10, 47.80)

        def handler(request, _n):
            if "finance.yahoo.com" in request.full_url:
                return http_error(request, 404)
            if "data.alpaca.markets" in request.full_url:
                self.assertIn("feed=sip", request.full_url)
                return alpaca
            raise AssertionError(request.full_url)

        opener = Opener(handler)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(settle.dumps(load_book()), encoding="utf-8")
            buf = StringIO()
            with redirect_stdout(buf):
                code = settle.settle_path(path, SETTLE_NOW, fetch=self.fetch_with(opener))
            self.assertEqual(code, 0)
            written = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(written["workingOrders"][-1]["status"], "filled")
            self.assertEqual(written["workingOrders"][-1]["fillPrice"], 46.65)
            self.assertEqual(written["openPositions"][0]["mark"], 47.80)
            self.assertEqual(settle.LAST_SOURCES.get("ZD"), "alpaca_sip_fallback")
            self.assertIn("Alpaca SIP", written["balances"]["markSource"])
            output = buf.getvalue()
            self.assertIn("settlement source ZD alpaca_sip_fallback", output)
            self.assertNotIn(KEY, output)
            self.assertNotIn(SECRET, output)
            self.assertTrue(any("finance.yahoo.com" in url for url in opener.urls))
            self.assertTrue(any("data.alpaca.markets" in url for url in opener.urls))
            self.assertFalse(any("paper-api.alpaca.markets" in url for url in opener.urls))
            self.assertFalse(any("/v2/orders" in url for url in opener.urls))

    def test_yahoo_and_alpaca_fail_holds_and_flags_stale(self):
        opened = PaperSettlementTest().filled()
        self.assertEqual(opened["openPositions"][0]["symbol"], "ZD")

        def handler(request, _n):
            if "finance.yahoo.com" in request.full_url:
                return http_error(request, 404)
            if "data.alpaca.markets" in request.full_url:
                return http_error(request, 403, "forbidden")
            raise AssertionError(request.full_url)

        opener = Opener(handler)
        real_fetch = settle.fetch_yahoo

        def mocked(symbols, **_kwargs):
            return real_fetch(
                symbols,
                now=at("2026-11-12T16:30:00-05:00"),
                due=[date(2026, 11, 12)],
                opener=opener,
                alpaca_opener=opener,
                pause=lambda _seconds: None,
            )

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(settle.dumps(opened), encoding="utf-8")
            before = json.loads(path.read_text(encoding="utf-8"))
            settle.fetch_yahoo = mocked
            buf = StringIO()
            try:
                with redirect_stdout(buf):
                    code = settle.main(["--ledger", str(path), "--now", "2026-11-12T16:30:00-05:00"])
            finally:
                settle.fetch_yahoo = real_fetch
            self.assertEqual(code, 1)
            marked = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(marked.get("stale"))
            self.assertEqual(
                [{key: value for key, value in position.items() if key not in {"stale", "staleReason", "staleAt"}}
                 for position in marked.get("openPositions") or []],
                before.get("openPositions"),
            )
            self.assertEqual(marked.get("closedTrades"), before.get("closedTrades"))
            self.assertEqual(
                [event for event in marked.get("events") or [] if event.get("type") == "exit"],
                [event for event in before.get("events") or [] if event.get("type") == "exit"],
            )
            self.assertEqual(
                [{key: value for key, value in order.items() if key not in {"stale", "staleReason", "staleAt"}}
                 for order in marked.get("workingOrders") or []],
                before.get("workingOrders"),
            )
            output = buf.getvalue()
            self.assertIn("Ledger not written", output)
            self.assertNotIn(KEY, output)
            self.assertNotIn(SECRET, output)
            self.assertFalse(any("paper-api.alpaca.markets" in url for url in opener.urls))
            self.assertFalse(any("/v2/orders" in url for url in opener.urls))

    def test_paper_settlement_workflow_passes_screener_market_data_secrets_only(self):
        root = Path(__file__).resolve().parents[1]
        settlement = (root / ".github" / "workflows" / "paper-settlement.yml").read_text(encoding="utf-8")
        screener = (root / ".github" / "workflows" / "stock-screener.yml").read_text(encoding="utf-8")
        for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY"):
            line = name + ": ${{ secrets." + name + " }}"
            self.assertIn(line, screener)
            self.assertGreaterEqual(settlement.count(line), 1, name)
            self.assertLessEqual(settlement.count(line), 2, name)
        self.assertNotIn("APCA_API_BASE_URL", settlement)
        self.assertNotIn("ALPACA_API_KEY_ID", settlement.split("jobs:", 1)[1].split("steps:", 1)[0])
        settle_step = settlement.split("Settle the paper book", 1)[1].split("Write the daily paper scorecard", 1)[0]
        self.assertIn("ALPACA_API_KEY_ID: ${{ secrets.ALPACA_API_KEY_ID }}", settle_step)
        self.assertIn("ALPACA_API_SECRET_KEY: ${{ secrets.ALPACA_API_SECRET_KEY }}", settle_step)
        self.assertNotIn("APCA_API_BASE_URL", settle_step)
        self.assertIn("stocks/paper/sp500-members.json", settlement)
        self.assertNotIn("paper-api.alpaca.markets", settlement)
        client = (root / "scripts" / "alpaca_data.py").read_text(encoding="utf-8")
        self.assertIn("https://data.alpaca.markets", client)
        self.assertNotIn("APCA_API_BASE_URL", client)
        self.assertNotIn("paper-api.alpaca.markets", client)
        source = (root / "scripts" / "paper_settlement.py").read_text(encoding="utf-8")
        self.assertIn("https://data.alpaca.markets", source)
        self.assertNotIn("APCA_API_BASE_URL", source)
        self.assertNotIn("paper-api.alpaca.markets", source)
        self.assertNotIn("/v2/orders", source)


class SettlementReplayTest(unittest.TestCase):
    def stale_book(self, book):
        book = copy.deepcopy(book)
        book["stale"] = True
        book["staleReason"] = "quote source failed (HTTP 503)"
        book["staleAt"] = "2026-11-11T21:00:00Z"
        for position in book.get("openPositions") or []:
            position["stale"] = True
            position["staleReason"] = book["staleReason"]
        for order in book.get("workingOrders") or []:
            if str(order.get("status") or "working") == "working":
                order["stale"] = True
                order["staleReason"] = book["staleReason"]
        return book

    def two_positions(self):
        opened = PaperSettlementTest().filled()
        other = copy.deepcopy(opened["openPositions"][0])
        other["id"] = "paper-test-XYZ"
        other["symbol"] = "XYZ"
        other["name"] = "XYZ"
        opened["openPositions"].append(other)
        return opened

    def test_stale_then_good_settlement_clears(self):
        book = self.stale_book(load_book())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(settle.dumps(book), encoding="utf-8")

            def good(_symbols):
                return {"ZD": {"2026-11-11": bar(48.20, 49.00, 46.10, 47.55)}}

            code = settle.settle_path(path, at("2026-11-11T16:30:00-05:00"), fetch=good)
            self.assertEqual(code, 0)
            written = json.loads(path.read_text(encoding="utf-8"))
            self.assertFalse(written.get("stale"))
            self.assertNotIn("staleReason", written)
            self.assertEqual(written["workingOrders"][-1]["status"], "filled")
            self.assertFalse(written["openPositions"][0].get("stale"))

    def test_stale_then_still_bad_stays_stale(self):
        book = self.stale_book(PaperSettlementTest().filled())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(settle.dumps(book), encoding="utf-8")
            before = json.loads(path.read_text(encoding="utf-8"))
            real_fetch = settle.fetch_yahoo

            def boom(_symbols):
                raise settle.SettlementError("quote source failed (HTTP 503)")

            settle.fetch_yahoo = boom
            try:
                code = settle.main(["--ledger", str(path), "--now", "2026-11-12T16:30:00-05:00"])
            finally:
                settle.fetch_yahoo = real_fetch
            self.assertEqual(code, 1)
            marked = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(marked.get("stale"))
            self.assertTrue(marked["openPositions"][0].get("stale"))
            self.assertEqual(marked.get("closedTrades"), before.get("closedTrades"))
            self.assertEqual(
                [event for event in marked.get("events") or [] if event.get("type") == "exit"],
                [],
            )

    def test_mixed_symbols_keep_book_level_stale(self):
        book = self.stale_book(self.two_positions())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(settle.dumps(book), encoding="utf-8")

            def mixed(_symbols):
                return {"ZD": {"2026-11-12": bar(47.00, 48.00, 46.80, 47.40)}}

            code = settle.settle_path(path, at("2026-11-12T16:30:00-05:00"), fetch=mixed)
            self.assertEqual(code, 1)
            written = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(written.get("stale"))
            by_symbol = {position["symbol"]: position for position in written["openPositions"]}
            self.assertFalse(by_symbol["ZD"].get("stale"))
            self.assertTrue(by_symbol["XYZ"].get("stale"))
            self.assertFalse(settle.already_marked(written, date(2026, 11, 12)))
            self.assertEqual(written["closedTrades"], [])

    def test_stop_hit_on_failed_symbol_is_replayed_next_run(self):
        book = self.two_positions()
        stop_bar = bar(45.00, 45.50, 42.00, 43.00)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(settle.dumps(book), encoding="utf-8")

            def first(_symbols):
                return {"ZD": {"2026-11-12": bar(47.00, 48.00, 46.80, 47.40)}}

            first_code = settle.settle_path(path, at("2026-11-12T16:30:00-05:00"), fetch=first)
            self.assertEqual(first_code, 1)
            held = json.loads(path.read_text(encoding="utf-8"))
            self.assertFalse(settle.already_marked(held, date(2026, 11, 12)))
            self.assertEqual({position["symbol"] for position in held["openPositions"]}, {"ZD", "XYZ"})
            self.assertEqual(held["closedTrades"], [])

            def second(_symbols):
                return {
                    "ZD": {"2026-11-12": bar(47.00, 48.00, 46.80, 47.40)},
                    "XYZ": {"2026-11-12": stop_bar},
                }

            second_code = settle.settle_path(path, at("2026-11-12T16:30:00-05:00"), fetch=second)
            self.assertEqual(second_code, 0)
            written = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(settle.already_marked(written, date(2026, 11, 12)))
            self.assertEqual([position["symbol"] for position in written["openPositions"]], ["ZD"])
            trade = written["closedTrades"][0]
            self.assertEqual(trade["symbol"], "XYZ")
            self.assertEqual(trade["exitReason"], "stop")
            self.assertEqual(trade["exitPrice"], 42.75)

    def test_good_symbol_is_not_applied_twice_on_replay(self):
        book = self.two_positions()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(settle.dumps(book), encoding="utf-8")
            zd_bar = {"2026-11-12": bar(47.00, 48.00, 46.80, 47.40)}

            def first(_symbols):
                return {"ZD": zd_bar}

            self.assertEqual(settle.settle_path(path, at("2026-11-12T16:30:00-05:00"), fetch=first), 1)
            mid = json.loads(path.read_text(encoding="utf-8"))
            zd_marks = [
                event for event in mid["events"]
                if event.get("type") == "mark" and event.get("session") == "2026-11-12"
            ]
            self.assertEqual(zd_marks, [])
            zd_mid = next(position for position in mid["openPositions"] if position["symbol"] == "ZD")
            self.assertEqual(zd_mid["mark"], 47.40)

            def second(_symbols):
                return {
                    "ZD": zd_bar,
                    "XYZ": {"2026-11-12": bar(47.00, 48.00, 46.80, 47.40)},
                }

            self.assertEqual(settle.settle_path(path, at("2026-11-12T16:30:00-05:00"), fetch=second), 0)
            written = json.loads(path.read_text(encoding="utf-8"))
            marks = [
                event for event in written["events"]
                if event.get("type") == "mark" and event.get("session") == "2026-11-12"
            ]
            self.assertEqual(len(marks), 1)
            zd = next(position for position in written["openPositions"] if position["symbol"] == "ZD")
            self.assertEqual(zd["mark"], 47.40)
            zd_id = next(position["id"] for position in written["openPositions"] if position["symbol"] == "ZD")
            self.assertEqual(written["settledRecordSessions"]["position:" + zd_id].count("2026-11-12"), 1)
            self.assertEqual(
                len([event for event in written["events"] if event.get("type") == "exit"]),
                0,
            )

    def test_same_symbol_working_order_does_not_skip_position_stop(self):
        book = PaperSettlementTest().filled()
        order = copy.deepcopy(load_book()["workingOrders"][0])
        order.update({
            "id": "w2-ZD",
            "status": "working",
            "firstEligibleSession": "2026-11-12",
            "limitPrice": 30.0,
            "stop": 28.0,
        })
        book["workingOrders"].append(order)
        updated, applied = settle.settle_book(
            book,
            {"ZD": {"2026-11-12": bar(45.00, 45.50, 42.00, 43.00)}},
            at("2026-11-12T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-12"])
        self.assertTrue(settle.already_marked(updated, date(2026, 11, 12)))
        self.assertEqual(updated["openPositions"], [])
        self.assertEqual(updated["closedTrades"][0]["exitReason"], "stop")
        self.assertEqual(updated["closedTrades"][0]["symbol"], "ZD")
        held = next(row for row in updated["workingOrders"] if row.get("id") == "w2-ZD")
        self.assertEqual(held["status"], "working")

    def test_two_positions_same_symbol_both_stop(self):
        book = PaperSettlementTest().filled()
        other = copy.deepcopy(book["openPositions"][0])
        other["id"] = "p2"
        book["openPositions"].append(other)
        updated, applied = settle.settle_book(
            book,
            {"ZD": {"2026-11-12": bar(45.00, 45.50, 42.00, 43.00)}},
            at("2026-11-12T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-12"])
        self.assertEqual(updated["openPositions"], [])
        self.assertEqual(len(updated["closedTrades"]), 2)
        self.assertEqual({trade["exitReason"] for trade in updated["closedTrades"]}, {"stop"})

    def test_unfundable_limit_touch_does_not_block_later_stop(self):
        book = PaperSettlementTest().filled()
        book["sp500Symbols"] = complete_sp500_list("ZD", "ABC")
        write_sp500_test_cache("ZD", "ABC")
        book["rules"]["costEffectiveFrom"] = "2026-11-01"
        book["rules"]["slippagePerSidePct"] = 0.05
        book["balances"]["cash"] = 10
        order = copy.deepcopy(load_book()["workingOrders"][0])
        order.update({
            "id": "w-ABC",
            "symbol": "ABC",
            "name": "ABC",
            "status": "working",
            "firstEligibleSession": "2026-11-12",
        })
        book["workingOrders"].append(order)
        days = ["2026-11-12", "2026-11-13", "2026-11-16"]
        bars = {
            "ZD": {day: bar(47.00, 48.00, 46.80, 47.40) for day in days},
            "ABC": {day: bar(47.00, 48.00, 46.00, 47.40) for day in days},
        }
        bars["ZD"]["2026-11-13"] = bar(45.00, 45.50, 40.00, 41.00)
        updated, applied = settle.settle_book(book, bars, at("2026-11-16T16:30:00-05:00"))
        self.assertEqual(applied, days)
        trade = next(row for row in updated["closedTrades"] if row.get("symbol") == "ZD")
        self.assertEqual(trade["exitReason"], "stop")
        self.assertEqual(trade.get("exitedOn") or str(trade.get("exitAt") or "")[:10], "2026-11-13")
        self.assertFalse(any(position.get("symbol") == "ZD" for position in updated["openPositions"]))


class UnfundableTouchExpiryTest(unittest.TestCase):
    DATES = ["2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17"]
    TOUCH = bar(48.20, 49.00, 46.10, 47.55)

    def unfundable_book(self):
        book = load_book()
        book["sp500Symbols"] = complete_sp500_list("ZD")
        write_sp500_test_cache("ZD")
        book["rules"]["costEffectiveFrom"] = "2026-11-01"
        book["rules"]["slippagePerSidePct"] = 0.05
        book["balances"]["cash"] = 10
        return book

    def fundable_book(self):
        book = load_book()
        book["sp500Symbols"] = complete_sp500_list("ZD")
        write_sp500_test_cache("ZD")
        book["rules"]["costEffectiveFrom"] = "2026-11-01"
        book["rules"]["slippagePerSidePct"] = 0.05
        return book

    def touch_bars(self, days):
        return {"ZD": {day: self.TOUCH for day in days}}

    def latest(self, book):
        return book["workingOrders"][-1]

    def test_unfundable_touch_on_expiry_session_expires_the_order(self):
        updated, applied = settle.settle_book(
            self.unfundable_book(),
            self.touch_bars(self.DATES),
            at("2026-11-17T16:30:00-05:00"),
        )
        self.assertEqual(applied, self.DATES)
        latest = self.latest(updated)
        self.assertEqual(latest["status"], "expired")
        self.assertEqual(latest["expiredOn"], "2026-11-17")
        self.assertEqual(latest["reason"], "Expired unfilled. Not a fill.")
        self.assertNotIn("fillPrice", latest)
        self.assertEqual(updated["openPositions"], [])
        self.assertEqual(updated["closedTrades"], [])
        expiry = [event for event in updated["events"] if event["type"] == "expiry"]
        self.assertEqual([event["session"] for event in expiry], ["2026-11-17"])
        self.assertIn("Not a fill", expiry[0]["detail"])
        self.assertEqual(updated["balances"]["cash"], 10)
        self.assertEqual(updated["balances"]["cashReserved"], 0)
        self.assertTrue(settle.already_marked(updated, date(2026, 11, 17)))
        self.assertIn("2026-11-17", updated["settledRecordSessions"]["order:paper-2026-11-10-ZD"])

    def test_unfundable_touch_before_expiry_keeps_working_with_no_fill(self):
        updated, applied = settle.settle_book(
            self.unfundable_book(),
            self.touch_bars(self.DATES[:2]),
            at("2026-11-12T16:30:00-05:00"),
        )
        self.assertEqual(applied, self.DATES[:2])
        latest = self.latest(updated)
        self.assertTrue(settle.is_working(latest))
        self.assertEqual(latest["status"], "working")
        self.assertNotIn("fillPrice", latest)
        self.assertNotIn("expiry", types(updated))
        self.assertNotIn("fill", types(updated))
        self.assertEqual(updated["openPositions"], [])
        self.assertEqual(updated["balances"]["cash"], 10)
        self.assertEqual(updated["balances"]["cashReserved"], 233.25)
        self.assertTrue(settle.already_marked(updated, date(2026, 11, 12)))
        self.assertIn("2026-11-12", updated["settledRecordSessions"]["order:paper-2026-11-10-ZD"])

    def test_fundable_touch_still_fills(self):
        updated, applied = settle.settle_book(
            self.fundable_book(),
            {"ZD": {"2026-11-11": self.TOUCH}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-11"])
        latest = self.latest(updated)
        self.assertEqual(latest["status"], "filled")
        self.assertEqual(latest["fillPrice"], 46.65)
        self.assertEqual(updated["openPositions"][0]["filledOn"], "2026-11-11")
        self.assertNotIn("expiry", types(updated))
        self.assertIn("fill", types(updated))

    def test_replaying_unfundable_expiry_session_is_idempotent(self):
        bars = self.touch_bars(self.DATES)
        done, applied = settle.settle_book(
            self.unfundable_book(),
            bars,
            at("2026-11-17T16:30:00-05:00"),
        )
        self.assertEqual(applied, self.DATES)
        self.assertEqual(self.latest(done)["status"], "expired")
        again, replayed = settle.settle_book(done, bars, at("2026-11-17T17:30:00-05:00"))
        self.assertEqual(replayed, [])
        self.assertEqual(again["events"], done["events"])
        self.assertEqual(again["workingOrders"], done["workingOrders"])
        self.assertEqual(
            again["settledRecordSessions"]["order:paper-2026-11-10-ZD"].count("2026-11-17"),
            1,
        )
        expiry = [event for event in again["events"] if event["type"] == "expiry"]
        self.assertEqual(len(expiry), 1)


class PreCostCashCheckTest(unittest.TestCase):
    DATES = ["2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17"]
    TOUCH = bar(48.20, 49.00, 46.10, 47.55)

    def book_before_cost_start(self, cash=1000):
        book = load_book()
        book["rules"]["costEffectiveFrom"] = "2026-12-14"
        book["balances"]["cash"] = cash
        return book

    def touch_bars(self, days):
        return {"ZD": {day: self.TOUCH for day in days}}

    def latest(self, book):
        return book["workingOrders"][-1]

    def test_ten_dollar_book_before_cost_start_cannot_fill_the_zd_order(self):
        updated, applied = settle.settle_book(
            self.book_before_cost_start(cash=10),
            {"ZD": {"2026-11-11": self.TOUCH}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-11"])
        latest = self.latest(updated)
        self.assertTrue(settle.is_working(latest))
        self.assertEqual(latest["status"], "working")
        self.assertNotIn("fillPrice", latest)
        self.assertNotIn("fill", types(updated))
        self.assertEqual(updated["openPositions"], [])
        self.assertEqual(updated["balances"]["cash"], 10)
        self.assertGreaterEqual(updated["balances"]["cash"], 0)

    def test_exactly_fundable_order_before_cost_start_fills_with_zero_cost(self):
        updated, applied = settle.settle_book(
            self.book_before_cost_start(cash=233.25),
            {"ZD": {"2026-11-11": self.TOUCH}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-11"])
        latest = self.latest(updated)
        self.assertEqual(latest["status"], "filled")
        self.assertEqual(latest["fillPrice"], 46.65)
        self.assertNotIn("entryCostUsd", latest)
        self.assertNotIn("entryCostUsd", updated["openPositions"][0])
        self.assertEqual(updated["openPositions"][0]["shares"], 5)
        self.assertEqual(updated["balances"]["cash"], 0)

    def test_after_cost_start_unfundable_and_fundable_behavior_is_unchanged(self):
        poor = load_book()
        poor["sp500Symbols"] = complete_sp500_list("ZD")
        write_sp500_test_cache("ZD")
        poor["rules"]["costEffectiveFrom"] = "2026-11-01"
        poor["rules"]["slippagePerSidePct"] = 0.05
        poor["balances"]["cash"] = 10
        held, applied = settle.settle_book(
            poor,
            {"ZD": {"2026-11-11": self.TOUCH}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertTrue(settle.is_working(self.latest(held)))
        self.assertEqual(held["balances"]["cash"], 10)
        self.assertEqual(held["openPositions"], [])

        rich = load_book()
        rich["sp500Symbols"] = complete_sp500_list("ZD")
        write_sp500_test_cache("ZD")
        rich["rules"]["costEffectiveFrom"] = "2026-11-01"
        rich["rules"]["slippagePerSidePct"] = 0.05
        filled, applied = settle.settle_book(
            rich,
            {"ZD": {"2026-11-11": self.TOUCH}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertEqual(self.latest(filled)["status"], "filled")
        self.assertEqual(self.latest(filled)["fillPrice"], 46.65)
        self.assertEqual(filled["openPositions"][0]["entryCostUsd"], 0.12)
        self.assertEqual(filled["balances"]["cash"], round(1000 - 233.25 - 0.12, 2))

    def test_unfundable_order_before_cost_start_still_expires_on_schedule(self):
        updated, applied = settle.settle_book(
            self.book_before_cost_start(cash=10),
            self.touch_bars(self.DATES),
            at("2026-11-17T16:30:00-05:00"),
        )
        self.assertEqual(applied, self.DATES)
        latest = self.latest(updated)
        self.assertEqual(latest["status"], "expired")
        self.assertEqual(latest["expiredOn"], "2026-11-17")
        self.assertNotIn("fillPrice", latest)
        self.assertEqual(updated["openPositions"], [])
        self.assertEqual(updated["balances"]["cash"], 10)
        expiry = [event for event in updated["events"] if event["type"] == "expiry"]
        self.assertEqual([event["session"] for event in expiry], ["2026-11-17"])

    def test_replaying_pre_cost_unfundable_session_is_idempotent(self):
        bars = self.touch_bars(self.DATES)
        done, applied = settle.settle_book(
            self.book_before_cost_start(cash=10),
            bars,
            at("2026-11-17T16:30:00-05:00"),
        )
        self.assertEqual(applied, self.DATES)
        self.assertEqual(self.latest(done)["status"], "expired")
        again, replayed = settle.settle_book(done, bars, at("2026-11-17T17:30:00-05:00"))
        self.assertEqual(replayed, [])
        self.assertEqual(again["events"], done["events"])
        self.assertEqual(again["workingOrders"], done["workingOrders"])
        self.assertEqual(again["balances"]["cash"], 10)
        expiry = [event for event in again["events"] if event["type"] == "expiry"]
        self.assertEqual(len(expiry), 1)

    def test_negative_cash_guard_trips_and_does_not_persist(self):
        book = self.book_before_cost_start(cash=10)
        original_fit = settle.fit_shares_to_cash

        def skip_cash_check(shares, price_cents, rate, cash_cents):
            return int(shares)

        settle.fit_shares_to_cash = skip_cash_check
        try:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "ledger.json"
                path.write_text(settle.dumps(book), encoding="utf-8")
                before = path.read_text(encoding="utf-8")

                def bars(_symbols):
                    return {"ZD": {"2026-11-11": self.TOUCH}}

                with self.assertRaises(settle.SettlementError) as path_raised:
                    settle.settle_path(path, at("2026-11-11T16:30:00-05:00"), fetch=bars)
                self.assertIn("fill that would push cash below", str(path_raised.exception))
                self.assertEqual(path.read_text(encoding="utf-8"), before)
                written = json.loads(before)
                self.assertEqual(written["balances"]["cash"], 10)
        finally:
            settle.fit_shares_to_cash = original_fit


class NegativeCashRecoveryTest(unittest.TestCase):
    TOUCH = bar(48.20, 49.00, 46.10, 47.55)
    QUIET = bar(47.00, 48.00, 46.80, 47.40)
    STOP = bar(45.00, 45.50, 40.00, 41.00)

    def negative_filled(self):
        book = PaperSettlementTest().filled()
        book["rules"]["costEffectiveFrom"] = "2026-12-14"
        book["balances"]["cash"] = -223.25
        return book

    def test_negative_ledger_can_still_settle_a_mark_and_a_stop_exit(self):
        book = self.negative_filled()
        marked, applied = settle.settle_book(
            book,
            {"ZD": {"2026-11-12": self.QUIET}},
            at("2026-11-12T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-12"])
        self.assertTrue(settle.already_marked(marked, date(2026, 11, 12)))
        self.assertEqual(marked["balances"]["cash"], -223.25)
        self.assertEqual(marked["openPositions"][0]["mark"], 47.40)
        self.assertEqual(marked["closedTrades"], [])

        stopped, applied = settle.settle_book(
            marked,
            {"ZD": {"2026-11-13": self.STOP}},
            at("2026-11-13T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-13"])
        self.assertTrue(settle.already_marked(stopped, date(2026, 11, 13)))
        self.assertEqual(stopped["openPositions"], [])
        self.assertEqual(stopped["closedTrades"][0]["exitReason"], "stop")
        self.assertEqual(stopped["closedTrades"][0]["exitPrice"], 42.75)
        self.assertEqual(stopped["balances"]["cash"], round(-223.25 + 5 * 42.75, 2))

    def test_negative_ledger_refuses_a_new_fill_that_lowers_cash(self):
        book = self.negative_filled()
        order = copy.deepcopy(load_book()["workingOrders"][0])
        order.update({
            "id": "w-ABC",
            "symbol": "ABC",
            "name": "ABC",
            "status": "working",
            "firstEligibleSession": "2026-11-12",
        })
        book["workingOrders"].append(order)
        updated, applied = settle.settle_book(
            book,
            {
                "ZD": {"2026-11-12": self.QUIET},
                "ABC": {"2026-11-12": self.TOUCH},
            },
            at("2026-11-12T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-12"])
        held = next(row for row in updated["workingOrders"] if row.get("id") == "w-ABC")
        self.assertTrue(settle.is_working(held))
        self.assertNotIn("fillPrice", held)
        self.assertFalse(any(event.get("type") == "fill" and event.get("orderId") == "w-ABC" for event in updated["events"]))
        self.assertEqual(updated["balances"]["cash"], -223.25)
        self.assertEqual(len(updated["openPositions"]), 1)

        original_fit = settle.fit_shares_to_cash

        def skip_cash_check(shares, price_cents, rate, cash_cents):
            return int(shares)

        settle.fit_shares_to_cash = skip_cash_check
        try:
            with self.assertRaises(settle.SettlementError) as raised:
                settle.settle_book(
                    book,
                    {
                        "ZD": {"2026-11-12": self.QUIET},
                        "ABC": {"2026-11-12": self.TOUCH},
                    },
                    at("2026-11-12T16:30:00-05:00"),
                )
            self.assertIn("fill that would push cash below", str(raised.exception))
        finally:
            settle.fit_shares_to_cash = original_fit

    def test_positive_ledger_fill_that_would_go_negative_is_still_refused(self):
        book = load_book()
        book["sp500Symbols"] = complete_sp500_list("ZD")
        write_sp500_test_cache("ZD")
        book["rules"]["costEffectiveFrom"] = "2026-12-14"
        book["balances"]["cash"] = 10
        original_fit = settle.fit_shares_to_cash
        settle.fit_shares_to_cash = lambda shares, price_cents, rate, cash_cents: int(shares)
        try:
            with self.assertRaises(settle.SettlementError) as raised:
                settle.settle_book(
                    book,
                    {"ZD": {"2026-11-11": self.TOUCH}},
                    at("2026-11-11T16:30:00-05:00"),
                )
            self.assertIn("fill that would push cash below", str(raised.exception))
        finally:
            settle.fit_shares_to_cash = original_fit

        held, applied = settle.settle_book(
            book,
            {"ZD": {"2026-11-11": self.TOUCH}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertTrue(settle.is_working(held["workingOrders"][-1]))
        self.assertEqual(held["balances"]["cash"], 10)
        self.assertEqual(held["openPositions"], [])

    def test_normal_books_are_unchanged(self):
        filled, applied = settle.settle_book(
            load_book(),
            {"ZD": {"2026-11-11": self.TOUCH}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertEqual(filled["workingOrders"][-1]["status"], "filled")
        self.assertEqual(filled["workingOrders"][-1]["fillPrice"], 46.65)
        self.assertEqual(filled["balances"]["cash"], 766.75)
        self.assertEqual(filled["openPositions"][0]["entryPrice"], 46.65)


class AppendOnlyOrderRecordTest(unittest.TestCase):
    TOUCH = bar(48.20, 49.00, 46.10, 47.55)

    def test_working_then_filled_keeps_both_records_and_readers_see_filled(self):
        filled, applied = settle.settle_book(
            load_book(),
            {"ZD": {"2026-11-11": self.TOUCH}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-11"])
        records = [row for row in filled["workingOrders"] if row.get("id") == "paper-2026-11-10-ZD"]
        self.assertEqual([row["status"] for row in records], ["working", "filled"])
        self.assertEqual(records[0]["status"], "working")
        self.assertNotIn("fillPrice", records[0])
        latest = settle.latest_orders(filled)
        self.assertEqual(len(latest), 1)
        self.assertEqual(latest[0]["status"], "filled")
        self.assertEqual(settle.working_orders(filled), [])
        self.assertEqual(filled["openPositions"][0]["entryPrice"], 46.65)

    def test_committed_ledger_replay_matches_cash_equity_and_positions(self):
        book = json.loads(PRODUCTION_TEXT)
        marks = [event["session"] for event in book["events"] if event.get("type") == "mark"]
        last = marks[-1]
        updated, applied = settle.settle_book(copy.deepcopy(book), {}, at(last + "T16:30:00-05:00"))
        self.assertEqual(applied, [])
        self.assertEqual(updated["balances"]["cash"], book["balances"]["cash"])
        self.assertEqual(updated["balances"]["equity"], book["balances"]["equity"])
        self.assertEqual(updated["openPositions"], book["openPositions"])
        self.assertEqual(
            [(row.get("id"), row.get("status")) for row in settle.latest_orders(updated)],
            [(row.get("id"), row.get("status")) for row in settle.latest_orders(book)],
        )

    def test_replay_is_idempotent_and_does_not_duplicate_appended_records(self):
        bars = {"ZD": {"2026-11-11": self.TOUCH}}
        filled, applied = settle.settle_book(load_book(), bars, at("2026-11-11T16:30:00-05:00"))
        self.assertEqual(applied, ["2026-11-11"])
        again, replayed = settle.settle_book(filled, bars, at("2026-11-11T17:30:00-05:00"))
        self.assertEqual(replayed, [])
        self.assertEqual(again["workingOrders"], filled["workingOrders"])
        self.assertEqual(
            len([row for row in again["workingOrders"] if row.get("id") == "paper-2026-11-10-ZD"]),
            2,
        )
        self.assertEqual(again["balances"]["cash"], filled["balances"]["cash"])
        self.assertEqual(again["openPositions"], filled["openPositions"])

    def test_negative_cash_guard_and_expiry_behavior_are_unchanged(self):
        book = load_book()
        book["sp500Symbols"] = complete_sp500_list("ZD")
        write_sp500_test_cache("ZD")
        book["rules"]["costEffectiveFrom"] = "2026-12-14"
        book["balances"]["cash"] = 10
        held, applied = settle.settle_book(
            book,
            {"ZD": {"2026-11-11": self.TOUCH}},
            at("2026-11-11T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-11-11"])
        self.assertTrue(settle.is_working(settle.latest_orders(held)[0]))
        self.assertEqual(held["balances"]["cash"], 10)
        self.assertEqual(held["openPositions"], [])

        dates = ["2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17"]
        expired, applied = settle.settle_book(
            book,
            {"ZD": {day: self.TOUCH for day in dates}},
            at("2026-11-17T16:30:00-05:00"),
        )
        self.assertEqual(applied, dates)
        latest = settle.latest_orders(expired)[0]
        self.assertEqual(latest["status"], "expired")
        self.assertEqual(latest["expiredOn"], "2026-11-17")
        self.assertEqual(
            [row["status"] for row in expired["workingOrders"] if row.get("id") == "paper-2026-11-10-ZD"],
            ["working", "expired"],
        )
        self.assertEqual(expired["balances"]["cash"], 10)

        original_fit = settle.fit_shares_to_cash
        settle.fit_shares_to_cash = lambda shares, price_cents, rate, cash_cents: int(shares)
        try:
            with self.assertRaises(settle.SettlementError) as raised:
                settle.settle_book(
                    book,
                    {"ZD": {"2026-11-11": self.TOUCH}},
                    at("2026-11-11T16:30:00-05:00"),
                )
            self.assertIn("fill that would push cash below", str(raised.exception))
        finally:
            settle.fit_shares_to_cash = original_fit


class SettledRecordPruneTest(unittest.TestCase):
    def book_with_marks(self, sessions):
        book = {"events": [], "settledRecordSessions": {"position:p1": list(sessions)}}
        for session in sessions:
            book["events"].append({"type": "mark", "session": session})
        return book

    def test_old_marked_sessions_are_pruned(self):
        book = self.book_with_marks(["2026-10-01", "2026-11-20"])
        settle.prune_settled_record_sessions(book, date(2026, 11, 20))
        self.assertEqual(book["settledRecordSessions"]["position:p1"], ["2026-11-20"])

    def test_recent_marked_sessions_are_kept(self):
        book = self.book_with_marks(["2026-11-12", "2026-11-20"])
        settle.prune_settled_record_sessions(book, date(2026, 11, 20))
        self.assertEqual(book["settledRecordSessions"]["position:p1"], ["2026-11-12", "2026-11-20"])

    def test_old_unmarked_due_session_is_kept(self):
        book = {
            "events": [{"type": "mark", "session": "2026-10-01"}],
            "settledRecordSessions": {"position:p1": ["2026-10-01", "2026-10-02"]},
        }
        settle.prune_settled_record_sessions(book, date(2026, 11, 20))
        self.assertEqual(book["settledRecordSessions"]["position:p1"], ["2026-10-02"])
        self.assertFalse(settle.already_marked(book, date(2026, 10, 2)))


def _history_bars(fill_day, sessions=25, close=46.65, volume=2_000_000):
    """Split-adjusted daily bars ending the session before fill_day, plus the fill day."""
    day = date.fromisoformat(fill_day)
    bars = {}
    probe = day
    built = []
    while len(built) < sessions:
        probe -= timedelta(days=1)
        if probe.weekday() >= 5:
            continue
        built.append(probe)
    for session in reversed(built):
        bars[session.isoformat()] = {
            "open": close, "high": close + 0.4, "low": close - 0.4, "close": close, "volume": volume,
        }
    bars[fill_day] = bar(48.20, 49, 46.10, 47.55)
    bars[fill_day]["volume"] = volume
    return bars


class SmallCapCostAndNextOpenTest(unittest.TestCase):
    def test_adv_cap_is_optional_and_binds_only_when_asked(self):
        plain = settle.size_paper_order(10000, 10000, 20, 10, strength=0)
        self.assertEqual(plain["shares"], 5)
        self.assertFalse(plain["cappedByAdv"])
        large = settle.size_paper_order(10000, 10000, 20, 10, strength=0, adv_dollar=None)
        self.assertEqual(large["shares"], 5)
        tight = settle.size_paper_order(
            10000, 10000, 20, 10, strength=0, adv_dollar=4_000, require_adv=True,
        )
        # 1% of $4,000 / $20 = 2 shares.
        self.assertEqual(tight["shares"], 2)
        self.assertTrue(tight["cappedByAdv"])
        thousand = settle.size_paper_order(
            1000, 1000, 20, 19, strength=0, adv_dollar=20_000_000, require_adv=True,
        )
        self.assertFalse(thousand["cappedByAdv"])
        self.assertLessEqual(thousand["notional"], 1000)

    def test_missing_adv_blocks_a_non_sp_order(self):
        for bad in (None, 0, float("nan")):
            blocked = settle.size_paper_order(
                10000, 10000, 20, 10, strength=0, adv_dollar=bad, require_adv=True,
            )
            self.assertEqual(blocked["shares"], 0)
            self.assertTrue(blocked["blockedByAdv"])
        large = settle.size_paper_order(10000, 10000, 20, 10, strength=0, adv_dollar=None)
        self.assertEqual(large["shares"], 5)
        self.assertFalse(large["blockedByAdv"])

    def test_next_open_buy_fills_at_the_open(self):
        book = cost_book()
        order = book["workingOrders"][0]
        order["orderType"] = "next-open"
        order.pop("limitPrice", None)
        order["reservedCash"] = 964
        filled, applied = settle.settle_book(
            book,
            {"XYZ": {"2026-12-14": bar(48.20, 49, 46.10, 47.55)}},
            at("2026-12-14T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-12-14"])
        self.assertEqual(filled["workingOrders"][-1]["status"], "filled")
        self.assertEqual(filled["openPositions"][0]["entryPrice"], 48.20)
        self.assertEqual(filled["workingOrders"][-1]["fillPrice"], 48.20)
        fill_event = next(event for event in filled["events"] if event.get("type") == "fill")
        self.assertIn("Filled next-open buy", fill_event["detail"])
        self.assertIn("session open", fill_event["detail"])

    def test_buy_limit_fill_text_stays_the_same(self):
        book = run_cost_sessions(cost_book(), [("2026-12-14", bar(48.20, 49, 46.10, 47.55))])
        fill_event = next(event for event in book["events"] if event.get("type") == "fill")
        self.assertIn("Filled buy limit", fill_event["detail"])
        self.assertIn("the fill is the lesser of the open and the limit", fill_event["detail"])
        self.assertEqual(book["openPositions"][0]["entryPrice"], 46.65)
        self.assertEqual(book["openPositions"][0]["entryCostUsd"], 0.47)

    def test_non_sp_fill_records_cost_side_and_h_without_stress_in_equity(self):
        book = cost_book()
        book["sp500Symbols"] = complete_sp500_list("AAPL")
        write_sp500_test_cache("AAPL")
        book["workingOrders"][0]["sp500"] = False
        history = _history_bars("2026-12-14")
        filled, _applied = settle.settle_book(
            book, {"XYZ": history}, at("2026-12-14T16:30:00-05:00"),
        )
        position = filled["openPositions"][0]
        self.assertEqual(position["costPath"], "small-cap")
        self.assertIsNotNone(position["h"])
        self.assertGreaterEqual(position["cost_side"], 0.001)
        self.assertAlmostEqual(position["stressCostSideA"], 1.5 * position["cost_side"])
        self.assertAlmostEqual(position["stressCostSideB"], 2.0 * position["cost_side"])
        base_cost = position["entryCostUsd"]
        notional = 20 * 46.65
        self.assertEqual(filled["balances"]["cash"], round(1000 - notional - base_cost, 2))
        self.assertEqual(
            filled["balances"]["equity"],
            round(1000 - base_cost + (47.55 - 46.65) * 20, 2),
        )
        self.assertGreater(position["stressCostUsdA"], base_cost)

    def test_confirmed_member_keeps_the_large_cap_rate_even_if_flagged_false(self):
        book = cost_book()
        book["workingOrders"][0]["sp500"] = False
        filled, _applied = settle.settle_book(
            book,
            {"XYZ": {"2026-12-14": bar(48.20, 49, 46.10, 47.55)}},
            at("2026-12-14T16:30:00-05:00"),
        )
        self.assertEqual(filled["openPositions"][0]["costPerSidePct"], 0.05)
        self.assertEqual(filled["openPositions"][0]["entryCostUsd"], 0.47)
        self.assertEqual(filled["openPositions"][0]["costPath"], "large-cap")

    def test_short_history_holds_the_small_cap_fill(self):
        book = cost_book()
        book["sp500Symbols"] = complete_sp500_list("AAPL")
        write_sp500_test_cache("AAPL")
        held, applied = settle.settle_book(
            book,
            {"XYZ": {"2026-12-14": bar(48.20, 49, 46.10, 47.55)}},
            at("2026-12-14T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-12-14"])
        self.assertEqual(held["openPositions"], [])
        self.assertTrue(settle.is_working(settle.latest_orders(held)[0]))
        self.assertEqual(held["balances"]["cash"], 1000)

    def test_stop_fills_when_volume_is_missing_and_price_later_recovers(self):
        book = cost_book()
        book["sp500Symbols"] = complete_sp500_list("AAPL")
        write_sp500_test_cache("AAPL")
        history = _history_bars("2026-12-14")
        filled, _applied = settle.settle_book(
            book, {"XYZ": history}, at("2026-12-14T16:30:00-05:00"),
        )
        self.assertEqual(filled["openPositions"][0]["costPath"], "small-cap")
        stop_day = "2026-12-15"
        recover_day = "2026-12-16"
        bars = {"XYZ": dict(history)}
        bars["XYZ"][stop_day] = bar(46.00, 46.50, 42.00, 43.00)
        bars["XYZ"][recover_day] = bar(48.00, 50.00, 47.50, 49.00)
        for day_key, quote in list(bars["XYZ"].items()):
            if day_key < stop_day:
                stripped = dict(quote)
                stripped.pop("volume", None)
                bars["XYZ"][day_key] = stripped
        stopped, applied = settle.settle_book(filled, bars, at("2026-12-16T16:30:00-05:00"))
        self.assertEqual(applied, [stop_day, recover_day])
        self.assertEqual(stopped["openPositions"], [])
        trade = stopped["closedTrades"][0]
        self.assertEqual(trade["exitReason"], "stop")
        self.assertEqual(trade["exitPrice"], 42.75)
        self.assertTrue(str(trade.get("exitAt") or "").startswith(stop_day))
        exit_event = next(event for event in stopped["events"] if event.get("type") == "exit")
        self.assertTrue(exit_event.get("costEstimated"))
        self.assertTrue(exit_event.get("costEstimateReason"))

    def test_aapl_buy_limit_replay_stays_on_the_large_cap_path(self):
        book = cost_book()
        book["workingOrders"][0]["symbol"] = "AAPL"
        book["workingOrders"][0]["name"] = "Apple"
        book["sp500Symbols"] = complete_sp500_list("AAPL")
        write_sp500_test_cache("AAPL")
        filled, _applied = settle.settle_book(
            book,
            {"AAPL": {"2026-12-14": bar(48.20, 49, 46.10, 47.55)}},
            at("2026-12-14T16:30:00-05:00"),
        )
        self.assertEqual(filled["openPositions"][0]["entryPrice"], 46.65)
        self.assertEqual(filled["openPositions"][0]["costPath"], "large-cap")
        self.assertEqual(filled["openPositions"][0]["costPerSidePct"], 0.05)
        self.assertEqual(filled["openPositions"][0]["entryCostUsd"], 0.47)

    def test_unknown_membership_holds_the_entry_and_does_not_use_small_cap_cost(self):
        book = cost_book()
        book.pop("sp500Symbols", None)
        cache = Path(tempfile.gettempdir()) / "mondo-sp500-cache-empty.json"
        if cache.exists():
            cache.unlink()
        previous = os.environ.get("SP500_CACHE_PATH")
        os.environ["SP500_CACHE_PATH"] = str(cache)
        settle.spread_cost.reset_sp500_cache()
        held, _applied = settle.settle_book(
            book,
            {"XYZ": {"2026-12-14": bar(48.20, 49, 46.10, 47.55)}},
            at("2026-12-14T16:30:00-05:00"),
        )
        self.assertEqual(held["openPositions"], [])
        self.assertTrue(settle.is_working(settle.latest_orders(held)[0]))
        settle.spread_cost.reset_sp500_cache()
        if previous is None:
            os.environ.pop("SP500_CACHE_PATH", None)
        else:
            os.environ["SP500_CACHE_PATH"] = previous
        write_sp500_test_cache("XYZ", "ZD", "ABC")

    def test_book_sp500_list_is_ignored_even_when_complete(self):
        book = cost_book()
        book["sp500Symbols"] = complete_sp500_list("XYZ")
        cache = Path(tempfile.gettempdir()) / "mondo-sp500-cache-book-ignored.json"
        if cache.exists():
            cache.unlink()
        previous = os.environ.get("SP500_CACHE_PATH")
        os.environ["SP500_CACHE_PATH"] = str(cache)
        settle.spread_cost.reset_sp500_cache()
        try:
            held, _applied = settle.settle_book(
                book,
                {"XYZ": {"2026-12-14": bar(48.20, 49, 46.10, 47.55)}},
                at("2026-12-14T16:30:00-05:00"),
            )
            self.assertGreaterEqual(len(book["sp500Symbols"]), 400)
            self.assertEqual(held["openPositions"], [])
            self.assertTrue(settle.is_working(settle.latest_orders(held)[0]))
        finally:
            settle.spread_cost.reset_sp500_cache()
            if previous is None:
                os.environ.pop("SP500_CACHE_PATH", None)
            else:
                os.environ["SP500_CACHE_PATH"] = previous
            write_sp500_test_cache("XYZ", "ZD", "ABC")

    def test_other_order_types_still_fail(self):
        book = cost_book()
        book["workingOrders"][0]["orderType"] = "stop"
        with self.assertRaisesRegex(settle.SettlementError, "only working buy limits are settled"):
            settle.settle_book(
                book,
                {"XYZ": {"2026-12-14": bar(48.20, 49, 46.10, 47.55)}},
                at("2026-12-14T16:30:00-05:00"),
            )


if __name__ == "__main__":
    unittest.main()
