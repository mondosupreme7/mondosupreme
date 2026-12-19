#!/usr/bin/env python3
"""Fixture tests for the paper crypto refresh. No network."""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from email.message import Message
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import update_crypto as crypto

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "stocks" / "crypto.json"
WORKFLOW = ROOT / ".github" / "workflows" / "crypto-refresh.yml"
PRODUCTION = FILE.read_text(encoding="utf-8")
NOW = datetime(2026, 11, 22, 0, 15, tzinfo=timezone.utc)
RULES = json.loads(PRODUCTION)["rules"]


def series(before, middle, last, count=199):
    return [Decimal(before)] + [Decimal(middle)] * count + [Decimal(last)]


def mark(closes, volume="50000000"):
    return {"closes": closes, "volume": Decimal(volume)}


def rising():
    return series(80, 100, 120)


def falling_under():
    return series(150, 100, 80)


def above_falling():
    return series(200, 100, 150)


def book(rows):
    return {
        "updatedAt": "2026-11-21T14:02:00-05:00",
        "sleeve": {"start": "2026-11-21", "equity": 1000, "cash": 1000, "positions": []},
        "status": "No coin is eligible. Bitcoin is 17% under a falling 200-day.",
        "rules": list(RULES),
        "watchlist": rows,
    }


def row(symbol, name):
    return {
        "symbol": symbol,
        "name": name,
        "price": 1,
        "chg30d": 0,
        "vs200d": 0,
        "ma200": 1,
        "note": "",
    }


class RulesTest(unittest.TestCase):
    def test_production_rules_are_the_daily_screen(self):
        spec = crypto.read_rules(RULES)
        self.assertEqual(spec["days"], 200)
        self.assertEqual(spec["volume"], Decimal(20_000_000))
        self.assertEqual(spec["label"], "$20M")
        self.assertTrue(spec["btc_gate"])
        self.assertTrue(spec["rising"])

    def test_a_rule_edit_changes_the_volume_line(self):
        rules = [rule.replace("$20M", "$30M") for rule in RULES]
        spec = crypto.read_rules(rules)
        self.assertEqual(spec["volume"], Decimal(30_000_000))
        self.assertEqual(spec["label"], "$30M")

    def test_missing_screen_is_refused(self):
        kept = [rule for rule in RULES if "rising" not in rule.lower()]
        with self.assertRaises(crypto.RefreshError):
            crypto.read_rules(kept)


class MetricsTest(unittest.TestCase):
    def spec(self):
        return crypto.read_rules(RULES)

    def test_rising_coin_above_its_average(self):
        stats = crypto.metrics(mark(rising()), self.spec(), False)
        self.assertEqual(stats["price"], Decimal("120.00"))
        self.assertEqual(stats["ma200"], Decimal("100.10"))
        self.assertEqual(stats["chg30d"], 20)
        self.assertEqual(stats["vs200d"], 20)
        self.assertEqual(stats["slope"], "rising")
        self.assertEqual(stats["note"], "")

    def test_shiba_keeps_a_plain_decimal(self):
        closes = series("0.000002", "0.000003", "0.0000035805887460687546")
        stats = crypto.metrics(mark(closes), self.spec(), True)
        text = crypto.plain_number(stats["price"])
        self.assertEqual(stats["price"], Decimal("0.0000035805887460687546"))
        self.assertEqual(text, "0.0000035805887460687546")
        self.assertNotIn("e", text.lower())
        self.assertEqual(stats["slope"], "rising")

    def test_volume_note_uses_the_rule_label(self):
        stats = crypto.metrics(mark(rising(), "8000000"), self.spec(), False)
        self.assertEqual(stats["note"], "under the $20M volume minimum.")
        self.assertFalse(crypto.qualifies(stats, True, self.spec()))

    def test_exact_volume_minimum_passes(self):
        stats = crypto.metrics(mark(rising(), "20000000"), self.spec(), False)
        self.assertEqual(stats["note"], "")
        self.assertTrue(crypto.qualifies(stats, True, self.spec()))

    def test_bitcoin_below_its_average_blocks_every_coin(self):
        spec = self.spec()
        btc = crypto.metrics(mark(falling_under()), spec, False)
        eth = crypto.metrics(mark(rising()), spec, False)
        self.assertEqual(btc["vs200d"], -20)
        self.assertEqual(btc["slope"], "falling")
        self.assertFalse(crypto.qualifies(btc, False, spec))
        self.assertFalse(crypto.qualifies(eth, btc["price"] > btc["ma200"], spec))

    def test_bitcoin_above_a_falling_average_still_opens_the_gate(self):
        spec = self.spec()
        btc = crypto.metrics(mark(above_falling()), spec, False)
        eth = crypto.metrics(mark(rising()), spec, False)
        above = btc["price"] > btc["ma200"]
        self.assertTrue(above)
        self.assertEqual(btc["slope"], "falling")
        self.assertFalse(crypto.qualifies(btc, above, spec))
        self.assertTrue(crypto.qualifies(eth, above, spec))
        self.assertEqual(
            crypto.status_sentence(btc, ["ETH"], 200),
            "ETH is eligible. Bitcoin is 50% above a falling 200-day.",
        )


