#!/usr/bin/env python3
"""Fixture tests for the public paper-buy feed. No network."""

from __future__ import annotations

import inspect
import json
import os
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import buys_feed
import paper_settlement as settle
import update_crypto as crypto

ROOT = Path(__file__).resolve().parents[1]
FEED = ROOT / "stocks" / "buys.json"
LEDGER = ROOT / "stocks" / "day-trade" / "engine" / "ledger.json"
ENTRY_KEYS = ["book", "symbol", "side", "qty", "entry", "stop", "target", "at", "atEt"]
ROOT_KEYS = ["latestId", "latest", "recent"]
BLOCKED = ("E*TRADE", "ETRADE", "Royal Caribbean", "RCL", "Cody", "Brooks")


def pairs(text):
    return json.loads(text, object_pairs_hook=lambda obj: obj)


def keys_of(paired):
    return [key for key, _value in paired]


class BuyFeedTests(unittest.TestCase):
    def test_new_fill_updates_latest_and_caps_recent(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "buys.json"
            for index in range(1, 21):
                wrote = buys_feed.record_buy(
                    "day-trade", "AAA", "long", index, 10 + index, 9, 12, _at(index), path=path,
                )
                self.assertTrue(wrote)
            before = path.read_text(encoding="utf-8")
            wrote = buys_feed.record_buy(
                "day-trade", "AAA", "long", 21, 40, 39, 42, _at(21), path=path,
            )
            self.assertTrue(wrote)
            text = path.read_text(encoding="utf-8")
            self.assertNotEqual(text, before)
            payload = json.loads(text)
            self.assertEqual(payload["latestId"], "dt-2026-12-04-AAA-21")
            self.assertEqual(payload["latest"]["symbol"], "AAA")
            self.assertEqual(payload["latest"]["qty"], 21)
            self.assertEqual(len(payload["recent"]), 20)
            ids = [item["id"] for item in payload["recent"]]
            self.assertEqual(ids[0], "dt-2026-12-04-AAA-21")
            self.assertEqual(ids[-1], "dt-2026-12-04-AAA-2")
            self.assertNotIn("dt-2026-12-04-AAA-1", ids)
            stamps = [item["at"] for item in payload["recent"]]
            self.assertEqual(stamps, sorted(stamps, reverse=True))
            self.assertEqual(keys_of(pairs(text)), ROOT_KEYS)
            self.assertTrue(text.startswith('{\n  "latestId": '))
            self.assertNotIn("generatedAt", text)

    def test_rerun_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "buys.json"
            buys_feed.record_buy(
                "day-trade", "CPRT", "short", 35, 30.2549, 30.82, 29.1246,
                "2026-12-04T15:06:00Z", path=path,
            )
            first = path.read_bytes()
            wrote = buys_feed.record_buy(
                "day-trade", "CPRT", "short", 35, "30.2549", "30.82", "29.1246",
                "2026-12-04T10:06:00-05:00", path=path,
            )
            self.assertFalse(wrote)
            self.assertEqual(path.read_bytes(), first)

    def test_expired_and_unfilled_orders_are_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "buys.json"
            buys_feed.record_buy(
                "swing", "ZD", "long", 5, 46.65, 42.75, 55.81,
                "2026-11-11T21:05:00Z", path=path,
            )
            first = path.read_bytes()
            for status in ("expired", "unfilled", "working", "canceled"):
                wrote = buys_feed.record_buy(
                    "swing", "ZD", "long", 5, 46.65, 42.75, 55.81,
                    "2026-11-17T21:05:00Z", status=status, path=path,
                )
                self.assertFalse(wrote, status)
                self.assertEqual(path.read_bytes(), first)
            wrote = buys_feed.record_buy(
                "swing", "ZD", "long", 9, 46.65, 42.75, 55.81,
                "2026-11-18T21:05:00Z", filled=False, path=path,
            )
            self.assertFalse(wrote)
            self.assertEqual(path.read_bytes(), first)
            self.assertNotIn("2026-11-17", first.decode("utf-8"))

    def test_latest_id_stays_first(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "buys.json"
            buys_feed.record_buy(
                "crypto", "BTC", "buy", "0.25", "100.5", "90", None,
                "2026-12-04T15:00:00Z", path=path,
            )
            text = path.read_text(encoding="utf-8")
            root = pairs(text)
            self.assertEqual(keys_of(root), ROOT_KEYS)
            self.assertEqual(keys_of(root[1][1]), ENTRY_KEYS)
            self.assertEqual(keys_of(root[2][1][0]), ENTRY_KEYS + ["id"])
            self.assertLess(text.index('"latestId"'), text.index('"latest"'))
            self.assertLess(text.index('"latest"'), text.index('"recent"'))
            self.assertIn('"target": null', text)
            self.assertEqual(json.loads(text)["latestId"], "cr-2026-12-04-BTC-1")

    def test_same_day_counter_is_per_symbol(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "buys.json"
            buys_feed.record_buy(
                "day-trade", "DXCM", "long", 19, 72.076, 71.05, 74.1281,
                "2026-12-03T15:40:00Z", path=path,
            )
            buys_feed.record_buy(
                "day-trade", "HRL", "long", 65, 19.2096, 18.91, 19.8088,
                "2026-12-03T17:17:00Z", path=path,
            )
            buys_feed.record_buy(
                "day-trade", "HRL", "long", 10, 19.5, 19.1, 20.2,
                "2026-12-03T18:00:00Z", path=path,
            )
            payload = json.loads(path.read_text(encoding="utf-8"))
            ids = {item["symbol"]: item["id"] for item in payload["recent"] if item["qty"] != 10}
            self.assertEqual(ids["DXCM"], "dt-2026-12-03-DXCM-1")
            self.assertEqual(ids["HRL"], "dt-2026-12-03-HRL-1")
            self.assertEqual(payload["latestId"], "dt-2026-12-03-HRL-2")

    def test_blocked_names_are_left_out(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "buys.json"
            buys_feed.record_buy(
                "day-trade", "AAA", "long", 1, 10, 9, 12, "2026-12-04T15:00:00Z", path=path,
            )
            first = path.read_bytes()
            wrote = buys_feed.record_buy(
                "day-trade", "RCL", "long", 1, 10, 9, 12, "2026-12-04T16:00:00Z", path=path,
            )
            self.assertFalse(wrote)
            self.assertEqual(path.read_bytes(), first)
            self.assertNotIn("RCL", first.decode("utf-8"))

    def test_swing_fill_is_recorded_and_expiry_is_not(self):
        previous = os.environ.get("BUYS_FEED_PATH")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "buys.json"
            os.environ["BUYS_FEED_PATH"] = str(path)
            try:
                book = {"workingOrders": [], "openPositions": [], "events": []}
                order = {
                    "id": "paper-2026-11-10-ZD",
                    "status": "working",
                    "side": "buy",
                    "symbol": "ZD",
                    "shares": 5,
                    "limitPrice": 46.65,
                    "stop": 42.75,
                    "target": 55.81,
                }
                settle.apply_expiry(book, order, date(2026, 11, 17), "2026-11-17T16:05:00-05:00", 5)
                self.assertFalse(path.exists())
                self.assertNotIn("record_buy", inspect.getsource(settle.apply_expiry))
                self.assertIn("publish_fill", inspect.getsource(settle.apply_fill))
                self.assertIn("record_buy", inspect.getsource(settle.publish_fill))
                bar = {"open": 48.2, "high": 49, "low": 46.1, "close": 47.55}
                settle.apply_fill(
                    book, order, bar, date(2026, 11, 11), "2026-11-11T16:05:00-05:00", settle.to_cents("46.65"),
                )
                text = path.read_text(encoding="utf-8")
                payload = json.loads(text)
                self.assertEqual(payload["latestId"], "sw-2026-11-11-ZD-1")
                self.assertEqual(payload["latest"]["book"], "swing")
                self.assertEqual(payload["latest"]["side"], "long")
                self.assertEqual(payload["latest"]["qty"], 5)
                self.assertEqual(payload["latest"]["entry"], 46.65)
                self.assertEqual(payload["latest"]["at"], "2026-11-11T21:05:00Z")
                self.assertEqual(payload["latest"]["atEt"], "2026-11-11 16:05 ET")
                first = path.read_bytes()
                settle.apply_fill(
                    {"workingOrders": [], "openPositions": [], "events": []},
                    order, bar, date(2026, 11, 11), "2026-11-11T16:05:00-05:00", settle.to_cents("46.65"),
                )
                self.assertEqual(path.read_bytes(), first)
            finally:
                if previous is None:
                    os.environ.pop("BUYS_FEED_PATH", None)
                else:
                    os.environ["BUYS_FEED_PATH"] = previous

    def test_crypto_buy_is_recorded_and_an_unfilled_position_is_not(self):
        previous = os.environ.get("BUYS_FEED_PATH")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "buys.json"
            os.environ["BUYS_FEED_PATH"] = str(path)
            try:
                self.assertFalse(crypto.confirm_buy({"symbol": "BTC", "shares": "0.25"}))
                self.assertFalse(crypto.confirm_buy({
                    "symbol": "BTC", "status": "expired", "qty": "0.25",
                    "entry": "100", "stop": "90", "at": "2026-12-04T15:00:00Z",
                }))
                self.assertFalse(crypto.confirm_buy({
                    "symbol": "ETH", "status": "unfilled", "qty": "1",
                    "entry": "100", "stop": "90", "at": "2026-12-04T15:00:00Z",
                }))
                self.assertFalse(path.exists())
                self.assertIn("confirm_buy", inspect.getsource(crypto.refresh_path))
                self.assertTrue(crypto.confirm_buy({
                    "symbol": "BTC", "status": "filled", "qty": "0.25",
                    "entry": "100.5", "stop": "90", "target": None,
                    "at": "2026-12-04T15:00:00Z",
                }))
                payload = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(payload["latest"]["book"], "crypto")
                self.assertEqual(payload["latest"]["side"], "buy")
                self.assertEqual(payload["latestId"], "cr-2026-12-04-BTC-1")
                first = path.read_bytes()
                self.assertFalse(crypto.confirm_buy({
                    "symbol": "BTC", "status": "filled", "qty": "0.25",
                    "entry": "100.5", "stop": "90", "at": "2026-12-04T15:00:00Z",
                }))
                self.assertEqual(path.read_bytes(), first)
            finally:
                if previous is None:
                    os.environ.pop("BUYS_FEED_PATH", None)
                else:
                    os.environ["BUYS_FEED_PATH"] = previous

    def test_day_trade_records_only_the_entry(self):
        text = (ROOT / "stocks" / "day-trade" / "engine" / "scripts" / "intraday_step.py").read_text(encoding="utf-8")
        self.assertEqual(text.count("record_buy"), 1)
        self.assertIn("_record_entry(p)", text)
        self.assertNotIn(".rerun", text)
        scripts = Path(__file__).resolve().parent
        located = (ROOT / "stocks" / "day-trade" / "engine" / "scripts").joinpath(
            os.pardir, os.pardir, os.pardir, os.pardir, "scripts", "buys_feed.py",
        ).resolve()
        self.assertEqual(located, scripts / "buys_feed.py")

    def test_seed_is_the_real_entry_fills(self):
        ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
        events = [event for event in ledger["events"] if event.get("type") == "entry"]
        events.sort(key=lambda event: event["at"])
        self.assertEqual(
            [event["symbol"] for event in events],
            ["CPRT", "DXCM", "HRL", "DOCU", "HRB", "COLD", "TDS"],
        )
        self.assertEqual(events[0]["at"], "2026-12-01T10:06:00-05:00")
        self.assertEqual(events[1]["at"], "2026-12-03T10:40:00-05:00")
        self.assertEqual(events[2]["at"], "2026-12-03T12:17:00-05:00")
        closed = {trade["symbol"]: trade for trade in ledger["closedTrades"]}
        self.assertNotEqual(events[1]["stop"], closed["DXCM"]["stop"])
        self.assertNotEqual(events[2]["stop"], closed["HRL"]["stop"])
        swing = json.loads((ROOT / "stocks" / "paper" / "ledger.json").read_text(encoding="utf-8"))
        self.assertEqual([event["type"] for event in swing["events"] if event.get("type") == "fill"], [])
        self.assertEqual(swing["openPositions"], [])
        self.assertEqual(swing["closedTrades"], [])
        sleeve = json.loads((ROOT / "stocks" / "crypto.json").read_text(encoding="utf-8"))["sleeve"]
        self.assertEqual(sleeve["positions"], [])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "buys.json"
            for event in events:
                buys_feed.record_buy(
                    "day-trade", event["symbol"], event["side"], event["qty"], event["price"],
                    event["stop"], event["target"], event["at"], path=path,
                )
            built = path.read_bytes()
            self.assertEqual(built, FEED.read_bytes())
            for event in events:
                self.assertFalse(buys_feed.record_buy(
                    "day-trade", event["symbol"], event["side"], event["qty"], event["price"],
                    event["stop"], event["target"], event["at"], path=path,
                ))
            self.assertEqual(path.read_bytes(), built)
        text = FEED.read_text(encoding="utf-8")
        payload = json.loads(text, parse_float=Decimal)
        self.assertEqual(keys_of(pairs(text)), ROOT_KEYS)
        self.assertEqual(payload["latestId"], "dt-2026-12-07-TDS-1")
        self.assertEqual(
            [item["symbol"] for item in payload["recent"]],
            ["TDS", "COLD", "HRB", "DOCU", "HRL", "DXCM", "CPRT"],
        )
        self.assertEqual([item["id"] for item in payload["recent"]], [
            "dt-2026-12-07-TDS-1",
            "dt-2026-12-07-COLD-1",
            "dt-2026-12-04-HRB-1",
            "dt-2026-12-04-DOCU-1",
            "dt-2026-12-03-HRL-1",
            "dt-2026-12-03-DXCM-1",
            "dt-2026-12-01-CPRT-1",
        ])
        by_symbol = {item["symbol"]: item for item in payload["recent"]}

        def num(value):
            return buys_feed._number_text(value)

        self.assertEqual(by_symbol["TDS"]["at"], "2026-12-07T14:41:00Z")
        self.assertEqual(by_symbol["TDS"]["atEt"], "2026-12-07 09:41 ET")
        self.assertEqual(by_symbol["TDS"]["side"], "short")
        self.assertEqual(num(by_symbol["TDS"]["qty"]), "25")
        self.assertEqual(num(by_symbol["TDS"]["entry"]), "35.907")
        self.assertEqual(by_symbol["COLD"]["at"], "2026-12-07T14:40:00Z")
        self.assertEqual(by_symbol["COLD"]["atEt"], "2026-12-07 09:40 ET")
        self.assertEqual(by_symbol["COLD"]["side"], "short")
        self.assertEqual(num(by_symbol["COLD"]["qty"]), "83")
        self.assertEqual(num(by_symbol["COLD"]["entry"]), "16.3218")
        self.assertEqual(by_symbol["HRB"]["at"], "2026-12-04T16:40:00Z")
        self.assertEqual(by_symbol["HRB"]["atEt"], "2026-12-04 11:40 ET")
        self.assertEqual(by_symbol["HRB"]["side"], "long")
        self.assertEqual(num(by_symbol["HRB"]["qty"]), "58")
        self.assertEqual(by_symbol["DOCU"]["side"], "short")
        self.assertEqual(by_symbol["DOCU"]["at"], "2026-12-04T16:01:00Z")
        self.assertEqual(by_symbol["DOCU"]["atEt"], "2026-12-04 11:01 ET")
        self.assertEqual(by_symbol["HRL"]["at"], "2026-12-03T17:17:00Z")
        self.assertEqual(by_symbol["HRL"]["atEt"], "2026-12-03 12:17 ET")
        self.assertEqual(by_symbol["HRL"]["side"], "long")
        self.assertEqual(num(by_symbol["HRL"]["qty"]), "65")
        self.assertEqual(num(by_symbol["HRL"]["entry"]), "19.2096")
        self.assertEqual(num(by_symbol["HRL"]["stop"]), "18.91")
        self.assertEqual(num(by_symbol["HRL"]["target"]), "19.8088")
        self.assertEqual(by_symbol["DXCM"]["at"], "2026-12-03T15:40:00Z")
        self.assertEqual(by_symbol["DXCM"]["atEt"], "2026-12-03 10:40 ET")
        self.assertEqual(num(by_symbol["DXCM"]["stop"]), "71.05")
        self.assertEqual(num(by_symbol["DXCM"]["entry"]), "72.076")
        self.assertNotEqual(num(by_symbol["DXCM"]["stop"]), num(closed["DXCM"]["stop"]))
        self.assertEqual(by_symbol["CPRT"]["side"], "short")
        self.assertEqual(by_symbol["CPRT"]["at"], "2026-12-01T15:06:00Z")
        self.assertEqual(by_symbol["CPRT"]["atEt"], "2026-12-01 10:06 ET")
        self.assertEqual(num(by_symbol["CPRT"]["qty"]), "35")
        self.assertEqual(num(by_symbol["CPRT"]["entry"]), "30.2549")
        self.assertNotIn("generatedAt", text)
        self.assertNotIn("ZD", text)
        self.assertNotIn('"book": "swing"', text)
        self.assertNotIn('"book": "crypto"', text)
        for word in BLOCKED:
            self.assertNotIn(word, text)

    def test_workflows_commit_the_feed_outside_the_rerun_marker(self):
        expected = {
            "paper-settlement.yml": "git add stocks/paper/ledger.json stocks/buys.json",
            "crypto-refresh.yml": "git add stocks/crypto.json stocks/buys.json",
            "day-trade.yml": "git add stocks/day-trade/book.json stocks/day-trade/engine stocks/buys.json",
        }
        for name, line in expected.items():
            text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            adds = [item.strip() for item in text.splitlines() if item.strip().startswith("git add")]
            self.assertIn(line, adds, name)
            self.assertNotIn("git add -A", text)
            self.assertNotIn("git add .", text)
            self.assertNotIn("git add stocks/.rerun", text)
            self.assertNotIn("stocks/.rerun/", "\n".join(adds))


def _at(index):
    return f"2026-12-04T15:{index:02d}:00Z"


if __name__ == "__main__":
    unittest.main()
