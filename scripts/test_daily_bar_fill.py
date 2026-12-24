#!/usr/bin/env python3
"""Missing daily-session fallback. Mocked bars only. No network."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path
from contextlib import redirect_stdout
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))

import daily_bar_fill as fill
import data_freshness as freshness

EASTERN = ZoneInfo("America/New_York")
NOW = datetime(2026, 12, 23, 9, 5, tzinfo=EASTERN)
SESSION = datetime(2026, 12, 22, 9, 30, tzinfo=EASTERN)


def at_open(day, hour=9, minute=30):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=EASTERN)


def daily(day, close=100.0, volume=1_000_000):
    stamp = at_open(day)
    return {
        "time": int(stamp.timestamp()),
        "open": close - 1,
        "high": close + 1,
        "low": close - 2,
        "close": close,
        "volume": volume,
    }


def minute_bar(moment, opened, high, low, close, volume):
    return {
        "time": int(moment.timestamp()),
        "dt": moment,
        "open": opened,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
        "o": opened,
        "h": high,
        "l": low,
        "c": close,
        "v": volume,
        "t": int(moment.timestamp()),
    }


def session_minutes(day, *, close_hour=16, close_minute=0, skip_after=None):
    start = at_open(day)
    end = datetime(day.year, day.month, day.day, close_hour, close_minute, tzinfo=EASTERN)
    bars = []
    moment = start
    index = 0
    while moment < end:
        if skip_after is not None and moment >= skip_after:
            break
        opened, high, low, close, volume = 10.1, 10.4, 9.8, 10.2, 1000 + index
        if index == 0:
            opened, high, low, close, volume = 10.0, 10.4, 9.8, 10.2, 1500
        bars.append(minute_bar(moment, opened, high, low, close, volume))
        moment += timedelta(minutes=1)
        index += 1
    session_bars = list(bars)
    if session_bars:
        last = session_bars[-1]
        last["open"] = 11.0
        last["o"] = 11.0
        last["high"] = 12.5
        last["h"] = 12.5
        last["low"] = 9.5
        last["l"] = 9.5
        last["close"] = 11.25
        last["c"] = 11.25
        last["volume"] = 2500
        last["v"] = 2500
        mid = session_bars[len(session_bars) // 2]
        mid["high"] = 13.0
        mid["h"] = 13.0
        mid["low"] = 9.0
        mid["l"] = 9.0
    # Premarket and after-hours prints must not enter the daily bar.
    bars.insert(0, minute_bar(start - timedelta(minutes=15), 50, 51, 49, 50.5, 9_999_999))
    bars.append(minute_bar(end, 40, 41, 39, 40.5, 8_888_888))
    bars.append(minute_bar(end + timedelta(minutes=30), 41, 42, 40, 41.5, 7_777_777))
    return bars


class DailyBarFillTest(unittest.TestCase):
    def setUp(self):
        fill.reset_fill_state()

    def tearDown(self):
        fill.reset_fill_state()

    def yahoo_through_dec_21(self):
        days = [
            datetime(2026, 12, 17).date(),
            datetime(2026, 12, 18).date(),
            datetime(2026, 12, 21).date(),
        ]
        return [daily(day, close=100 + index) for index, day in enumerate(days)]

    def test_alpaca_sip_fills_missing_dec_22(self):
        yahoo = self.yahoo_through_dec_21()
        alpaca_bar = {
            "time": int(SESSION.timestamp()),
            "open": 20.0,
            "high": 22.0,
            "low": 19.5,
            "close": 21.5,
            "volume": 3_333_333,
            "barDate": "2026-12-22",
        }

        def alpaca_fetch(symbol, day):
            self.assertEqual(symbol, "SPY")
            self.assertEqual(day.isoformat(), "2026-12-22")
            return [alpaca_bar]

        def yahoo_minutes(_symbol):
            raise AssertionError("Yahoo 1m should not be used when Alpaca SIP has the session")

        buf = StringIO()
        with redirect_stdout(buf):
            filled = fill.fill_missing_daily_bars(
                "SPY",
                yahoo,
                NOW,
                alpaca_fetch=alpaca_fetch,
                yahoo_minute_fetch=yahoo_minutes,
            )
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-22")
        self.assertEqual(filled[-1]["open"], 20.0)
        self.assertEqual(filled[-1]["high"], 22.0)
        self.assertEqual(filled[-1]["low"], 19.5)
        self.assertEqual(filled[-1]["close"], 21.5)
        self.assertEqual(filled[-1]["volume"], 3_333_333)
        self.assertEqual(filled[-2]["close"], yahoo[-1]["close"])
        self.assertIn("daily bar 2026-12-22 SPY filled from alpaca-sip", buf.getvalue())
        freshness.gate_daily_bars(filled, NOW, label="SPY")

    def test_yahoo_1m_fills_missing_dec_22_with_regular_session_ohlcv(self):
        yahoo = self.yahoo_through_dec_21()
        minutes = session_minutes(datetime(2026, 12, 22).date())

        def alpaca_fetch(_symbol, _day):
            return []

        buf = StringIO()
        with redirect_stdout(buf):
            filled = fill.fill_missing_daily_bars(
                "SPY",
                yahoo,
                NOW,
                alpaca_fetch=alpaca_fetch,
                yahoo_minute_fetch=lambda _symbol: minutes,
            )
        expected_volume = sum(
            bar["volume"]
            for bar in minutes
            if SESSION <= bar["dt"] < datetime(2026, 12, 22, 16, 0, tzinfo=EASTERN)
        )
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-22")
        self.assertEqual(filled[-1]["open"], 10.0)
        self.assertEqual(filled[-1]["high"], 13.0)
        self.assertEqual(filled[-1]["low"], 9.0)
        self.assertEqual(filled[-1]["close"], 11.25)
        self.assertEqual(filled[-1]["volume"], expected_volume)
        self.assertNotEqual(filled[-1]["volume"], 9_999_999)
        self.assertIn("daily bar 2026-12-22 SPY filled from yahoo-1m", buf.getvalue())
        freshness.gate_daily_bars(filled, NOW, label="SPY")
        print("Dec 22 filled from aggregated Yahoo 1m bars:", filled[-1], flush=True)

    def test_neither_source_leaves_gate_fail_closed(self):
        yahoo = self.yahoo_through_dec_21()

        def alpaca_fetch(_symbol, _day):
            return []

        buf = StringIO()
        with redirect_stdout(buf):
            filled = fill.fill_missing_daily_bars(
                "SPY",
                yahoo,
                NOW,
                alpaca_fetch=alpaca_fetch,
                yahoo_minute_fetch=lambda _symbol: [],
            )
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-21")
        self.assertEqual(len(filled), len(yahoo))
        self.assertIn(
            "daily bar 2026-12-22 SPY unfilled: alpaca-sip ok bars=0 latest=none; yahoo-1m ok bars=0 latest=none",
            buf.getvalue(),
        )
        with self.assertRaises(freshness.FreshnessError) as caught:
            freshness.gate_daily_bars(filled, NOW, label="SPY")
        self.assertIn("older than expected session 2026-12-22", str(caught.exception))

    def test_incomplete_1m_session_is_not_accepted(self):
        yahoo = self.yahoo_through_dec_21()
        noon = datetime(2026, 12, 22, 12, 0, tzinfo=EASTERN)
        minutes = session_minutes(datetime(2026, 12, 22).date(), skip_after=noon)
        filled = fill.fill_missing_daily_bars(
            "QQQ",
            yahoo,
            NOW,
            alpaca_fetch=lambda *_args: [],
            yahoo_minute_fetch=lambda _symbol: minutes,
        )
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-21")
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_daily_bars(filled, NOW, label="QQQ")

    def test_early_close_aggregates_through_1pm_only(self):
        day = datetime(2026, 12, 24).date()
        minutes = session_minutes(day, close_hour=13, close_minute=0)
        # A 15:59 print is after the early close and must be ignored.
        minutes.append(minute_bar(datetime(2026, 12, 24, 15, 59, tzinfo=EASTERN), 80, 90, 70, 85, 5_000_000))
        bar = fill.aggregate_session_bar(minutes, day)
        self.assertIsNotNone(bar)
        self.assertEqual(bar["open"], 10.0)
        self.assertEqual(bar["high"], 13.0)
        self.assertEqual(bar["low"], 9.0)
        self.assertEqual(bar["close"], 11.25)
        session_volume = sum(
            item["volume"]
            for item in minutes
            if datetime(2026, 12, 24, 9, 30, tzinfo=EASTERN)
            <= item["dt"]
            < datetime(2026, 12, 24, 13, 0, tzinfo=EASTERN)
        )
        self.assertEqual(bar["volume"], session_volume)
        after_early = datetime(2026, 12, 24, 14, 0, tzinfo=EASTERN)
        self.assertEqual(freshness.expected_stock_session(after_early).isoformat(), "2026-12-24")
        before_ready = datetime(2026, 12, 24, 13, 0, tzinfo=EASTERN)
        self.assertEqual(freshness.expected_stock_session(before_ready).isoformat(), "2026-12-23")
        self.assertEqual(fill.session_close_minutes(day), 13 * 60)
        kept = fill.regular_session_minutes(minutes, day)
        self.assertTrue(kept)
        self.assertLess(kept[-1][0], datetime(2026, 12, 24, 13, 0, tzinfo=EASTERN))
        self.assertGreaterEqual(kept[-1][0], datetime(2026, 12, 24, 12, 55, tzinfo=EASTERN))

        yahoo = self.yahoo_through_dec_21() + [
            daily(datetime(2026, 12, 22).date(), close=103),
            daily(datetime(2026, 12, 23).date(), close=104),
        ]
        filled = fill.fill_missing_daily_bars(
            "SPY",
            yahoo,
            after_early,
            alpaca_fetch=lambda *_args: [],
            yahoo_minute_fetch=lambda _symbol: minutes,
        )
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-24")
        self.assertEqual(filled[-1]["close"], 11.25)
        self.assertEqual(filled[-1]["volume"], session_volume)
        freshness.gate_daily_bars(filled, after_early, label="SPY")

    def test_dec_24_fill_completes_at_1pm_without_later_bars(self):
        now = datetime(2026, 12, 24, 14, 0, tzinfo=EASTERN)
        day = datetime(2026, 12, 24).date()
        yahoo = [
            daily(datetime(2026, 12, 22).date(), close=100),
            daily(datetime(2026, 12, 23).date(), close=101),
        ]
        opened, closed = fill.session_bounds(day)
        self.assertEqual(closed, datetime(2026, 12, 24, 13, 0, tzinfo=EASTERN))
        self.assertEqual(opened, datetime(2026, 12, 24, 9, 30, tzinfo=EASTERN))
        minutes = [
            bar for bar in session_minutes(day, close_hour=13, close_minute=0)
            if bar["dt"] < closed
        ]
        self.assertTrue(minutes)
        self.assertLess(minutes[-1]["dt"], closed)
        self.assertFalse(any(bar["dt"] >= closed for bar in minutes))
        buf = StringIO()
        with redirect_stdout(buf):
            filled = fill.fill_missing_daily_bars(
                "SPY",
                yahoo,
                now,
                alpaca_fetch=lambda *_args: [],
                yahoo_minute_fetch=lambda _symbol: minutes,
            )
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-24")
        self.assertEqual(filled[-1]["close"], 11.25)
        self.assertIn("daily bar 2026-12-24 SPY filled from yahoo-1m", buf.getvalue())
        freshness.gate_daily_bars(filled, now, label="SPY")
        short = [bar for bar in minutes if bar["dt"] < datetime(2026, 12, 24, 12, 30, tzinfo=EASTERN)]
        self.assertIsNone(fill.aggregate_session_bar(short, day))

    def test_class_share_symbols_map_yahoo_hyphen_to_alpaca_dot(self):
        import alpaca_data

        self.assertEqual(alpaca_data.to_alpaca_equity("UHAL-B"), "UHAL.B")
        self.assertEqual(alpaca_data.to_alpaca_equity("BRK-B"), "BRK.B")
        self.assertEqual(alpaca_data.to_yahoo_equity("UHAL.B"), "UHAL-B")
        saved = {
            name: os.environ.get(name)
            for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")
        }
        os.environ["ALPACA_API_KEY_ID"] = "TESTALPACAKEY000111222"
        os.environ["ALPACA_API_SECRET_KEY"] = "TESTALPACASECRET333444555"
        alpaca_data.reset()
        seen = []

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
            def open(self, request, timeout=30):
                seen.append(request.full_url)
                body = {
                    "bars": {
                        "UHAL.B": [{
                            "t": "2026-12-22T05:00:00Z",
                            "o": 70.0,
                            "h": 72.0,
                            "l": 69.5,
                            "c": 71.25,
                            "v": 180000,
                        }],
                        "BRK.B": [{
                            "t": "2026-12-22T05:00:00Z",
                            "o": 500.0,
                            "h": 505.0,
                            "l": 498.0,
                            "c": 502.5,
                            "v": 220000,
                        }],
                    }
                }
                return Response(json.dumps(body).encode())

        try:
            found = alpaca_data.sip_daily_bars_multi(
                ["UHAL-B", "BRK-B"],
                datetime(2026, 12, 22, 5, 0, tzinfo=EASTERN),
                datetime(2026, 12, 24, 5, 0, tzinfo=EASTERN),
                opener=Opener(),
                pause=lambda _seconds: None,
            )
            fill.prefetch_sip_daily(["UHAL-B", "BRK-B"], NOW, budget_seconds=30, opener=Opener(), pause=lambda _seconds: None)
            filled = fill.fill_missing_daily_bars(
                "UHAL-B",
                self.yahoo_through_dec_21(),
                NOW,
                yahoo_minute_fetch=lambda _symbol: (_ for _ in ()).throw(
                    AssertionError("Yahoo 1m should not run when SIP returned UHAL.B")
                ),
            )
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            alpaca_data.reset()
        self.assertTrue(seen)
        self.assertTrue(any("UHAL.B" in url and "BRK.B" in url and "feed=sip" in url for url in seen), seen)
        self.assertNotIn("UHAL-B", "".join(seen))
        self.assertEqual(found["UHAL-B"][0]["close"], 71.25)
        self.assertEqual(found["BRK-B"][0]["close"], 502.5)
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-22")
        self.assertEqual(filled[-1]["close"], 71.25)
        freshness.gate_daily_bars(filled, NOW, label="UHAL-B")

    def test_absent_alpaca_keys_skip_sip_quietly(self):
        import os
        import alpaca_data

        saved = {name: os.environ.pop(name, None) for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")}
        alpaca_data.reset()
        yahoo = self.yahoo_through_dec_21()
        minutes = session_minutes(datetime(2026, 12, 22).date())
        buf = StringIO()
        try:
            with redirect_stdout(buf):
                filled = fill.fill_missing_daily_bars(
                    "AAPL",
                    yahoo,
                    NOW,
                    yahoo_minute_fetch=lambda _symbol: minutes,
                )
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            alpaca_data.reset()
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-22")
        output = buf.getvalue()
        self.assertIn("daily bar 2026-12-22 AAPL filled from yahoo-1m", output)
        self.assertNotIn("ALPACA_API_KEY_ID", output)
        self.assertNotIn("ALPACA_API_SECRET_KEY", output)

    def test_trade_and_settlement_shapes_fill_dec_22(self):
        trade = []
        for bar in self.yahoo_through_dec_21():
            stamp = bar["time"]
            trade.append({
                "t": stamp,
                "dt": datetime.fromtimestamp(stamp, EASTERN),
                "o": bar["open"],
                "h": bar["high"],
                "l": bar["low"],
                "c": bar["close"],
                "v": bar["volume"],
            })
        minutes = session_minutes(datetime(2026, 12, 22).date())
        filled_trade = fill.fill_trade_daily_bars(
            "MSFT",
            trade,
            NOW,
            alpaca_fetch=lambda *_args: [],
            yahoo_minute_fetch=lambda _symbol: minutes,
        )
        self.assertEqual(filled_trade[-1]["dt"].date().isoformat(), "2026-12-22")
        self.assertEqual(filled_trade[-1]["c"], 11.25)

        settlement = {
            "2026-12-18": {"open": 10, "high": 11, "low": 9, "close": 10.5},
            "2026-12-21": {"open": 10, "high": 11, "low": 9, "close": 10.5},
        }
        filled_settle = fill.fill_settlement_bars(
            "AAPL",
            settlement,
            NOW,
            alpaca_fetch=lambda *_args: [],
            yahoo_minute_fetch=lambda _symbol: minutes,
        )
        self.assertIn("2026-12-22", filled_settle)
        self.assertEqual(filled_settle["2026-12-22"]["close"], 11.25)
        freshness.gate_ledger_marks(
            {"positions": [{"symbol": "AAPL", "status": "open"}], "workingOrders": []},
            {"AAPL": filled_settle},
            NOW,
        )

    def test_batched_sip_fills_nni_and_ibcp_for_dec_22(self):
        import alpaca_data

        saved = {
            name: os.environ.get(name)
            for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")
        }
        os.environ["ALPACA_API_KEY_ID"] = "TESTALPACAKEY000111222"
        os.environ["ALPACA_API_SECRET_KEY"] = "TESTALPACASECRET333444555"
        alpaca_data.reset()
        calls = []

        def fake_multi(symbols, start, end, opener=None, pause=None, rng=None, deadline=None, errors=None, raise_on_error=False):
            calls.append(list(symbols))
            bar = {
                "time": int(SESSION.timestamp()),
                "open": 20.0,
                "high": 22.0,
                "low": 19.5,
                "close": 21.5,
                "volume": 1_250_000,
                "barDate": "2026-12-22",
            }
            return {symbol: [dict(bar)] for symbol in symbols}

        original = alpaca_data.sip_daily_bars_multi
        alpaca_data.sip_daily_bars_multi = fake_multi
        try:
            fill.prefetch_sip_daily(["NNI", "IBCP"], NOW, budget_seconds=30)
            buf = StringIO()
            with redirect_stdout(buf):
                nni = fill.fill_missing_daily_bars(
                    "NNI",
                    self.yahoo_through_dec_21(),
                    NOW,
                    yahoo_minute_fetch=lambda _symbol: (_ for _ in ()).throw(
                        AssertionError("Yahoo 1m should not run after a batched SIP fill")
                    ),
                )
                ibcp = fill.fill_missing_daily_bars(
                    "IBCP",
                    self.yahoo_through_dec_21(),
                    NOW,
                    yahoo_minute_fetch=lambda _symbol: (_ for _ in ()).throw(
                        AssertionError("Yahoo 1m should not run after a batched SIP fill")
                    ),
                )
        finally:
            alpaca_data.sip_daily_bars_multi = original
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            alpaca_data.reset()
        self.assertEqual(calls, [["NNI", "IBCP"]])
        self.assertEqual(fill.last_session_day(nni).isoformat(), "2026-12-22")
        self.assertEqual(fill.last_session_day(ibcp).isoformat(), "2026-12-22")
        self.assertEqual(nni[-1]["close"], 21.5)
        self.assertEqual(ibcp[-1]["volume"], 1_250_000)
        output = buf.getvalue()
        self.assertIn("daily bar 2026-12-22 NNI filled from alpaca-sip", output)
        self.assertIn("daily bar 2026-12-22 IBCP filled from alpaca-sip", output)
        freshness.gate_daily_bars(nni, NOW, label="NNI")
        freshness.gate_daily_bars(ibcp, NOW, label="IBCP")

    def test_unfilled_nni_logs_sources_and_caps_stale_fill(self):
        yahoo = self.yahoo_through_dec_21()
        buf = StringIO()
        with redirect_stdout(buf):
            filled = fill.fill_missing_daily_bars(
                "NNI",
                yahoo,
                NOW,
                alpaca_fetch=lambda *_args: [],
                yahoo_minute_fetch=lambda _symbol: [],
            )
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-21")
        line = buf.getvalue()
        self.assertIn("daily bar 2026-12-22 NNI unfilled:", line)
        self.assertIn("alpaca-sip ok bars=0 latest=none", line)
        self.assertIn("yahoo-1m ok bars=0 latest=none", line)
        self.assertNotIn("TESTALPACAKEY", line)
        diagnostics = fill.fill_diagnostics()
        self.assertEqual(diagnostics["missed"], 1)
        self.assertEqual(diagnostics["samples"][0]["symbol"], "NNI")
        self.assertEqual(diagnostics["samples"][0]["day"], "2026-12-22")
        self.assertEqual(diagnostics["samples"][0]["alpacaSip"]["bars"], 0)
        self.assertEqual(diagnostics["samples"][0]["yahoo1m"]["bars"], 0)

        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "update_oversold_stocks_fill",
            Path(__file__).resolve().parent / "update-oversold-stocks.py",
        )
        screener = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(screener)

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "oversold.json"
            path.write_text(json.dumps({"stocks": [{"symbol": "NNI", "barDate": "2026-12-22"}]}) + "\n", encoding="utf-8")
            original = screener.OUT_PATH
            screener.OUT_PATH = path
            try:
                screener.refuse_publish("NNI barDate 2026-12-21 is older than expected session 2026-12-22")
            finally:
                screener.OUT_PATH = original
            saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(saved["stale"])
        self.assertIn("NNI barDate 2026-12-21", saved["staleReason"])
        self.assertEqual(saved["staleFill"]["samples"][0]["symbol"], "NNI")
        self.assertNotIn("TESTALPACAKEY", json.dumps(saved["staleFill"]))
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_daily_bars(filled, NOW, label="NNI")

    def test_missing_creds_and_minute_timeout_are_diagnosed(self):
        import alpaca_data

        saved = {
            name: os.environ.pop(name, None)
            for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")
        }
        alpaca_data.reset()
        yahoo = self.yahoo_through_dec_21()
        try:
            fill.prefetch_sip_daily(["IBCP"], NOW, budget_seconds=5)
            fill._minute_started = 0
            fill._minute_deadline = 0
            buf = StringIO()
            with redirect_stdout(buf):
                filled = fill.fill_missing_daily_bars("IBCP", yahoo, NOW)
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            alpaca_data.reset()
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-21")
        line = buf.getvalue()
        self.assertIn("daily bar 2026-12-22 IBCP unfilled:", line)
        self.assertIn("alpaca-sip creds missing bars=0 latest=none", line)
        self.assertIn("yahoo-1m timeout bars=0 latest=none", line)
        sample = fill.fill_diagnostics()["samples"][0]
        self.assertTrue(sample["alpacaSip"]["credsMissing"])
        self.assertEqual(sample["yahoo1m"]["status"], "timeout")
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_stock_rows(
                [{"symbol": "IBCP", "price": 10.0, "barDate": "2026-12-21", "series": {"c": [10.0]}}],
                NOW,
            )

    def test_class_share_yahoo_symbol_fills_from_batched_sip(self):
        import alpaca_data

        saved = {
            name: os.environ.get(name)
            for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")
        }
        os.environ["ALPACA_API_KEY_ID"] = "TESTALPACAKEY000111222"
        os.environ["ALPACA_API_SECRET_KEY"] = "TESTALPACASECRET333444555"
        alpaca_data.reset()
        asked = []

        def fake_multi(symbols, start, end, opener=None, pause=None, rng=None, deadline=None, errors=None, raise_on_error=False):
            asked.append(list(symbols))
            bar = {
                "time": int(SESSION.timestamp()),
                "open": 44.0,
                "high": 45.0,
                "low": 43.5,
                "close": 44.5,
                "volume": 800_000,
                "barDate": "2026-12-22",
            }
            return {symbol: [dict(bar)] for symbol in symbols}

        original = alpaca_data.sip_daily_bars_multi
        alpaca_data.sip_daily_bars_multi = fake_multi
        try:
            fill.prefetch_sip_daily(["UHAL-B", "BRK-B"], NOW, budget_seconds=30)
            filled = fill.fill_missing_daily_bars(
                "UHAL-B",
                self.yahoo_through_dec_21(),
                NOW,
                yahoo_minute_fetch=lambda _symbol: (_ for _ in ()).throw(
                    AssertionError("Yahoo 1m should not run after a class-share SIP fill")
                ),
            )
        finally:
            alpaca_data.sip_daily_bars_multi = original
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            alpaca_data.reset()
        self.assertEqual(asked, [["UHAL-B", "BRK-B"]])
        self.assertEqual(alpaca_data.to_alpaca_equity("UHAL-B"), "UHAL.B")
        self.assertEqual(alpaca_data.to_alpaca_equity("BRK-B"), "BRK.B")
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-22")
        self.assertEqual(filled[-1]["close"], 44.5)
        freshness.gate_daily_bars(filled, NOW, label="UHAL-B")

    def test_sip_http_error_is_diagnosed_and_gate_stays_closed(self):
        import alpaca_data

        saved = {
            name: os.environ.get(name)
            for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")
        }
        os.environ["ALPACA_API_KEY_ID"] = "TESTALPACAKEY000111222"
        os.environ["ALPACA_API_SECRET_KEY"] = "TESTALPACASECRET333444555"
        alpaca_data.reset()

        def fake_multi(symbols, start, end, opener=None, pause=None, rng=None, deadline=None, errors=None, raise_on_error=False):
            if errors is not None:
                for symbol in symbols:
                    errors[symbol] = "quote source failed (HTTP 403)"
            return {}

        original = alpaca_data.sip_daily_bars_multi
        alpaca_data.sip_daily_bars_multi = fake_multi
        try:
            fill.prefetch_sip_daily(["UHAL-B"], NOW, budget_seconds=5)
            buf = StringIO()
            with redirect_stdout(buf):
                filled = fill.fill_missing_daily_bars(
                    "UHAL-B",
                    self.yahoo_through_dec_21(),
                    NOW,
                    yahoo_minute_fetch=lambda _symbol: [],
                )
        finally:
            alpaca_data.sip_daily_bars_multi = original
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            alpaca_data.reset()
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-21")
        line = buf.getvalue()
        self.assertIn("daily bar 2026-12-22 UHAL-B unfilled:", line)
        self.assertIn("alpaca-sip HTTP 403 bars=0 latest=none", line)
        self.assertIn("yahoo-1m ok bars=0 latest=none", line)
        self.assertNotIn("TESTALPACAKEY", line)
        diagnostics = fill.fill_diagnostics()
        self.assertEqual(diagnostics["samples"][0]["alpacaSip"]["status"], "HTTP 403")
        self.assertTrue(any("UHAL-B" in item and "HTTP 403" in item for item in diagnostics["summary"]))
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_daily_bars(filled, NOW, label="UHAL-B")

    def test_sip_budget_timeout_does_not_invent_a_bar(self):
        import alpaca_data

        saved = {
            name: os.environ.get(name)
            for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")
        }
        os.environ["ALPACA_API_KEY_ID"] = "TESTALPACAKEY000111222"
        os.environ["ALPACA_API_SECRET_KEY"] = "TESTALPACASECRET333444555"
        alpaca_data.reset()
        calls = []

        def fake_multi(symbols, start, end, opener=None, pause=None, rng=None, deadline=None, errors=None, raise_on_error=False):
            calls.append({"symbols": list(symbols), "deadline": deadline})
            return {}

        original = alpaca_data.sip_daily_bars_multi
        alpaca_data.sip_daily_bars_multi = fake_multi
        try:
            fill.prefetch_sip_daily(["NNI", "IBCP"], NOW, budget_seconds=0)
            buf = StringIO()
            with redirect_stdout(buf):
                filled = fill.fill_missing_daily_bars(
                    "NNI",
                    self.yahoo_through_dec_21(),
                    NOW,
                    yahoo_minute_fetch=lambda _symbol: [],
                )
        finally:
            alpaca_data.sip_daily_bars_multi = original
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            alpaca_data.reset()
        self.assertEqual(len(calls), 1)
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-21")
        self.assertIn("alpaca-sip timeout bars=0 latest=none", buf.getvalue())
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_daily_bars(filled, NOW, label="NNI")

    def test_prefetch_across_session_roll_refetches_new_session_bar(self):
        import alpaca_data

        saved = {
            name: os.environ.get(name)
            for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")
        }
        os.environ["ALPACA_API_KEY_ID"] = "TESTALPACAKEY000111222"
        os.environ["ALPACA_API_SECRET_KEY"] = "TESTALPACASECRET333444555"
        alpaca_data.reset()
        before_roll = datetime(2026, 12, 24, 13, 0, tzinfo=EASTERN)
        after_roll = datetime(2026, 12, 24, 13, 15, tzinfo=EASTERN)
        self.assertEqual(freshness.expected_stock_session(before_roll).isoformat(), "2026-12-23")
        self.assertEqual(freshness.expected_stock_session(after_roll).isoformat(), "2026-12-24")
        calls = []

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
            def open(self, request, timeout=30):
                calls.append(request.full_url)
                if len(calls) == 1:
                    stamp = "2026-12-23T05:00:00Z"
                    close = 10.5
                else:
                    stamp = "2026-12-24T05:00:00Z"
                    close = 12.75
                body = {
                    "bars": {
                        "NNI": [{
                            "t": stamp,
                            "o": close - 0.5,
                            "h": close + 0.5,
                            "l": close - 1,
                            "c": close,
                            "v": 100000,
                        }]
                    }
                }
                return Response(json.dumps(body).encode())

        yahoo_before = self.yahoo_through_dec_21() + [daily(datetime(2026, 12, 22).date(), close=103)]
        yahoo_after = yahoo_before + [daily(datetime(2026, 12, 23).date(), close=104)]
        try:
            fill.prefetch_sip_daily(
                ["NNI"], before_roll, budget_seconds=5, opener=Opener(), pause=lambda _seconds: None
            )
            buf = StringIO()
            with redirect_stdout(buf):
                first = fill.fill_missing_daily_bars(
                    "NNI",
                    yahoo_before,
                    before_roll,
                    yahoo_minute_fetch=lambda _symbol: (_ for _ in ()).throw(
                        AssertionError("Yahoo 1m should not run after the first SIP prefetch")
                    ),
                )
                fill.prefetch_sip_daily(
                    ["NNI"], after_roll, budget_seconds=5, opener=Opener(), pause=lambda _seconds: None
                )
                second = fill.fill_missing_daily_bars(
                    "NNI",
                    yahoo_after,
                    after_roll,
                    yahoo_minute_fetch=lambda _symbol: (_ for _ in ()).throw(
                        AssertionError("Yahoo 1m should not run after the session-roll SIP prefetch")
                    ),
                )
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            alpaca_data.reset()
        self.assertEqual(len(calls), 2)
        self.assertEqual(fill.last_session_day(first).isoformat(), "2026-12-23")
        self.assertEqual(first[-1]["close"], 10.5)
        self.assertEqual(fill.last_session_day(second).isoformat(), "2026-12-24")
        self.assertEqual(second[-1]["close"], 12.75)
        self.assertNotEqual(second[-1]["close"], first[-1]["close"])
        freshness.gate_daily_bars(first, before_roll, label="NNI")
        freshness.gate_daily_bars(second, after_roll, label="NNI")

    def test_slow_sip_response_stays_inside_budget_and_reports_stale(self):
        import alpaca_data

        saved = {
            name: os.environ.get(name)
            for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")
        }
        os.environ["ALPACA_API_KEY_ID"] = "TESTALPACAKEY000111222"
        os.environ["ALPACA_API_SECRET_KEY"] = "TESTALPACASECRET333444555"
        alpaca_data.reset()
        budget = 0.4
        tolerance = 0.35
        seen_timeouts = []

        class SlowOpener:
            def open(self, request, timeout=30):
                seen_timeouts.append(timeout)
                # Honor the capped timeout, but never hang CI if a regression
                # leaves the default 30s timeout in place.
                time.sleep(min(float(timeout), 2.0))
                raise TimeoutError("slow sip")

        started = time.monotonic()
        try:
            fill.prefetch_sip_daily(
                ["NNI", "IBCP"],
                NOW,
                budget_seconds=budget,
                opener=SlowOpener(),
                pause=lambda _seconds: None,
            )
            elapsed = time.monotonic() - started
            buf = StringIO()
            with redirect_stdout(buf):
                nni = fill.fill_missing_daily_bars(
                    "NNI",
                    self.yahoo_through_dec_21(),
                    NOW,
                    yahoo_minute_fetch=lambda _symbol: [],
                )
                ibcp = fill.fill_missing_daily_bars(
                    "IBCP",
                    self.yahoo_through_dec_21(),
                    NOW,
                    yahoo_minute_fetch=lambda _symbol: [],
                )
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            alpaca_data.reset()
        self.assertTrue(seen_timeouts)
        self.assertLessEqual(seen_timeouts[0], budget + 0.05)
        self.assertLessEqual(elapsed, budget + tolerance)
        self.assertEqual(fill.last_session_day(nni).isoformat(), "2026-12-21")
        self.assertEqual(fill.last_session_day(ibcp).isoformat(), "2026-12-21")
        line = buf.getvalue()
        self.assertIn("alpaca-sip timeout bars=0 latest=none", line)
        self.assertIn("daily bar 2026-12-22 NNI unfilled:", line)
        self.assertIn("daily bar 2026-12-22 IBCP unfilled:", line)
        self.assertNotIn("TESTALPACAKEY", line)
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_daily_bars(nni, NOW, label="NNI")
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_daily_bars(ibcp, NOW, label="IBCP")

    def test_slow_single_ticker_fallback_stays_inside_budget_and_reports_stale(self):
        import alpaca_data

        saved = {
            name: os.environ.get(name)
            for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")
        }
        os.environ["ALPACA_API_KEY_ID"] = "TESTALPACAKEY000111222"
        os.environ["ALPACA_API_SECRET_KEY"] = "TESTALPACASECRET333444555"
        alpaca_data.reset()
        budget = 0.4
        tolerance = 0.35
        seen_timeouts = []
        seen_urls = []

        class SlowOpener:
            def open(self, request, timeout=30):
                seen_timeouts.append(timeout)
                seen_urls.append(request.full_url)
                # Honor the capped timeout, but never hang CI if a regression
                # leaves the default 30s timeout in place.
                time.sleep(min(float(timeout), 2.0))
                raise TimeoutError("slow sip fallback")

        started = time.monotonic()
        try:
            # Empty prefetch starts the fill deadline without caching NNI, so
            # fill takes the single-ticker SIP fallback.
            fill.prefetch_sip_daily([], NOW, budget_seconds=budget)
            buf = StringIO()
            with redirect_stdout(buf):
                filled = fill.fill_missing_daily_bars(
                    "NNI",
                    self.yahoo_through_dec_21(),
                    NOW,
                    alpaca_opener=SlowOpener(),
                    yahoo_minute_fetch=lambda _symbol: [],
                )
            elapsed = time.monotonic() - started
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            alpaca_data.reset()
        self.assertTrue(seen_timeouts)
        self.assertTrue(any("symbols=NNI" in url and "feed=sip" in url for url in seen_urls), seen_urls)
        self.assertLessEqual(seen_timeouts[0], budget + 0.05)
        self.assertEqual(len(seen_urls), 1)
        self.assertLessEqual(elapsed, budget + tolerance)
        self.assertEqual(fill.last_session_day(filled).isoformat(), "2026-12-21")
        self.assertEqual(len(filled), len(self.yahoo_through_dec_21()))
        line = buf.getvalue()
        self.assertIn("daily bar 2026-12-22 NNI unfilled:", line)
        self.assertIn("alpaca-sip timeout bars=0 latest=none", line)
        self.assertNotIn("TESTALPACAKEY", line)
        with self.assertRaises(freshness.FreshnessError):
            freshness.gate_daily_bars(filled, NOW, label="NNI")


if __name__ == "__main__":
    unittest.main()