class ApplyTest(unittest.TestCase):
    def test_status_names_qualifying_coins_in_watchlist_order(self):
        payload = book([
            row("BTC", "Bitcoin"),
            row("ETH", "Ethereum"),
            row("SOL", "Solana"),
            row("CC", "Canton Coin"),
        ])
        sleeve = copy.deepcopy(payload["sleeve"])
        rules = copy.deepcopy(payload["rules"])
        marks = {
            "BTC": mark(rising()),
            "ETH": mark(rising()),
            "SOL": mark(rising()),
            "CC": mark(rising(), "8000000"),
        }
        crypto.apply_quotes(payload, marks, NOW)
        self.assertEqual(payload["sleeve"], sleeve)
        self.assertEqual(payload["rules"], rules)
        self.assertEqual(
            payload["status"],
            "BTC, ETH, and SOL are eligible. Bitcoin is 20% above a rising 200-day.",
        )
        self.assertEqual(payload["updatedAt"], "2026-11-21T19:15:00-05:00")
        self.assertEqual(payload["watchlist"][3]["note"], "under the $20M volume minimum.")
        self.assertEqual(payload["watchlist"][0]["note"], "")
        self.assertEqual(
            list(payload["watchlist"][0]),
            ["symbol", "name", "price", "chg30d", "vs200d", "ma200", "note"],
        )

    def test_no_coin_when_bitcoin_is_under(self):
        payload = book([row("BTC", "Bitcoin"), row("ETH", "Ethereum")])
        crypto.apply_quotes(payload, {"BTC": mark(falling_under()), "ETH": mark(rising())}, NOW)
        self.assertEqual(
            payload["status"],
            "No coin is eligible. Bitcoin is 20% under a falling 200-day.",
        )

    def test_unknown_symbol_does_not_write(self):
        payload = book([row("BTC", "Bitcoin"), row("DOGE", "Dogecoin"), row("NEW", "New")])
        with self.assertRaises(crypto.RefreshError):
            crypto.apply_quotes(payload, {"BTC": mark(rising()), "DOGE": mark(rising())}, NOW)

    def test_short_history_does_not_score(self):
        with self.assertRaises(crypto.RefreshError):
            crypto.metrics(mark(series(1, 1, 1, count=10)), crypto.read_rules(RULES), False)


