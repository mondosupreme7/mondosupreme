#!/usr/bin/env python3
"""Fixture tests for the inactive small-cap paper book. No network."""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from contextlib import redirect_stdout
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault(
    "BUYS_FEED_PATH",
    str(Path(tempfile.gettempdir()) / "mondo-smallcap-buys.json"),
)
os.environ["SP500_CACHE_PATH"] = str(Path(tempfile.gettempdir()) / "mondo-smallcap-sp500-missing.json")

import paper_settlement as settle
import smallcap_book as booklib
import smallcap_settlement as small_settle
import smallcap_writer as writer
import spread_cost

spread_cost.reset_sp500_cache()

EASTERN = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[1]
SWING_LEDGER = ROOT / "stocks" / "paper" / "ledger.json"
SMALLCAP_LEDGER = ROOT / "stocks" / "paper" / "smallcap" / "ledger.json"
SWING_TEXT = SWING_LEDGER.read_text(encoding="utf-8")
SMALLCAP_TEXT = SMALLCAP_LEDGER.read_text(encoding="utf-8")


def at(text):
    return datetime.fromisoformat(text)


def bar(open_, high, low, close, volume=2_000_000):
    return {"open": open_, "high": high, "low": low, "close": close, "volume": volume}


def complete_sp500_list(*extra):
    """A validated membership list. Book lists are not membership after #476."""
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    names = [letters[i // 26] + letters[i % 26] for i in range(490)]
    for symbol in ("AAPL", "MSFT", "BRK-B", *extra):
        if symbol not in names:
            names.append(symbol)
    return names


def write_sp500_test_cache(*extra):
    cache = Path(os.environ["SP500_CACHE_PATH"])
    payload = {
        "fetchedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "wikipedia",
        "symbols": complete_sp500_list(*extra),
    }
    cache.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    spread_cost.reset_sp500_cache()
    return cache


def history_bars(fill_day, sessions=25, close=10.0, volume=2_000_000):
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
        bars[session.isoformat()] = bar(close, close + 0.4, close - 0.4, close, volume)
    bars[fill_day] = bar(close, close + 0.4, close - 0.4, close, volume)
    return bars


def opening_book():
    write_sp500_test_cache()
    book = json.loads(SMALLCAP_TEXT)
    book["active"] = True
    return book


def working_limit(book, **overrides):
    order = {
        "id": "smallcap-2026-12-11-rule-a-XYZ",
        "ruleId": "rule-a",
        "status": "working",
        "side": "buy",
        "symbol": "XYZ",
        "name": "XYZ",
        "orderType": "limit",
        "limitPrice": 10.00,
        "stop": 9.00,
        "target": 12.00,
        "shares": 10,
        "reservedCash": 100,
        "firstEligibleSession": "2026-12-14",
        "fillWindowTradingDays": 5,
        "timeStopTradingDaysAfterFill": 3,
        "signalDate": "2026-12-11",
        "costPath": "small-cap",
    }
    order.update(overrides)
    book["workingOrders"] = [order]
    book["balances"]["cashReserved"] = order["reservedCash"]
    book["balances"]["cashAvailable"] = 1000 - order["reservedCash"]
    return book


def filled_position(book, fill_day="2026-12-14", hold=3):
    history = history_bars(fill_day)
    working_limit(book, timeStopTradingDaysAfterFill=hold)
    filled, _applied = small_settle.settle_smallcap_book(
        book, {"XYZ": history, "_meta": {}}, at(fill_day + "T16:30:00-05:00")
    )
    return filled, history


class InactiveFlagTest(unittest.TestCase):
    def test_committed_book_is_inactive_and_rules_are_empty(self):
        ledger = json.loads(SMALLCAP_TEXT)
        rules = json.loads((ROOT / "stocks" / "paper" / "smallcap" / "rules.json").read_text(encoding="utf-8"))
        self.assertFalse(ledger.get("active"))
        self.assertFalse(rules.get("active"))
        self.assertEqual(rules.get("rules"), [])
        self.assertEqual(ledger["account"]["startingCash"], 1000)
        self.assertEqual(ledger["balances"]["cash"], 1000)
        self.assertEqual(ledger["workingOrders"], [])
        self.assertFalse(booklib.book_is_active(rules, ledger))

    def test_inactive_writer_and_settlement_write_nothing(self):
        before_small = SMALLCAP_LEDGER.read_text(encoding="utf-8")
        before_swing = SWING_LEDGER.read_text(encoding="utf-8")
        out = StringIO()
        with redirect_stdout(out):
            writer_code = writer.main(["--now", "2026-12-24T16:30:00-05:00"])
            settle_code = small_settle.main(["--now", "2026-12-24T16:30:00-05:00"])
        text = out.getvalue()
        self.assertEqual(writer_code, 0)
        self.assertEqual(settle_code, 0)
        self.assertIn("Wrote nothing", text)
        self.assertIn("Settled nothing", text)
        self.assertEqual(SMALLCAP_LEDGER.read_text(encoding="utf-8"), before_small)
        self.assertEqual(SWING_LEDGER.read_text(encoding="utf-8"), before_swing)

    def test_writer_and_settlement_refuse_the_swing_ledger(self):
        with self.assertRaises(settle.SettlementError):
            writer.write_orders(
                SWING_LEDGER,
                ROOT / "stocks" / "paper" / "smallcap" / "rules.json",
                ROOT / "stocks" / "paper" / "smallcap" / "signals.json",
                at("2026-12-24T16:30:00-05:00"),
            )
        with self.assertRaises(settle.SettlementError):
            small_settle.settle_path(SWING_LEDGER, at("2026-12-24T16:30:00-05:00"))
        self.assertEqual(SWING_LEDGER.read_text(encoding="utf-8"), SWING_TEXT)


class WriterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.ledger = self.dir / "ledger.json"
        self.rules = self.dir / "rules.json"
        self.signals = self.dir / "signals.json"
        book = opening_book()
        self.ledger.write_text(json.dumps(book, indent=2) + "\n", encoding="utf-8")
        self.rules.write_text(json.dumps({
            "active": True,
            "defaults": {"minPriorClose": 5, "minMedianDollarVolume20": 5_000_000, "entryType": "next-open"},
            "rules": [{
                "id": "rule-a",
                "holdSessions": 5,
                "entryType": "next-open",
            }],
        }, indent=2) + "\n", encoding="utf-8")
        self.members = set(complete_sp500_list())
        write_sp500_test_cache()

    def tearDown(self):
        self.tmp.cleanup()

    def _write_signal(self, **overrides):
        signal = {
            "ruleId": "rule-a",
            "symbol": "XYZ",
            "signalDate": "2026-12-11",
            "stop": 9.0,
            "target": 12.0,
            "priorClose": 10.0,
            "medianDollarVolume20": 20_000_000,
        }
        signal.update(overrides)
        self.signals.write_text(json.dumps({"signals": [signal]}, indent=2) + "\n", encoding="utf-8")
        return signal

    def test_passing_signal_writes_a_rule_id_order(self):
        self._write_signal()
        bars = {"XYZ": history_bars("2026-12-14")}
        code, written = writer.write_orders(
            self.ledger, self.rules, self.signals, at("2026-12-11T16:30:00-05:00"),
            bars=bars, members=self.members,
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(written), 1)
        book = json.loads(self.ledger.read_text(encoding="utf-8"))
        order = book["workingOrders"][0]
        self.assertEqual(order["ruleId"], "rule-a")
        self.assertEqual(order["orderType"], "next-open")
        self.assertEqual(order["timeStopTradingDaysAfterFill"], 5)
        self.assertEqual(order["firstEligibleSession"], "2026-12-14")
        self.assertGreaterEqual(order["shares"], 1)
        self.assertEqual(SWING_LEDGER.read_text(encoding="utf-8"), SWING_TEXT)

    def test_limit_entry_is_accepted(self):
        self.rules.write_text(json.dumps({
            "active": True,
            "defaults": {"minPriorClose": 5, "minMedianDollarVolume20": 5_000_000},
            "rules": [{"id": "rule-a", "holdSessions": 4, "entryType": "limit"}],
        }) + "\n", encoding="utf-8")
        self._write_signal(entryType="limit", limitPrice=9.80)
        bars = {"XYZ": history_bars("2026-12-14")}
        _code, written = writer.write_orders(
            self.ledger, self.rules, self.signals, at("2026-12-11T16:30:00-05:00"),
            bars=bars, members=self.members,
        )
        self.assertEqual(written[0]["orderType"], "limit")
        self.assertEqual(written[0]["limitPrice"], 9.80)
        self.assertEqual(written[0]["timeStopTradingDaysAfterFill"], 4)

    def test_liquidity_default_blocks_cheap_or_thin_names(self):
        self._write_signal(priorClose=4.99)
        bars = {"XYZ": history_bars("2026-12-14", close=4.99)}
        _code, written = writer.write_orders(
            self.ledger, self.rules, self.signals, at("2026-12-11T16:30:00-05:00"),
            bars=bars, members=self.members,
        )
        self.assertEqual(written, [])
        self._write_signal(priorClose=10.0, medianDollarVolume20=4_999_999)
        _code, written = writer.write_orders(
            self.ledger, self.rules, self.signals, at("2026-12-11T16:30:00-05:00"),
            bars=bars, members=self.members,
        )
        self.assertEqual(written, [])

    def test_rule_can_override_liquidity_floors(self):
        self.rules.write_text(json.dumps({
            "active": True,
            "defaults": {"minPriorClose": 5, "minMedianDollarVolume20": 5_000_000},
            "rules": [{
                "id": "rule-a",
                "holdSessions": 3,
                "entryType": "next-open",
                "minPriorClose": 4,
                "minMedianDollarVolume20": 1_000_000,
            }],
        }) + "\n", encoding="utf-8")
        self._write_signal(priorClose=4.50, medianDollarVolume20=1_500_000, stop=4.00, target=5.50)
        bars = {"XYZ": history_bars("2026-12-14", close=4.50, volume=400_000)}
        _code, written = writer.write_orders(
            self.ledger, self.rules, self.signals, at("2026-12-11T16:30:00-05:00"),
            bars=bars, members=self.members,
        )
        self.assertEqual(len(written), 1)

    def test_hold_outside_1_to_10_is_rejected(self):
        self.rules.write_text(json.dumps({
            "active": True,
            "rules": [{"id": "rule-a", "holdSessions": 11, "entryType": "next-open"}],
        }) + "\n", encoding="utf-8")
        self._write_signal()
        bars = {"XYZ": history_bars("2026-12-14")}
        _code, written = writer.write_orders(
            self.ledger, self.rules, self.signals, at("2026-12-11T16:30:00-05:00"),
            bars=bars, members=self.members,
        )
        self.assertEqual(written, [])

    def test_missing_membership_or_cost_holds_the_entry(self):
        self._write_signal()
        bars = {"XYZ": history_bars("2026-12-14")}
        book = json.loads(self.ledger.read_text(encoding="utf-8"))
        book.pop("sp500Symbols", None)
        self.ledger.write_text(json.dumps(book, indent=2) + "\n", encoding="utf-8")
        spread_cost.reset_sp500_cache()
        missing = Path(tempfile.gettempdir()) / "mondo-smallcap-sp500-missing.json"
        if missing.exists():
            missing.unlink()
        _code, written = writer.write_orders(
            self.ledger, self.rules, self.signals, at("2026-12-11T16:30:00-05:00"),
            bars=bars, members=None,
        )
        self.assertEqual(written, [])
        short = {"XYZ": {"2026-12-11": bar(10, 10.4, 9.6, 10)}}
        _code, written = writer.write_orders(
            self.ledger, self.rules, self.signals, at("2026-12-11T16:30:00-05:00"),
            bars=short, members=self.members,
        )
        self.assertEqual(written, [])

    def test_adv_cap_limits_non_sp_shares(self):
        self._write_signal(medianDollarVolume20=5_000_000, priorClose=10.0)
        # 1% of $5M / $10 = 500 shares, but $1,000 cash only buys 100.
        # Use a cheaper stop distance so risk sizing wants more than cash/ADV.
        book = json.loads(self.ledger.read_text(encoding="utf-8"))
        book["balances"]["equity"] = 100000
        book["balances"]["cash"] = 100000
        book["balances"]["cashAvailable"] = 100000
        book["account"]["startingCash"] = 100000
        self.ledger.write_text(json.dumps(book, indent=2) + "\n", encoding="utf-8")
        bars = {"XYZ": history_bars("2026-12-14", volume=500_000)}
        _code, written = writer.write_orders(
            self.ledger, self.rules, self.signals, at("2026-12-11T16:30:00-05:00"),
            bars=bars, members=self.members,
        )
        self.assertEqual(len(written), 1)
        self.assertLessEqual(written[0]["shares"], 500)


class SettlementReuseTest(unittest.TestCase):
    def test_next_open_and_limit_fill_on_the_smallcap_book(self):
        book = opening_book()
        history = history_bars("2026-12-14")
        working_limit(book)
        filled, applied = small_settle.settle_smallcap_book(
            book, {"XYZ": history}, at("2026-12-14T16:30:00-05:00")
        )
        self.assertEqual(applied, ["2026-12-14"])
        self.assertEqual(filled["openPositions"][0]["entryPrice"], 10.00)
        self.assertEqual(filled["openPositions"][0]["ruleId"], "rule-a")
        self.assertEqual(filled["openPositions"][0]["costPath"], "small-cap")

        book = opening_book()
        working_limit(book, orderType="next-open")
        book["workingOrders"][0].pop("limitPrice", None)
        book["workingOrders"][0]["referencePrice"] = 10.00
        filled, _applied = small_settle.settle_smallcap_book(
            book, {"XYZ": history}, at("2026-12-14T16:30:00-05:00")
        )
        self.assertEqual(filled["openPositions"][0]["entryPrice"], 10.00)

    def test_missing_cost_holds_the_entry_and_does_not_hold_an_exit(self):
        book = opening_book()
        working_limit(book)
        held, applied = small_settle.settle_smallcap_book(
            book,
            {"XYZ": {"2026-12-14": bar(10.0, 10.4, 9.6, 10.0)}},
            at("2026-12-14T16:30:00-05:00"),
        )
        self.assertEqual(applied, ["2026-12-14"])
        self.assertEqual(held["openPositions"], [])
        self.assertTrue(settle.is_working(settle.latest_orders(held)[0]))

        filled, history = filled_position(opening_book())
        stop_day = "2026-12-15"
        bars = {"XYZ": dict(history)}
        bars["XYZ"][stop_day] = bar(9.50, 9.60, 8.90, 9.10)
        for day_key, quote in list(bars["XYZ"].items()):
            if day_key < stop_day:
                stripped = dict(quote)
                stripped.pop("volume", None)
                bars["XYZ"][day_key] = stripped
        stopped, _applied = small_settle.settle_smallcap_book(
            filled, bars, at("2026-12-15T16:30:00-05:00")
        )
        self.assertEqual(stopped["openPositions"], [])
        self.assertEqual(stopped["closedTrades"][0]["exitReason"], "stop")
        self.assertTrue(stopped["closedTrades"][0].get("costEstimated"))

    def test_smallcap_fill_does_not_write_the_swing_buy_feed_or_ledger(self):
        before = SWING_LEDGER.read_text(encoding="utf-8")
        book = opening_book()
        working_limit(book)
        small_settle.settle_smallcap_book(
            book, {"XYZ": history_bars("2026-12-14")}, at("2026-12-14T16:30:00-05:00")
        )
        self.assertEqual(SWING_LEDGER.read_text(encoding="utf-8"), before)


class HaltDelistReplayTest(unittest.TestCase):
    def test_halt_during_a_stop_trigger_does_not_fill(self):
        filled, history = filled_position(opening_book(), hold=5)
        halt_day = "2026-12-15"
        resume_day = "2026-12-16"
        bars = {"XYZ": dict(history)}
        # Halt bar's low is through the stop. A fill here would be assumed inside the halt.
        bars["XYZ"][halt_day] = bar(9.40, 9.50, 8.50, 8.80, volume=0)
        bars["XYZ"][resume_day] = bar(9.80, 10.10, 9.60, 9.90, volume=2_000_000)
        updated, applied = small_settle.settle_smallcap_book(
            filled, bars, at("2026-12-16T16:30:00-05:00")
        )
        self.assertEqual(applied, [halt_day, resume_day])
        self.assertEqual(len(updated["openPositions"]), 1)
        self.assertEqual(updated["closedTrades"], [])
        halt_events = [event for event in updated["events"] if event.get("type") == "halt"]
        self.assertTrue(halt_events)
        self.assertTrue(updated["openPositions"][0].get("halted") in (None, False))
        self.assertEqual(updated["openPositions"][0]["mark"], 9.90)

        # If the first tradable session still trades through the stop, the stop fills then.
        bars["XYZ"][resume_day] = bar(9.20, 9.30, 8.70, 8.90, volume=2_000_000)
        stopped, _applied = small_settle.settle_smallcap_book(
            filled, bars, at("2026-12-16T16:30:00-05:00")
        )
        self.assertEqual(stopped["openPositions"], [])
        self.assertEqual(stopped["closedTrades"][0]["exitReason"], "stop")
        self.assertEqual(stopped["closedTrades"][0]["exitPrice"], 9.00)
        self.assertTrue(str(stopped["closedTrades"][0]["exitAt"]).startswith(resume_day))

    def test_working_limit_does_not_fill_inside_a_halt(self):
        book = opening_book()
        working_limit(book)
        history = history_bars("2026-12-14")
        history["2026-12-14"] = bar(10.0, 10.2, 9.5, 9.8, volume=0)
        held, _applied = small_settle.settle_smallcap_book(
            book, {"XYZ": history}, at("2026-12-14T16:30:00-05:00")
        )
        self.assertEqual(held["openPositions"], [])
        self.assertTrue(settle.is_working(settle.latest_orders(held)[0]))

    def test_confirmed_delisting_exits_at_last_valid_price(self):
        filled, history = filled_position(opening_book(), hold=5)
        last_close = filled["openPositions"][0]["mark"]
        delist_day = "2026-12-15"
        bars = {"XYZ": dict(history)}
        updated, applied = small_settle.settle_smallcap_book(
            filled,
            bars,
            at("2026-12-15T16:30:00-05:00"),
            meta={"XYZ": {"delisted": True}},
        )
        self.assertEqual(applied, [delist_day])
        self.assertEqual(updated["openPositions"], [])
        trade = updated["closedTrades"][0]
        self.assertEqual(trade["exitReason"], "delist")
        self.assertEqual(trade["exitPrice"], last_close)
        self.assertTrue(trade["costEstimated"])
        self.assertTrue(trade["delistExit"])
        event = next(item for item in updated["events"] if item.get("delistExit"))
        self.assertTrue(event["costEstimated"])
        last_rate = filled["openPositions"][0].get("cost_side") or (
            filled["openPositions"][0]["costPerSidePct"] / 100.0
        )
        self.assertAlmostEqual(trade["costPerSidePct"], last_rate * 2 * 100, places=6)

    def test_missing_bars_gap_exits_after_named_constant(self):
        filled, history = filled_position(opening_book(), hold=8)
        last_close = filled["openPositions"][0]["mark"]
        bars = {"XYZ": dict(history)}
        # Five NYSE sessions with no bars: 15, 16, 17, 18, 21 Dec 2026.
        updated, applied = small_settle.settle_smallcap_book(
            filled, bars, at("2026-12-21T16:30:00-05:00")
        )
        self.assertEqual(applied[-1], "2026-12-21")
        self.assertEqual(len(applied), 5)
        self.assertEqual(updated["openPositions"], [])
        trade = updated["closedTrades"][0]
        self.assertTrue(trade["delistExit"])
        self.assertTrue(trade["costEstimated"])
        self.assertEqual(trade["exitPrice"], last_close)
        self.assertEqual(booklib.MISSING_BARS_GAP_SESSIONS, 5)
        halt_events = [event for event in updated["events"] if event.get("type") == "halt"]
        self.assertEqual(len(halt_events), 5)

    def test_time_stop_fires_on_the_first_tradable_session_after_a_halt(self):
        filled, history = filled_position(opening_book(), hold=2)
        # Fill 2026-12-14, hold 2 sessions: time stop due 2026-12-15.
        halt_day = "2026-12-15"
        resume_day = "2026-12-16"
        bars = {"XYZ": dict(history)}
        bars["XYZ"][halt_day] = bar(10.0, 10.2, 9.8, 10.0, volume=0)
        bars["XYZ"][resume_day] = bar(10.1, 10.3, 10.0, 10.2, volume=2_000_000)
        updated, applied = small_settle.settle_smallcap_book(
            filled, bars, at("2026-12-16T16:30:00-05:00")
        )
        self.assertEqual(applied, [halt_day, resume_day])
        self.assertEqual(updated["openPositions"], [])
        trade = updated["closedTrades"][0]
        self.assertEqual(trade["exitReason"], "time")
        self.assertEqual(trade["exitPrice"], 10.2)
        self.assertTrue(str(trade["exitAt"]).startswith(resume_day))

    def test_merge_prefers_the_source_that_still_shows_volume(self):
        yahoo = {"2026-12-15": bar(10, 10.2, 9.8, 10, volume=0)}
        alpaca = {"2026-12-15": bar(10, 10.2, 9.8, 10, volume=1500)}
        merged = booklib.merge_source_bars(yahoo, alpaca)
        self.assertEqual(merged["2026-12-15"]["volume"], 1500)
        self.assertFalse(booklib.suspected_halt(merged["2026-12-15"]))
        self.assertTrue(booklib.suspected_halt(yahoo["2026-12-15"]))
        self.assertTrue(booklib.suspected_halt(None))


class SwingIdentityTest(unittest.TestCase):
    def test_swing_ledger_bytes_are_untouched(self):
        self.assertEqual(SWING_LEDGER.read_text(encoding="utf-8"), SWING_TEXT)

    def test_aapl_buy_limit_replay_stays_on_the_large_cap_path(self):
        book = {
            "account": {"startingCash": 1000, "goalEquity": 1000000},
            "rules": {
                "costEffectiveFrom": "2026-12-14",
                "slippagePerSidePct": 0.05,
                "fillWindowTradingDays": 5,
                "timeStopTradingDays": 8,
            },
            "balances": {"cash": 1000, "cashReserved": 0, "cashAvailable": 1000, "equity": 1000},
            "workingOrders": [{
                "id": "paper-aapl",
                "status": "working",
                "side": "buy",
                "symbol": "AAPL",
                "name": "Apple",
                "orderType": "limit",
                "limitPrice": 46.65,
                "stop": 42.75,
                "target": 55.81,
                "shares": 20,
                "reservedCash": 933,
                "firstEligibleSession": "2026-12-14",
                "fillWindowTradingDays": 5,
                "timeStopTradingDaysAfterFill": 8,
            }],
            "openPositions": [],
            "closedTrades": [],
            "events": [],
        }
        write_sp500_test_cache("AAPL")
        filled, _applied = settle.settle_book(
            book,
            {"AAPL": {"2026-12-14": {"open": 48.20, "high": 49, "low": 46.10, "close": 47.55}}},
            at("2026-12-14T16:30:00-05:00"),
        )
        self.assertEqual(filled["openPositions"][0]["entryPrice"], 46.65)
        self.assertEqual(filled["openPositions"][0]["costPath"], "large-cap")
        self.assertEqual(filled["openPositions"][0]["costPerSidePct"], 0.05)
        self.assertEqual(filled["openPositions"][0]["entryCostUsd"], 0.47)


if __name__ == "__main__":
    unittest.main()