class FileTest(unittest.TestCase):
    def test_renderer_matches_the_stored_file(self):
        book_value = json.loads(PRODUCTION, parse_float=Decimal)
        self.assertEqual(crypto.render(book_value), PRODUCTION)

    def test_failed_fetch_keeps_the_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "crypto.json"
            path.write_text(PRODUCTION, encoding="utf-8")
            before = path.read_bytes()

            def boom(_symbols, _now):
                raise crypto.RefreshError("quote source failed (HTTP 503)")

            with self.assertRaises(crypto.RefreshError):
                crypto.refresh_path(path, NOW, boom)
            self.assertEqual(path.read_bytes(), before)

    def test_empty_marks_are_a_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "crypto.json"
            path.write_text(PRODUCTION, encoding="utf-8")
            before = path.read_bytes()

            def empty(_symbols, _now):
                return {}

            with self.assertRaises(crypto.RefreshError):
                crypto.refresh_path(path, NOW, empty)
            self.assertEqual(path.read_bytes(), before)

    def test_stale_crypto_close_is_a_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "crypto.json"
            path.write_text(PRODUCTION, encoding="utf-8")
            before = path.read_bytes()

            def stale(symbols, _now):
                return {
                    symbol: dict(mark(rising()), barDate="2026-11-18")
                    for symbol in symbols
                }

            with self.assertRaises(crypto.RefreshError):
                crypto.refresh_path(path, NOW, stale)
            self.assertEqual(path.read_bytes(), before)

    def test_success_leaves_sleeve_and_rules_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "crypto.json"
            original = json.loads(PRODUCTION, parse_float=Decimal)
            original["sleeve"]["positions"] = [{"symbol": "BTC", "shares": Decimal("0.25")}]
            original["sleeve"]["label"] = "paper"
            path.write_text(crypto.render(original), encoding="utf-8")
            sleeve = copy.deepcopy(original["sleeve"])
            rules = copy.deepcopy(original["rules"])

            def quotes(symbols, _now):
                return {symbol: mark(rising() if symbol != "CC" else rising(), "8000000" if symbol == "CC" else "90000000") for symbol in symbols}

            self.assertEqual(crypto.refresh_path(path, NOW, quotes), 0)
            written = json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)
            self.assertEqual(written["sleeve"], sleeve)
            self.assertEqual(written["rules"], rules)
            self.assertNotIn("e-", path.read_text(encoding="utf-8").lower())
            shib = next(row for row in written["watchlist"] if row["symbol"] == "SHIB")
            self.assertGreater(shib["price"], 0)
            text = path.read_text(encoding="utf-8")
            self.assertIn('"positions": [\n      {\n        "symbol": "BTC",\n        "shares": 0.25\n      }\n    ]', text)
            self.assertIn('"label": "paper"', text)

    def test_identical_text_is_not_rewritten(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "crypto.json"
            payload = book([row("BTC", "Bitcoin")])
            crypto.apply_quotes(payload, {"BTC": mark(rising())}, NOW)
            text = crypto.render(payload)
            path.write_text(text, encoding="utf-8")
            stamp = path.stat().st_mtime_ns

            def same(_symbols, _now):
                return {"BTC": mark(rising())}

            self.assertEqual(crypto.refresh_path(path, NOW, same), 0)
            self.assertEqual(path.read_text(encoding="utf-8"), text)
            self.assertEqual(path.stat().st_mtime_ns, stamp)


class ChartTest(unittest.TestCase):
    def bars(self, closes, volumes, start):
        timestamps = []
        day = start
        for _close in closes:
            timestamps.append(int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp()))
            day += timedelta(days=1)
        return timestamps, closes, volumes

    def test_yahoo_uses_the_completed_close_and_skips_the_open_bar(self):
        # Mark is 2026-11-22 00:00. The bar that starts 2026-11-21 closes then.
        # The bar that starts 2026-11-22 is the open day and must be ignored.
        start = datetime(2026, 11, 22, tzinfo=timezone.utc).date() - timedelta(days=210)
        closes = [Decimal(100)] * 211
        closes[-2] = Decimal("80")
        closes[-1] = Decimal("999")
        volumes = [Decimal(30_000_000)] * 211
        volumes[-2] = Decimal(40_000_000)
        volumes[-1] = Decimal(1)
        timestamps, raw_closes, raw_volumes = self.bars(closes, volumes, start)
        payload = {
            "chart": {
                "result": [{
                    "meta": {"currency": "USD"},
                    "timestamp": timestamps,
                    "indicators": {"quote": [{"close": raw_closes, "volume": raw_volumes}]},
                }]
            }
        }
        parsed = crypto.parse_yahoo(payload, NOW)
        self.assertEqual(parsed["closes"][-1], Decimal("80"))
        self.assertEqual(parsed["volume"], Decimal(40_000_000))
        self.assertNotIn(Decimal("999"), parsed["closes"])

    def test_gecko_uses_the_midnight_print_not_the_live_tick(self):
        end = datetime(2026, 11, 22, tzinfo=timezone.utc)
        prices = []
        volumes = []
        for age in range(210, -1, -1):
            moment = end - timedelta(days=age)
            prices.append([int(moment.timestamp()) * 1000, Decimal("0.0000035")])
            volumes.append([int(moment.timestamp()) * 1000, Decimal(25_000_000)])
        prices[-1][1] = Decimal("0.00000362")
        live = int(NOW.timestamp()) * 1000
        prices.append([live, Decimal("0.00000999")])
        volumes.append([live, Decimal(1)])
        parsed = crypto.parse_gecko({"prices": prices, "total_volumes": volumes}, NOW)
        self.assertEqual(parsed["closes"][-1], Decimal("0.00000362"))
        self.assertEqual(parsed["volume"], Decimal(25_000_000))
        self.assertNotIn(Decimal("0.00000999"), parsed["closes"])

    def test_missing_midnight_is_a_failure(self):
        with self.assertRaises(crypto.RefreshError):
            crypto.parse_gecko({"prices": [], "total_volumes": []}, NOW)

    def test_rate_limit_retries_on_the_second_yahoo_host(self):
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
                    raise urllib.error.HTTPError(request.full_url, 429, "busy", None, None)
                return Response(b"{}")

        body = crypto.read_url(Opener(), "https://query1.finance.yahoo.com/v8/finance/chart/BTC-USD?range=1y", pause=lambda _seconds: None)
        self.assertEqual(body, b"{}")
        self.assertEqual(len(calls), 2)
        self.assertIn("query2.finance.yahoo.com", calls[1])


class MidRng:
    def uniform(self, low, high):
        return (low + high) / 2.0


class Response:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class Scripted:
    def __init__(self, handler):
        self.handler = handler
        self.urls = []
        self.agents = []

    def open(self, request, timeout=30):
        self.urls.append(request.full_url)
        self.agents.append(request.get_header("User-agent"))
        result = self.handler(request, len(self.urls))
        if isinstance(result, Exception):
            raise result
        return Response(result)


def nominal_wait(index):
    return crypto.BACKOFF_SCHEDULE[index] * ((crypto.JITTER_LOW + crypto.JITTER_HIGH) / 2.0)


def yahoo_bars(start, closes, volumes):
    timestamps = []
    day = start
    for _close in closes:
        timestamps.append(int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp()))
        day += timedelta(days=1)
    payload = {
        "chart": {
            "result": [{
                "meta": {"currency": "USD"},
                "timestamp": timestamps,
                "indicators": {"quote": [{"close": closes, "volume": volumes}]},
            }]
        }
    }
    return json.dumps(payload).encode()


def completed_yahoo():
    # The bar that starts 2026-11-21 closes at 2026-11-22 00:00. NOW is 00:15.
    # The bar that starts 2026-11-22 is still open and must be ignored.
    start = datetime(2026, 11, 21, tzinfo=timezone.utc).date()
    return yahoo_bars(start, [80, 999], [40_000_000, 1])


def missing_yahoo():
    start = datetime(2026, 11, 20, tzinfo=timezone.utc).date()
    return yahoo_bars(start, [70], [40_000_000])


def gecko_body(include_end, price=111):
    end = datetime(2026, 11, 22, tzinfo=timezone.utc)
    prices = []
    volumes = []
    ages = range(2, -1, -1) if include_end else range(2, 0, -1)
    for age in ages:
        moment = end - timedelta(days=age)
        stamp = int(moment.timestamp()) * 1000
        prices.append([stamp, price if age == 0 else 100])
        volumes.append([stamp, 50_000_000])
    if include_end:
        live = int(NOW.timestamp()) * 1000
        prices.append([live, 999])
        volumes.append([live, 1])
    return json.dumps({"prices": prices, "total_volumes": volumes}).encode()


def busy(request, retry_after=None):
    headers = None
    if retry_after is not None:
        headers = Message()
        headers["Retry-After"] = str(retry_after)
    return urllib.error.HTTPError(request.full_url, 429, "busy", headers, None)


class RetryTest(unittest.TestCase):
    def setUp(self):
        import alpaca_data
        self._saved = {}
        for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY", "APCA_API_BASE_URL"):
            self._saved[name] = os.environ.pop(name, None)
        alpaca_data.reset()

    def tearDown(self):
        import alpaca_data
        for name, value in self._saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        alpaca_data.reset()

    def fetch(self, handler, symbols, sleeps):
        opener = Scripted(handler)

        def pause(seconds):
            sleeps.append(seconds)

        marks = crypto.fetch_marks(symbols, NOW, opener=opener, pause=pause, rng=MidRng())
        return marks, opener

    def test_backoff_stays_inside_five_to_eight_minutes(self):
        self.assertEqual(crypto.ATTEMPTS, 8)
        self.assertEqual(len(crypto.BACKOFF_SCHEDULE), crypto.ATTEMPTS - 1)
        total = sum(crypto.BACKOFF_SCHEDULE)
        self.assertGreaterEqual(total * crypto.JITTER_LOW, 5 * 60)
        self.assertLessEqual(total * crypto.JITTER_HIGH, 8 * 60)

    def test_rate_limit_then_success_uses_the_other_yahoo_host(self):
        sleeps = []

        def handler(request, count):
            if count == 1:
                return busy(request)
            return completed_yahoo()

        marks, opener = self.fetch(handler, ["BTC"], sleeps)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal("80"))
        self.assertEqual(marks["BTC"]["volume"], Decimal(40_000_000))
        self.assertNotIn(Decimal("999"), marks["BTC"]["closes"])
        self.assertEqual(len(opener.urls), 2)
        self.assertIn("query1.finance.yahoo.com", opener.urls[0])
        self.assertIn("query2.finance.yahoo.com", opener.urls[1])
        self.assertTrue(opener.agents[0].startswith("Mozilla/5.0"))
        self.assertEqual(sleeps, [nominal_wait(0)])
        self.assertNotIn("coingecko.com", " ".join(opener.urls))

    def test_missing_close_then_success(self):
        sleeps = []

        def handler(request, count):
            if count == 1:
                return missing_yahoo()
            return completed_yahoo()

        marks, opener = self.fetch(handler, ["BTC"], sleeps)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal("80"))
        self.assertNotIn(Decimal("999"), marks["BTC"]["closes"])
        self.assertEqual(len(opener.urls), 2)
        self.assertIn("query2.finance.yahoo.com", opener.urls[1])
        self.assertEqual(sleeps, [nominal_wait(0)])

    def test_retry_after_replaces_the_backoff(self):
        sleeps = []

        def handler(request, count):
            if count == 1:
                return busy(request, retry_after=17)
            return completed_yahoo()

        marks, opener = self.fetch(handler, ["BTC"], sleeps)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal("80"))
        self.assertEqual(sleeps, [17.0])
        self.assertEqual(crypto.backoff_seconds(0, 9999, MidRng()), float(crypto.RETRY_AFTER_CAP))
        self.assertEqual(crypto.backoff_seconds(0, -4, MidRng()), 0.0)

    def test_timeout_then_success(self):
        sleeps = []

        def handler(request, count):
            if count == 1:
                return urllib.error.URLError("timed out")
            return completed_yahoo()

        marks, opener = self.fetch(handler, ["BTC"], sleeps)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal("80"))
        self.assertIn("query2.finance.yahoo.com", opener.urls[1])
        self.assertEqual(sleeps, [nominal_wait(0)])

    def test_client_error_is_not_retried(self):
        sleeps = []
        calls = []

        class Opener:
            def open(self, request, timeout=30):
                calls.append(request.full_url)
                raise urllib.error.HTTPError(request.full_url, 404, "missing", None, None)

        with self.assertRaises(crypto.RefreshError) as caught:
            crypto.read_url(
                Opener(),
                "https://query1.finance.yahoo.com/v8/finance/chart/BTC-USD?range=1y",
                pause=lambda seconds: sleeps.append(seconds),
                rng=MidRng(),
            )
        self.assertEqual(calls, ["https://query1.finance.yahoo.com/v8/finance/chart/BTC-USD?range=1y"])
        self.assertEqual(sleeps, [])
        self.assertIn("HTTP 404", str(caught.exception))
        self.assertNotIn("after", str(caught.exception))

    def test_symbols_are_fetched_one_at_a_time(self):
        sleeps = []

        def handler(request, _count):
            return completed_yahoo()

        _marks, opener = self.fetch(handler, ["BTC", "ETH"], sleeps)
        self.assertEqual(sleeps, [crypto.SYMBOL_PAUSE])
        self.assertIn("BTC-USD", opener.urls[0])
        self.assertIn("ETH-USD", opener.urls[1])
        self.assertEqual(len(opener.urls), 2)

    def test_yahoo_exhausted_tries_coingecko_then_uses_that_close(self):
        sleeps = []

        def handler(request, _count):
            if "coingecko.com" in request.full_url:
                self.assertIn("/coins/bitcoin/", request.full_url)
                return gecko_body(True, 111)
            return missing_yahoo()

        marks, opener = self.fetch(handler, ["BTC"], sleeps)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal("111"))
        self.assertEqual(marks["BTC"]["volume"], Decimal(50_000_000))
        self.assertNotIn(Decimal("999"), marks["BTC"]["closes"])
        yahoo = [url for url in opener.urls if "finance.yahoo.com" in url]
        gecko = [url for url in opener.urls if "coingecko.com" in url]
        self.assertEqual(len(yahoo), crypto.QUICK_ATTEMPTS)
        self.assertNotEqual(len(yahoo), crypto.ATTEMPTS)
        self.assertEqual(len(gecko), 1)
        self.assertEqual(sleeps, [nominal_wait(index) for index in range(crypto.QUICK_ATTEMPTS - 1)])
        self.assertLess(sum(sleeps), 60)

    def test_gecko_coin_does_not_call_yahoo(self):
        sleeps = []

        def handler(request, count):
            self.assertNotIn("finance.yahoo.com", request.full_url)
            self.assertIn("/coins/shiba-inu/", request.full_url)
            if count == 1:
                return busy(request)
            return gecko_body(True, 111)

        marks, opener = self.fetch(handler, ["SHIB"], sleeps)
        self.assertEqual(marks["SHIB"]["closes"][-1], Decimal("111"))
        self.assertEqual(len(opener.urls), 2)
        self.assertEqual(sleeps, [nominal_wait(0)])

    def run_main(self, handler, sleeps):
        opener = Scripted(handler)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "crypto.json"
            path.write_text(PRODUCTION, encoding="utf-8")
            before = path.read_bytes()
            buf = StringIO()
            with redirect_stdout(buf):
                code = crypto.main(
                    ["--file", str(path), "--now", NOW.isoformat()],
                    opener=opener,
                    pause=lambda seconds: sleeps.append(seconds),
                    rng=MidRng(),
                )
            return code, path.read_bytes(), before, buf.getvalue(), opener, path

    def test_rate_limit_exhausted_does_not_write_and_exits_nonzero(self):
        sleeps = []

        def handler(request, _count):
            return busy(request)

        code, after, before, output, opener, path = self.run_main(handler, sleeps)
        self.assertEqual(code, 1)
        marked = json.loads(after.decode("utf-8"))
        original = json.loads(before.decode("utf-8"))
        self.assertTrue(marked.get("stale"))
        self.assertEqual(marked.get("watchlist"), original.get("watchlist"))
        self.assertFalse(path.with_name("crypto.json.tmp").exists())
        self.assertIn("429 after " + str(crypto.QUICK_ATTEMPTS) + " tries", output)
        self.assertIn("CoinGecko fallback failed (429 after 3 tries)", output)
        self.assertIn("File not written.", output)
        self.assertNotIn("Updated ", output)
        yahoo = [url for url in opener.urls if "finance.yahoo.com" in url]
        gecko = [url for url in opener.urls if "coingecko.com" in url]
        self.assertEqual(len(yahoo), crypto.QUICK_ATTEMPTS)
        self.assertNotEqual(len(yahoo), crypto.ATTEMPTS)
        self.assertEqual(len(gecko), crypto.FALLBACK_ATTEMPTS)
        for index, url in enumerate(yahoo):
            host = "query1" if index % 2 == 0 else "query2"
            self.assertIn(host + ".finance.yahoo.com", url)
        self.assertIn("/coins/bitcoin/", gecko[0])
        expected = [nominal_wait(index) for index in range(crypto.QUICK_ATTEMPTS - 1)]
        expected += [nominal_wait(index) for index in range(crypto.FALLBACK_ATTEMPTS - 1)]
        self.assertEqual(sleeps, expected)
        self.assertLess(sum(sleeps), 60)

    def test_missing_close_exhausted_does_not_write_and_exits_nonzero(self):
        sleeps = []

        def handler(request, _count):
            if "coingecko.com" in request.full_url:
                return gecko_body(False)
            return missing_yahoo()

        code, after, before, output, _opener, path = self.run_main(handler, sleeps)
        self.assertEqual(code, 1)
        marked = json.loads(after.decode("utf-8"))
        original = json.loads(before.decode("utf-8"))
        self.assertTrue(marked.get("stale"))
        self.assertEqual(marked.get("watchlist"), original.get("watchlist"))
        self.assertFalse(path.with_name("crypto.json.tmp").exists())
        self.assertIn("missing close after " + str(crypto.QUICK_ATTEMPTS) + " tries", output)
        self.assertIn("CoinGecko fallback failed (missing close after 3 tries)", output)
        self.assertIn("File not written.", output)
        self.assertNotIn("429 after", output)
        self.assertNotIn("Updated ", output)
        expected = [nominal_wait(index) for index in range(crypto.QUICK_ATTEMPTS - 1)]
        expected += [nominal_wait(index) for index in range(crypto.FALLBACK_ATTEMPTS - 1)]
        self.assertEqual(sleeps, expected)
        self.assertLess(sum(sleeps), 60)


class AlpacaWindowTest(unittest.TestCase):
    def test_required_window_matches_the_screen(self):
        spec = crypto.read_rules(RULES)
        self.assertEqual(crypto.REQUIRED_CLOSES, spec["days"] + 1)
        self.assertEqual(crypto.yahoo_attempts("BTC"), crypto.QUICK_ATTEMPTS)
        self.assertEqual(crypto.yahoo_attempts("ADA"), crypto.QUICK_ATTEMPTS)
        self.assertEqual(crypto.yahoo_attempts("DOGE"), crypto.QUICK_ATTEMPTS)
        self.assertNotIn("NOTCOIN", crypto.YAHOO_GECKO)
        self.assertEqual(crypto.yahoo_attempts("NOTCOIN"), crypto.ATTEMPTS)

    def test_listing_shorter_than_the_fallback_keeps_a_full_window(self):
        alpaca = [Decimal(100)] * (crypto.REQUIRED_CLOSES - 1) + [Decimal(81)]
        fallback = [Decimal(100)] * 400 + [Decimal(80)]
        buf = StringIO()
        with redirect_stdout(buf):
            out = crypto.apply_alpaca_closes(
                "ADA",
                {"closes": fallback, "volume": Decimal(50_000_000)},
                alpaca,
            )
        self.assertEqual(out["closes"][-1], Decimal(81))
        self.assertEqual(len(out["closes"]), crypto.REQUIRED_CLOSES)
        self.assertLess(len(out["closes"]), len(fallback))
        self.assertEqual(out["volume"], Decimal(50_000_000))
        self.assertNotIn("shorter than the fallback", buf.getvalue())
        self.assertNotIn("TESTALPACA", buf.getvalue())

    def test_window_short_series_keeps_the_fallback(self):
        alpaca = [Decimal(81)] * (crypto.REQUIRED_CLOSES - 1)
        fallback = [Decimal(80)] * 300
        buf = StringIO()
        with redirect_stdout(buf):
            out = crypto.apply_alpaca_closes(
                "ADA",
                {"closes": fallback, "volume": Decimal(40_000_000)},
                alpaca,
            )
        self.assertIs(out["closes"], fallback)
        self.assertEqual(out["closes"][-1], Decimal(80))
        self.assertIn("ADA Alpaca close series is shorter than the fallback. Using fallback closes.", buf.getvalue())


class WorkflowTest(unittest.TestCase):
    def test_schedule_is_0015_utc_every_day_and_commit_is_json_only(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        crons = [line.strip() for line in text.splitlines() if "cron:" in line]
        adds = [line.strip() for line in text.splitlines() if "git add" in line]
        self.assertEqual(crons, ["- cron: '15 0 * * *'"])
        self.assertIn("workflow_dispatch:", text)
        self.assertEqual(
            adds,
            [
                "git add stocks/crypto.json stocks/config-drift.json stocks/config-drift.md",
                "git add stocks/crypto.json stocks/buys.json stocks/config-drift.json stocks/config-drift.md",
            ],
        )
        self.assertIn('DATA_OUTCOME: ${{ steps.refresh.outcome }}', text)
        self.assertIn("continue-on-error: true", text)
        self.assertIn("github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'", text)
        self.assertNotIn("git add -A", text)
        self.assertNotIn("git add .", text)

    def test_refresh_job_timeout_covers_the_retry_budget(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        values = [int(line.split(":", 1)[1]) for line in text.splitlines() if "timeout-minutes:" in line]
        symbols = len(json.loads(PRODUCTION)["watchlist"])
        per_symbol = sum(crypto.BACKOFF_SCHEDULE) * crypto.JITTER_HIGH
        fallback = sum(crypto.BACKOFF_SCHEDULE[:crypto.FALLBACK_ATTEMPTS - 1]) * crypto.JITTER_HIGH
        gap = crypto.SYMBOL_PAUSE * (symbols - 1)
        # Sleep budget for every coin, plus the Pages deploy after a slow run.
        needed_minutes = (symbols * (per_symbol + fallback) + gap) / 60 + 15
        self.assertEqual(values, [5, 120])
        self.assertGreaterEqual(values[1], needed_minutes)
        quick = sum(crypto.BACKOFF_SCHEDULE[:crypto.QUICK_ATTEMPTS - 1]) * crypto.JITTER_HIGH
        quick_gecko = sum(crypto.BACKOFF_SCHEDULE[:crypto.FALLBACK_ATTEMPTS - 1]) * crypto.JITTER_HIGH
        yahoo_coins = len(crypto.YAHOO_GECKO)
        quick_minutes = (yahoo_coins * (quick + quick_gecko) + gap) / 60
        self.assertLess(quick_minutes, 5)


if __name__ == "__main__":
    unittest.main()
