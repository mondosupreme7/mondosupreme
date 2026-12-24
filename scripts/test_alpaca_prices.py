#!/usr/bin/env python3
"""Alpaca price reads with mocked HTTP. No network and no real keys."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from email.message import Message
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "stocks" / "day-trade" / "engine" / "scripts"))

import alpaca_data
import dtlib
import update_crypto as crypto

NOW = datetime(2026, 11, 22, 0, 15, tzinfo=timezone.utc)
END = datetime(2026, 11, 22, tzinfo=timezone.utc).date()
START = END - timedelta(days=220)
COMPLETED = END - timedelta(days=1)
KEY = "TESTALPACAKEY000111222"
SECRET = "TESTALPACASECRET333444555"
PAPER = "https://paper-api.alpaca.markets"
ENV_NAMES = ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY", "APCA_API_BASE_URL")
PRODUCTION = (ROOT / "stocks" / "crypto.json").read_text(encoding="utf-8")
RULES = json.loads(PRODUCTION)["rules"]


def load_screener():
    path = ROOT / "scripts" / "update-oversold-stocks.py"
    spec = importlib.util.spec_from_file_location("update_oversold_stocks_alpaca", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


screener = load_screener()


class MidRng:
    def uniform(self, low, high):
        return (low + high) / 2.0


def nominal(index):
    return crypto.BACKOFF_SCHEDULE[index] * ((crypto.JITTER_LOW + crypto.JITTER_HIGH) / 2.0)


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
        self.key_headers = []
        self.secret_headers = []

    def open(self, request, timeout=30):
        self.urls.append(request.full_url)
        self.key_headers.append(request.get_header("Apca-api-key-id"))
        self.secret_headers.append(request.get_header("Apca-api-secret-key"))
        result = self.handler(request, len(self.urls))
        if isinstance(result, Exception):
            raise result
        return Response(result)


def http_error(request, code, retry_after=None, reason="busy"):
    headers = None
    if retry_after is not None:
        headers = Message()
        headers["Retry-After"] = str(retry_after)
    return urllib.error.HTTPError(request.full_url, code, reason, headers, None)


def day_stamp(day):
    return int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp())


def each_day():
    day = START
    while day <= END:
        yield day
        day += timedelta(days=1)


def yahoo_chart(completed_close, completed_volume, other_volume=30_000_000):
    timestamps = []
    closes = []
    volumes = []
    for day in each_day():
        timestamps.append(day_stamp(day))
        if day == COMPLETED:
            closes.append(completed_close)
            volumes.append(completed_volume)
        elif day == END:
            closes.append(999)
            volumes.append(1)
        else:
            closes.append(100)
            volumes.append(other_volume)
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


def short_yahoo():
    # The bar that starts 2026-11-21 closes at the 2026-11-22 00:00 mark.
    start = COMPLETED
    timestamps = [day_stamp(start), day_stamp(END)]
    payload = {
        "chart": {
            "result": [{
                "meta": {"currency": "USD"},
                "timestamp": timestamps,
                "indicators": {"quote": [{"close": [80, 999], "volume": [40_000_000, 1]}]},
            }]
        }
    }
    return json.dumps(payload).encode()


def missing_yahoo():
    payload = {
        "chart": {
            "result": [{
                "meta": {"currency": "USD"},
                "timestamp": [day_stamp(COMPLETED - timedelta(days=1))],
                "indicators": {"quote": [{"close": [70], "volume": [40_000_000]}]},
            }]
        }
    }
    return json.dumps(payload).encode()


def alpaca_crypto(completed_close, *, off_midnight=False, pairs=None):
    bars = []
    if off_midnight:
        bars.append({
            "t": "2026-11-21T05:00:00Z",
            "o": completed_close,
            "h": completed_close,
            "l": completed_close,
            "c": completed_close,
            "v": 999999999999,
            "echo": SECRET,
        })
    else:
        for day in each_day():
            if day == COMPLETED:
                price = completed_close
            elif day == END:
                price = 999
            else:
                price = 100
            bars.append({
                "t": datetime(day.year, day.month, day.day, tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "o": price,
                "h": price,
                "l": price,
                "c": price,
                "v": 7,
            })
    chosen = pairs or list(alpaca_data.CRYPTO_PAIRS.values())
    payload = {"bars": {pair: bars for pair in chosen}, "echo": SECRET}
    return json.dumps(payload).encode()


def short_alpaca(close):
    payload = {
        "bars": {
            "BTC/USD": [
                {"t": "2026-11-21T00:00:00Z", "o": close, "h": close, "l": close, "c": close, "v": 7},
                {"t": "2026-11-22T00:00:00Z", "o": 999, "h": 999, "l": 999, "c": 999, "v": 7},
            ],
            "ETH/USD": [
                {"t": "2026-11-21T00:00:00Z", "o": close, "h": close, "l": close, "c": close, "v": 7},
            ],
        },
        "echo": SECRET,
    }
    return json.dumps(payload).encode()


def gecko_chart():
    prices = []
    volumes = []
    day = START + timedelta(days=1)
    while day <= END:
        stamp = day_stamp(day) * 1000
        prices.append([stamp, 111 if day == END else 100])
        volumes.append([stamp, 50_000_000])
        day += timedelta(days=1)
    return json.dumps({"prices": prices, "total_volumes": volumes, "echo": SECRET}).encode()


def gecko_missing():
    day = END - timedelta(days=1)
    stamp = day_stamp(day) * 1000
    return json.dumps({"prices": [[stamp, 100]], "total_volumes": [[stamp, 50_000_000]]}).encode()


def query_value(url, key):
    parsed = urllib.parse.urlparse(url)
    values = urllib.parse.parse_qs(parsed.query)
    found = values.get(key) or []
    if not found:
        raise AssertionError(key + " missing from " + url)
    return found[0]


def window_of(url):
    def moment(key):
        return datetime.fromisoformat(query_value(url, key).replace("Z", "+00:00"))

    return moment("start"), moment("end")


def completed_bars(days, last_close, end=END):
    """Midnight UTC bars whose completed closes end on `end`."""
    bars = []
    for age in range(days, 0, -1):
        close_day = end - timedelta(days=age - 1)
        stamp_day = close_day - timedelta(days=1)
        price = last_close if age == 1 else 100
        bars.append({
            "t": datetime(stamp_day.year, stamp_day.month, stamp_day.day, tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "o": price,
            "h": price,
            "l": price,
            "c": price,
            "v": 7,
        })
    return bars


def stock_ohlc(moment, close, volume=111):
    return {
        "t": moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "o": close - 0.5,
        "h": close + 0.5,
        "l": close - 1,
        "c": close,
        "v": volume,
        "echo": SECRET,
    }


class Isolated(unittest.TestCase):
    def setUp(self):
        self._saved = {name: os.environ.pop(name, None) for name in ENV_NAMES}
        alpaca_data.reset()
        self._archive_off = os.environ.get("DT_BAR_ARCHIVE_OFF")
        os.environ["DT_BAR_ARCHIVE_OFF"] = "1"

    def tearDown(self):
        for name, value in self._saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        alpaca_data.reset()
        if self._archive_off is None:
            os.environ.pop("DT_BAR_ARCHIVE_OFF", None)
        else:
            os.environ["DT_BAR_ARCHIVE_OFF"] = self._archive_off

    def use_keys(self):
        os.environ["ALPACA_API_KEY_ID"] = KEY
        os.environ["ALPACA_API_SECRET_KEY"] = SECRET
        os.environ["APCA_API_BASE_URL"] = PAPER
        alpaca_data.reset()

    def fetch(self, handler, symbols=None):
        opener = Opener(handler)
        sleeps = []
        buf = StringIO()
        with redirect_stdout(buf):
            marks = crypto.fetch_marks(
                symbols or ["BTC"],
                NOW,
                opener=opener,
                pause=lambda seconds: sleeps.append(seconds),
                rng=MidRng(),
            )
        return marks, opener, sleeps, buf.getvalue()

    def assert_clean(self, text):
        self.assertNotIn(KEY, text)
        self.assertNotIn(SECRET, text)
        self.assertNotIn("APCA-API-KEY-ID: " + KEY, text)
        self.assertNotIn("APCA-API-SECRET-KEY: " + SECRET, text)

    def assert_data_url(self, url):
        self.assertTrue(url.startswith("https://data.alpaca.markets/"), url)
        self.assertNotIn("paper-api", url)
        self.assertNotIn("/orders", url)
        self.assertNotIn(KEY, url)
        self.assertNotIn(SECRET, url)

    def assert_stock_daily_url(self, url):
        self.assert_data_url(url)
        self.assertIn("/v2/stocks/bars", url)
        self.assertIn("feed=iex", url)
        self.assertIn("adjustment=split", url)
        self.assertIn("timeframe=1Day", url)
        self.assertIn("limit=10000", url)
        self.assertIn("start=", url)
        self.assertIn("end=", url)
        start, end = window_of(url)
        self.assertGreaterEqual((end - start).days, 300)

    def assert_crypto_daily_url(self, url):
        self.assert_data_url(url)
        self.assertIn("/v1beta3/crypto/us/bars", url)
        self.assertIn("timeframe=1Day", url)
        self.assertIn("limit=10000", url)
        self.assertIn("start=", url)
        self.assertNotIn("feed=iex", url)
        self.assertNotIn("adjustment=", url)
        start, end = window_of(url)
        self.assertGreaterEqual((end - start).days, 300)


class CryptoPriceTest(Isolated):
    def test_alpaca_close_matches_yahoo_shape_and_keeps_yahoo_volume(self):
        self.use_keys()

        def handler(request, _count):
            if "data.alpaca.markets" in request.full_url:
                self.assert_data_url(request.full_url)
                self.assertIn("/v1beta3/crypto/us/bars", request.full_url)
                self.assertIn("BTC%2FUSD", request.full_url)
                self.assertNotIn("feed=iex", request.full_url)
                self.assertNotIn("CC%2FUSD", request.full_url)
                return short_alpaca(81)
            return short_yahoo()

        marks, opener, sleeps, output = self.fetch(handler)
        yahoo = crypto.parse_yahoo(json.loads(short_yahoo()), NOW)
        mark = marks["BTC"]
        self.assertEqual(set(mark), set(yahoo))
        self.assertIsInstance(mark["closes"], list)
        self.assertIsInstance(mark["closes"][-1], type(yahoo["closes"][-1]))
        self.assertIsInstance(mark["volume"], type(yahoo["volume"]))
        self.assertEqual(mark["closes"][-1], Decimal(81))
        self.assertNotIn(Decimal(999), mark["closes"])
        self.assertEqual(mark["volume"], Decimal(40_000_000))
        self.assertNotEqual(mark["volume"], Decimal(7))
        self.assertEqual(sleeps, [])
        self.assertEqual(len([url for url in opener.urls if "data.alpaca.markets" in url]), 1)
        self.assertTrue(any("finance.yahoo.com" in url for url in opener.urls))
        self.assertEqual(opener.key_headers[0], KEY)
        self.assertEqual(opener.secret_headers[0], SECRET)
        self.assert_clean(output)

    def test_tiny_yahoo_volume_still_fails_the_gate_when_alpaca_volume_is_huge(self):
        self.use_keys()

        def handler(request, _count):
            if "data.alpaca.markets" in request.full_url:
                return alpaca_crypto(81, pairs=["BTC/USD"])
            return yahoo_chart(80, 1000)

        marks, _opener, _sleeps, output = self.fetch(handler)
        spec = crypto.read_rules(RULES)
        stats = crypto.metrics(marks["BTC"], spec, False)
        self.assertEqual(stats["volume"], Decimal(1000))
        self.assertNotEqual(stats["volume"], Decimal(999999999999))
        self.assertIn("under the $20M", stats["note"])
        self.assertFalse(crypto.qualifies(stats, True, spec))
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal(81))
        self.assert_clean(output)

    def test_keys_absent_uses_yahoo_and_does_not_call_alpaca(self):
        def handler(request, _count):
            self.assertNotIn("data.alpaca.markets", request.full_url)
            return short_yahoo()

        marks, opener, _sleeps, output = self.fetch(handler)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal(80))
        self.assertEqual(marks["BTC"]["volume"], Decimal(40_000_000))
        self.assertEqual(opener.urls, [url for url in opener.urls if "finance.yahoo.com" in url])
        self.assertIn("Alpaca keys not set; using Yahoo", output)
        self.assertEqual(output.count("Alpaca keys not set; using Yahoo"), 1)

    def test_blank_keys_are_absent(self):
        os.environ["ALPACA_API_KEY_ID"] = "  "
        os.environ["ALPACA_API_SECRET_KEY"] = "\n"
        alpaca_data.reset()

        def handler(request, _count):
            self.assertNotIn("data.alpaca.markets", request.full_url)
            return short_yahoo()

        marks, opener, _sleeps, output = self.fetch(handler)
        self.assertFalse(any("data.alpaca.markets" in url for url in opener.urls))
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal(80))
        self.assertIn("Alpaca keys not set; using Yahoo", output)

    def test_off_midnight_bar_falls_back_to_yahoo(self):
        self.use_keys()

        def handler(request, _count):
            if "data.alpaca.markets" in request.full_url:
                return alpaca_crypto(81, off_midnight=True, pairs=["BTC/USD"])
            return short_yahoo()

        marks, _opener, sleeps, output = self.fetch(handler)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal(80))
        self.assertEqual(marks["BTC"]["volume"], Decimal(40_000_000))
        self.assertEqual(sleeps, [])
        self.assertIn("no completed close", output)
        self.assert_clean(output)

    def test_rate_limit_then_success_then_yahoo_volume(self):
        self.use_keys()

        def handler(request, count):
            if "data.alpaca.markets" in request.full_url:
                self.assert_data_url(request.full_url)
                if count == 1:
                    return http_error(request, 429, retry_after=17, reason=SECRET)
                return short_alpaca(81)
            return short_yahoo()

        marks, opener, sleeps, output = self.fetch(handler)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal(81))
        self.assertEqual(marks["BTC"]["volume"], Decimal(40_000_000))
        self.assertEqual(sleeps, [17.0])
        alpaca_urls = [url for url in opener.urls if "data.alpaca.markets" in url]
        self.assertEqual(len(alpaca_urls), 2)
        self.assert_clean(output)

    def test_server_error_then_yahoo(self):
        self.use_keys()

        def handler(request, count):
            if "data.alpaca.markets" in request.full_url:
                if count < 3:
                    return http_error(request, 503, reason=SECRET)
                return short_alpaca(81)
            return short_yahoo()

        marks, _opener, sleeps, output = self.fetch(handler)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal(81))
        self.assertEqual(sleeps, [nominal(0), nominal(1)])
        self.assert_clean(output)

    def test_exhausted_429_does_not_fan_out_and_uses_yahoo(self):
        self.use_keys()

        def handler(request, _count):
            if "data.alpaca.markets" in request.full_url:
                self.assertIn("BTC%2FUSD", request.full_url)
                self.assertIn("ETH%2FUSD", request.full_url)
                return http_error(request, 429, reason=SECRET)
            return short_yahoo()

        marks, opener, sleeps, output = self.fetch(handler, ["BTC", "ETH"])
        alpaca_urls = [url for url in opener.urls if "data.alpaca.markets" in url]
        self.assertEqual(len(alpaca_urls), alpaca_data.ATTEMPTS)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal(80))
        self.assertEqual(marks["ETH"]["closes"][-1], Decimal(80))
        self.assertEqual(sleeps[:alpaca_data.ATTEMPTS - 1], [nominal(0), nominal(1)])
        self.assertIn("Alpaca failed (", output)
        self.assertIn("Using Yahoo.", output)
        self.assert_clean(output)

    def test_client_error_retries_each_pair_then_yahoo(self):
        self.use_keys()
        seen = {"batch": 0}

        def handler(request, _count):
            if "data.alpaca.markets" not in request.full_url:
                return short_yahoo()
            if "BTC%2FUSD" in request.full_url and "ETH%2FUSD" in request.full_url:
                seen["batch"] += 1
                return http_error(request, 400, reason=SECRET)
            if "BTC%2FUSD" in request.full_url:
                return short_alpaca(81)
            return json.dumps({"bars": {"ETH/USD": []}}).encode()

        marks, opener, sleeps, output = self.fetch(handler, ["BTC", "ETH"])
        self.assertEqual(seen["batch"], 1)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal(81))
        self.assertEqual(marks["ETH"]["closes"][-1], Decimal(80))
        alpaca_urls = [url for url in opener.urls if "data.alpaca.markets" in url]
        self.assertEqual(len(alpaca_urls), 3)
        self.assertEqual(sleeps[0], crypto.SYMBOL_PAUSE)
        self.assert_clean(output)

    def test_shorter_alpaca_series_keeps_yahoo_closes(self):
        self.use_keys()

        def handler(request, _count):
            if "data.alpaca.markets" in request.full_url:
                return short_alpaca(81)
            return yahoo_chart(80, 40_000_000)

        marks, _opener, _sleeps, output = self.fetch(handler)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal(80))
        self.assertGreater(len(marks["BTC"]["closes"]), 2)
        self.assertIn("shorter than the fallback", output)
        self.assert_clean(output)

    def test_listing_shorter_than_coingecko_keeps_alpaca_inside_the_window(self):
        self.use_keys()
        # 210 closes cover the 201-day screen and are shorter than CoinGecko's year.
        bars = completed_bars(210, 81)

        def handler(request, _count):
            url = request.full_url
            if "data.alpaca.markets" in url:
                self.assert_crypto_daily_url(url)
                self.assertNotIn("page_token", url)
                body = {"bars": {"BTC/USD": bars}, "echo": SECRET}
                return json.dumps(body).encode()
            if "coingecko.com" in url:
                return gecko_chart()
            return missing_yahoo()

        gecko_mark = crypto.parse_gecko(json.loads(gecko_chart()), NOW)
        self.assertGreater(len(gecko_mark["closes"]), len(bars))
        marks, opener, sleeps, output = self.fetch(handler)
        yahoo = [url for url in opener.urls if "finance.yahoo.com" in url]
        gecko = [url for url in opener.urls if "coingecko.com" in url]
        self.assertEqual(len(yahoo), crypto.QUICK_ATTEMPTS)
        self.assertNotEqual(len(yahoo), crypto.ATTEMPTS)
        self.assertEqual(len(gecko), 1)
        self.assertEqual(sleeps, [nominal(0)])
        self.assertLess(sum(sleeps), 60)
        self.assertEqual(len(marks["BTC"]["closes"]), 210)
        self.assertGreaterEqual(len(marks["BTC"]["closes"]), crypto.REQUIRED_CLOSES)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal(81))
        self.assertEqual(marks["BTC"]["volume"], Decimal(50_000_000))
        self.assertNotEqual(marks["BTC"]["volume"], Decimal(7))
        self.assertNotIn("shorter than the fallback", output)
        self.assertIn("Trying CoinGecko.", output)
        self.assert_clean(output)
        self.assertNotIn(SECRET, output)

    def test_short_alpaca_reaches_coingecko_without_eight_yahoo_tries(self):
        self.use_keys()

        def handler(request, _count):
            url = request.full_url
            if "data.alpaca.markets" in url:
                self.assert_crypto_daily_url(url)
                return short_alpaca(81)
            if "coingecko.com" in url:
                return gecko_chart()
            return missing_yahoo()

        marks, opener, sleeps, output = self.fetch(handler)
        yahoo = [url for url in opener.urls if "finance.yahoo.com" in url]
        self.assertEqual(len(yahoo), crypto.QUICK_ATTEMPTS)
        self.assertNotEqual(len(yahoo), crypto.ATTEMPTS)
        self.assertEqual(sleeps, [nominal(0)])
        self.assertTrue(all(seconds < 48 for seconds in sleeps))
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal(111))
        self.assertEqual(marks["BTC"]["volume"], Decimal(50_000_000))
        self.assertIn("shorter than the fallback", output)
        self.assertIn("Trying CoinGecko.", output)
        self.assert_clean(output)

    def test_crypto_pages_merge_across_symbols(self):
        self.use_keys()
        btc = completed_bars(220, 81)
        ada = completed_bars(220, 55)
        half = len(btc) // 2

        def handler(request, count):
            url = request.full_url
            if "data.alpaca.markets" not in url:
                return yahoo_chart(80, 40_000_000)
            self.assert_crypto_daily_url(url)
            self.assertIn("BTC%2FUSD", url)
            self.assertIn("ADA%2FUSD", url)
            if count == 1:
                self.assertNotIn("page_token", url)
                body = {
                    "bars": {"BTC/USD": btc[:half]},
                    "next_page_token": "next/page+2",
                    "echo": SECRET,
                }
            else:
                self.assertEqual(query_value(url, "page_token"), "next/page+2")
                body = {
                    "bars": {"BTC/USD": btc[half:], "ADA/USD": ada},
                    "echo": SECRET,
                }
            return json.dumps(body).encode()

        marks, opener, _sleeps, output = self.fetch(handler, ["BTC", "ADA"])
        alpaca_urls = [url for url in opener.urls if "data.alpaca.markets" in url]
        self.assertEqual(len(alpaca_urls), 2)
        self.assertEqual(marks["BTC"]["closes"][-1], Decimal(81))
        self.assertEqual(marks["ADA"]["closes"][-1], Decimal(55))
        self.assertEqual(marks["BTC"]["volume"], Decimal(40_000_000))
        self.assertNotEqual(marks["BTC"]["volume"], Decimal(7))
        self.assertNotIn("shorter than the fallback", output)
        self.assertNotIn("no completed close", output)
        self.assert_clean(output)
        self.assertNotIn("next/page+2", output)
        self.assertNotIn(SECRET, output)

    def test_success_write_keeps_the_book_shape_and_omits_keys(self):
        self.use_keys()

        def handler(request, _count):
            url = request.full_url
            if "data.alpaca.markets" in url:
                self.assert_data_url(url)
                return alpaca_crypto(81)
            if "coingecko.com" in url:
                return gecko_chart()
            return yahoo_chart(80, 40_000_000)

        opener = Opener(handler)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "crypto.json"
            path.write_text(PRODUCTION, encoding="utf-8")
            buf = StringIO()
            with redirect_stdout(buf):
                code = crypto.main(
                    ["--file", str(path), "--now", NOW.isoformat()],
                    opener=opener,
                    pause=lambda _seconds: None,
                    rng=MidRng(),
                )
            written = path.read_text(encoding="utf-8")
            book = json.loads(written)
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertEqual(book["watchlist"][0]["symbol"], "BTC")
        self.assertEqual(book["watchlist"][0]["price"], 81)
        self.assertEqual(
            set(book["watchlist"][0]),
            {"symbol", "name", "price", "chg30d", "vs200d", "ma200", "note", "barDate"},
        )
        self.assertNotIn("source", book)
        self.assert_clean(output)
        self.assert_clean(written)
        self.assertNotIn(KEY, written)
        self.assertNotIn(SECRET, written)

    def test_all_sources_fail_and_the_file_is_not_written(self):
        self.use_keys()

        def handler(request, _count):
            url = request.full_url
            if "data.alpaca.markets" in url:
                self.assert_data_url(url)
                return http_error(request, 500, reason=SECRET)
            if "coingecko.com" in url:
                return gecko_missing()
            return missing_yahoo()

        opener = Opener(handler)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "crypto.json"
            path.write_bytes(PRODUCTION.encode("utf-8"))
            before = path.read_bytes()
            buf = StringIO()
            with redirect_stdout(buf):
                code = crypto.main(
                    ["--file", str(path), "--now", NOW.isoformat()],
                    opener=opener,
                    pause=lambda _seconds: None,
                    rng=MidRng(),
                )
            after = path.read_bytes()
        output = buf.getvalue()
        self.assertEqual(code, 1)
        marked = json.loads(after.decode("utf-8"))
        original = json.loads(before.decode("utf-8"))
        self.assertTrue(marked.get("stale"))
        self.assertEqual(marked.get("watchlist"), original.get("watchlist"))
        self.assertFalse(path.with_name("crypto.json.tmp").exists())
        self.assertIn("File not written.", output)
        self.assertNotIn("Updated ", output)
        self.assert_clean(output)
        self.assertEqual(opener.key_headers[0], KEY)
        self.assertEqual(opener.secret_headers[0], SECRET)
        self.assertNotIn(KEY, output)
        self.assertNotIn(SECRET, output)


class StockPriceTest(Isolated):
    def test_batch_uses_iex_and_ignores_the_paper_host(self):
        self.use_keys()

        def handler(request, _count):
            self.assert_data_url(request.full_url)
            self.assertIn("/v2/stocks/bars", request.full_url)
            self.assert_stock_daily_url(request.full_url)
            self.assertIn("timeframe=1Day", request.full_url)
            self.assertIn("BRK.B", request.full_url)
            self.assertIn("AAPL,MSFT,BRK.B", request.full_url)
            return json.dumps({"bars": {}}).encode()

        opener = Opener(handler)
        buf = StringIO()
        with redirect_stdout(buf):
            alpaca_data.prefetch_stock_daily(
                ["AAPL", "MSFT", "BRK-B"],
                "5d",
                opener=opener,
                pause=lambda _seconds: None,
                rng=MidRng(),
                now=NOW,
            )
        self.assertEqual(len(opener.urls), 1)
        self.assertEqual(alpaca_data.stock_bars("BRK-B", "5d"), [])
        self.assert_clean(buf.getvalue())

    def prefetch(self, symbols, handler):
        opener = Opener(handler)
        sleeps = []
        buf = StringIO()
        with redirect_stdout(buf):
            alpaca_data.prefetch_stock_daily(
                symbols,
                "5d",
                opener=opener,
                pause=lambda seconds: sleeps.append(seconds),
                rng=MidRng(),
                now=NOW,
            )
        return opener, sleeps, buf.getvalue()

    def test_stock_bars_request_split_only_adjustment(self):
        self.use_keys()
        opener, _sleeps, output = self.prefetch(["AAPL"], lambda request, _count: json.dumps({"bars": {}}).encode())
        self.assertEqual(alpaca_data.STOCK_ADJUSTMENT, "split")
        self.assertIn("adjustment=split", opener.urls[0])
        self.assertNotIn("adjustment=all", opener.urls[0])
        self.assert_clean(output)

    def test_429_retries_each_symbol_and_skips_only_the_one_still_limited(self):
        self.use_keys()
        day = datetime(2026, 11, 20, 5, 0, tzinfo=timezone.utc)

        def handler(request, _count):
            query = urllib.parse.parse_qs(urllib.parse.urlparse(request.full_url).query)
            asked = query["symbols"][0].split(",")
            if len(asked) > 1 or asked == ["MSFT"]:
                return http_error(request, 429, reason=SECRET)
            return json.dumps({"bars": {asked[0]: [stock_ohlc(day, 10)]}}).encode()

        opener, sleeps, output = self.prefetch(["AAPL", "MSFT", "NVDA"], handler)
        asked = [urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["symbols"][0] for url in opener.urls]
        self.assertEqual(asked[:alpaca_data.ATTEMPTS], ["AAPL,MSFT,NVDA"] * alpaca_data.ATTEMPTS)
        self.assertEqual(asked.count("AAPL"), 1)
        self.assertEqual(asked.count("MSFT"), alpaca_data.ATTEMPTS)
        self.assertEqual(asked.count("NVDA"), 1)
        self.assertEqual([bar["close"] for bar in alpaca_data.stock_bars("AAPL", "5d")], [10.0])
        self.assertEqual([bar["close"] for bar in alpaca_data.stock_bars("NVDA", "5d")], [10.0])
        self.assertEqual(alpaca_data.stock_bars("MSFT", "5d"), [])
        self.assertEqual(sleeps[:2], [nominal(0), nominal(1)])
        self.assertIn("Alpaca rate limit: skipped 1 symbol(s) after retries: MSFT", output)
        self.assert_clean(output)

    def test_429_on_one_batch_no_longer_drops_later_batches(self):
        self.use_keys()
        day = datetime(2026, 11, 20, 5, 0, tzinfo=timezone.utc)
        symbols = ["S" + str(index) for index in range(alpaca_data.CHUNK + 2)]
        first_batch = set(symbols[:alpaca_data.CHUNK])

        def handler(request, _count):
            query = urllib.parse.parse_qs(urllib.parse.urlparse(request.full_url).query)
            asked = query["symbols"][0].split(",")
            if set(asked) & first_batch:
                return http_error(request, 429, reason=SECRET)
            return json.dumps({"bars": {symbol: [stock_ohlc(day, 7)] for symbol in asked}}).encode()

        _opener, _sleeps, output = self.prefetch(symbols, handler)
        for symbol in symbols[:alpaca_data.CHUNK]:
            self.assertEqual(alpaca_data.stock_bars(symbol, "5d"), [])
        for symbol in symbols[alpaca_data.CHUNK:]:
            self.assertEqual([bar["close"] for bar in alpaca_data.stock_bars(symbol, "5d")], [7.0])
        self.assertIn("Alpaca rate limit: skipped " + str(alpaca_data.CHUNK) + " symbol(s)", output)
        self.assert_clean(output)

    def test_429_on_a_single_symbol_skips_only_it(self):
        self.use_keys()
        opener, _sleeps, output = self.prefetch(["AAPL"], lambda request, _count: http_error(request, 429, reason=SECRET))
        self.assertEqual(len(opener.urls), alpaca_data.ATTEMPTS)
        self.assertEqual(alpaca_data.stock_bars("AAPL", "5d"), [])
        self.assertIn("Alpaca rate limit: skipped AAPL after retries", output)
        self.assert_clean(output)

    def test_pages_follow_the_token_without_logging_it(self):
        self.use_keys()
        first = datetime(2026, 1, 2, 5, 0, tzinfo=timezone.utc)
        second = datetime(2026, 1, 5, 5, 0, tzinfo=timezone.utc)

        def handler(request, count):
            self.assert_data_url(request.full_url)
            if count == 1:
                body = {"bars": {"AAPL": [stock_ohlc(first, 10)]}, "next_page_token": "page-2"}
            else:
                self.assertIn("page_token=page-2", request.full_url)
                body = {"bars": {"AAPL": [stock_ohlc(second, 12, volume=222)]}}
            return json.dumps(body).encode()

        opener = Opener(handler)
        alpaca_data.prefetch_stock_daily(
            ["AAPL"],
            "5d",
            opener=opener,
            pause=lambda _seconds: None,
            rng=MidRng(),
            now=NOW,
        )
        bars = alpaca_data.stock_bars("AAPL", "5d")
        self.assertEqual([bar["close"] for bar in bars], [10.0, 12.0])
        self.assertNotIn("volume", bars[0])
        self.assertEqual(len(opener.urls), 2)
        self.assert_stock_daily_url(opener.urls[0])
        self.assertIn("page_token=page-2", opener.urls[1])

    def test_pages_split_across_symbols_and_drop_duplicate_stamps(self):
        self.use_keys()
        first = datetime(2026, 6, 1, 5, 0, tzinfo=timezone.utc)
        second = datetime(2026, 6, 2, 5, 0, tzinfo=timezone.utc)

        def handler(request, count):
            self.assert_stock_daily_url(request.full_url)
            if count == 1:
                self.assertNotIn("page_token", request.full_url)
                body = {
                    "bars": {
                        "AAPL": [stock_ohlc(first, 10)],
                        "MSFT": [stock_ohlc(first, 20)],
                    },
                    "next_page_token": "next/page+2",
                    "echo": SECRET,
                }
            elif count == 2:
                self.assertEqual(query_value(request.full_url, "page_token"), "next/page+2")
                body = {
                    "bars": {"MSFT": [stock_ohlc(first, 99), stock_ohlc(second, 21)]},
                    "next_page_token": "page-3",
                    "echo": SECRET,
                }
            else:
                self.assertEqual(query_value(request.full_url, "page_token"), "page-3")
                body = {"bars": {"AAPL": [stock_ohlc(second, 11, volume=222)]}, "echo": SECRET}
            return json.dumps(body).encode()

        opener = Opener(handler)
        buf = StringIO()
        with redirect_stdout(buf):
            alpaca_data.prefetch_stock_daily(
                ["AAPL", "MSFT"],
                "2y",
                opener=opener,
                pause=lambda _seconds: None,
                rng=MidRng(),
                now=NOW,
            )
        apple = alpaca_data.stock_bars("AAPL", "2y")
        microsoft = alpaca_data.stock_bars("MSFT", "2y")
        self.assertEqual([bar["close"] for bar in apple], [10.0, 11.0])
        self.assertEqual([bar["close"] for bar in microsoft], [20.0, 21.0])
        self.assertNotIn("volume", apple[0])
        self.assertNotIn(222, apple[1].values())
        self.assertEqual(len(opener.urls), 3)
        output = buf.getvalue()
        self.assert_clean(output)
        self.assertNotIn("next/page+2", output)
        self.assertNotIn(SECRET, output)

    def test_page_cap_does_not_keep_a_truncated_series(self):
        self.use_keys()
        original = alpaca_data.PAGE_CAP
        alpaca_data.PAGE_CAP = 2
        try:
            def handler(request, count):
                self.assert_stock_daily_url(request.full_url)
                moment = datetime(2026, 6, count, 5, 0, tzinfo=timezone.utc)
                body = {
                    "bars": {"AAPL": [stock_ohlc(moment, count)]},
                    "next_page_token": "again-" + str(count),
                    "echo": SECRET,
                }
                return json.dumps(body).encode()

            opener = Opener(handler)
            buf = StringIO()
            with redirect_stdout(buf):
                alpaca_data.prefetch_stock_daily(
                    ["AAPL"],
                    "2y",
                    opener=opener,
                    pause=lambda _seconds: None,
                    rng=MidRng(),
                    now=NOW,
                )
        finally:
            alpaca_data.PAGE_CAP = original
        self.assertEqual(alpaca_data.stock_bars("AAPL", "2y"), [])
        self.assertEqual(len(opener.urls), 2)
        output = buf.getvalue()
        self.assertIn("history page limit", output)
        self.assertIn("Using Yahoo.", output)
        self.assert_clean(output)
        self.assertNotIn(SECRET, output)

    def test_daily_history_covers_the_indicator_window(self):
        screen = alpaca_data.history_days("2y", "1Day")
        self.assertGreaterEqual(screen, 300)
        self.assertGreaterEqual(
            screen,
            alpaca_data.calendar_days_for_sessions(alpaca_data.SCREEN_SESSIONS),
        )
        self.assertGreaterEqual(alpaca_data.history_days("6mo", "1Day"), 300)
        self.assertGreaterEqual(alpaca_data.history_days("5d", "1Day"), 300)
        self.assertGreaterEqual(alpaca_data.history_days("3mo", "1Day"), 300)
        self.assertGreaterEqual(alpaca_data.crypto_history_days(), 300)
        self.assertGreaterEqual(alpaca_data.crypto_history_days(), crypto.REQUIRED_CLOSES)
        self.assertEqual(alpaca_data.history_days("1d", "1Min"), alpaca_data.SPAN_DAYS["1d"])
        self.assertLess(alpaca_data.history_days("1d", "1Min"), 30)
        self.assertGreaterEqual(alpaca_data.history_days("5d", "1Min"), 7)
        self.assertGreaterEqual(alpaca_data.history_days("10d", "5Min"), 14)

    def test_overlay_keeps_yahoo_volume_and_session_timestamp(self):
        yahoo_time = datetime(2026, 1, 2, 14, 30, tzinfo=timezone.utc)
        alpaca_time = datetime(2026, 1, 2, 5, 0, tzinfo=timezone.utc)
        summer_yahoo = datetime(2026, 7, 2, 13, 30, tzinfo=timezone.utc)
        summer_alpaca = datetime(2026, 7, 2, 4, 0, tzinfo=timezone.utc)
        yahoo = [
            {"time": int(yahoo_time.timestamp()), "open": 9, "high": 11, "low": 8, "close": 10, "volume": 2_000_000},
            {"time": int(summer_yahoo.timestamp()), "open": 9, "high": 11, "low": 8, "close": 10, "volume": 2_000_000},
        ]
        alpaca = [
            {"time": int(alpaca_time.timestamp()), "open": 9.5, "high": 12, "low": 9, "close": 11.5, "volume": 100},
            {"time": int(summer_alpaca.timestamp()), "open": 9.5, "high": 12, "low": 9, "close": 11.5, "volume": 100},
        ]
        merged = alpaca_data.overlay_daily(yahoo, alpaca)
        self.assertEqual(len(merged), 2)
        for bar, original in zip(merged, yahoo):
            self.assertEqual(set(bar), {"time", "open", "high", "low", "close", "volume"})
            self.assertEqual(bar["time"], original["time"])
            self.assertEqual(bar["volume"], 2_000_000)
            self.assertEqual(bar["close"], 11.5)
            self.assertNotEqual(bar["volume"], 100)
        prior = [bar["volume"] for bar in merged]
        dollar = merged[-1]["close"] * screener.mean(prior)
        iex_dollar = merged[-1]["close"] * 100
        self.assertGreaterEqual(dollar, 2_000_000)
        self.assertLess(iex_dollar, 2_000_000)

    def test_fetch_bars_uses_alpaca_ohlc_and_yahoo_volume(self):
        self.use_keys()
        yahoo_time = datetime(2026, 1, 2, 14, 30, tzinfo=timezone.utc)
        alpaca_time = datetime(2026, 1, 2, 5, 0, tzinfo=timezone.utc)
        alpaca_data.note_stock_span("5d", {
            "AAPL": [{
                "time": int(alpaca_time.timestamp()),
                "open": 11,
                "high": 13,
                "low": 10,
                "close": 12.5,
                "volume": 111,
            }],
        })
        body = json.dumps({
            "chart": {
                "result": [{
                    "meta": {"currency": "USD", "instrumentType": "EQUITY", "shortName": "Apple", "exchangeName": "NMS"},
                    "timestamp": [int(yahoo_time.timestamp())],
                    "indicators": {"quote": [{
                        "open": [9],
                        "high": [11],
                        "low": [8],
                        "close": [10],
                        "volume": [8_000_000],
                    }]},
                }]
            }
        }).encode()
        original = screener.read_url
        screener.read_url = lambda opener, url, timeout, attempts=4, user_agent=None: body
        try:
            bars, name, exchange = screener.fetch_bars("AAPL", screener.Gate(0), None, "5d", 1)
        finally:
            screener.read_url = original
        self.assertEqual(name, "Apple")
        self.assertEqual(exchange, "NMS")
        self.assertEqual(set(bars[0]), {"time", "open", "high", "low", "close", "volume"})
        self.assertEqual(bars[0]["close"], 12.5)
        self.assertEqual(bars[0]["volume"], 8_000_000)
        self.assertEqual(bars[0]["time"], int(yahoo_time.timestamp()))
        self.assertNotIn(111, bars[0].values())

    def test_price_only_quote_uses_alpaca_close_without_iex_volume(self):
        self.use_keys()
        moment = datetime(2026, 1, 2, 5, 0, tzinfo=timezone.utc)
        alpaca_data.note_stock_span("5d", {
            "AAPL": [alpaca_data.stock_bar(stock_ohlc(moment, 12.5, volume=111))],
        })

        def down(opener, url, timeout, attempts=4, user_agent=None):
            raise urllib.error.URLError("yahoo down")

        original = screener.read_url
        screener.read_url = down
        try:
            bars, _name, _exchange = screener.fetch_bars(
                "AAPL", screener.Gate(0), None, "5d", 1, price_only=True
            )
            with self.assertRaises(urllib.error.URLError):
                screener.fetch_bars("AAPL", screener.Gate(0), None, "5d", 1, price_only=False)
        finally:
            screener.read_url = original
        self.assertEqual(bars[0]["close"], 12.5)
        self.assertIsNone(bars[0]["volume"])
        self.assertNotIn(111, bars[0].values())
        self.assertEqual(set(bars[0]), {"time", "open", "high", "low", "close", "volume"})

    def test_screen_without_yahoo_does_not_return_iex_volume(self):
        self.use_keys()
        moment = datetime(2026, 1, 2, 5, 0, tzinfo=timezone.utc)
        alpaca_data.note_stock_span("2y", {
            "AAPL": [alpaca_data.stock_bar(stock_ohlc(moment, 12.5, volume=111))],
        })
        original = screener.read_url

        def down(opener, url, timeout, attempts=4, user_agent=None):
            raise RuntimeError("yahoo down")

        screener.read_url = down
        try:
            with self.assertRaises(RuntimeError) as caught:
                screener.fetch_bars("AAPL", screener.Gate(0), None, "2y", 1, price_only=False)
        finally:
            screener.read_url = original
        self.assertIn("yahoo down", str(caught.exception))
        self.assertNotIn("12.5", str(caught.exception))


class DayTradePriceTest(Isolated):
    def test_minute_overlay_lines_up_by_minute_after_split_only_change(self):
        """The overlay matches bars by minute (session for daily), never by price, so the
        split-only request changes price levels only where a dividend was paid, not alignment."""
        self.use_keys()
        base = datetime(2026, 11, 20, 14, 30, tzinfo=timezone.utc)
        yahoo = [self.bar(base + timedelta(minutes=i), 100 + i, 1000 + i) for i in range(5)]
        alpaca = []
        for i in (1, 2, 4):
            b = alpaca_data.trade_bar({"t": (base + timedelta(minutes=i)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                       "o": 50.1, "h": 50.6, "l": 49.9, "c": 50.5, "v": 7})
            alpaca.append(b)
        merged = alpaca_data.overlay_trade_bars([dict(b) for b in yahoo], alpaca, daily=False)
        self.assertEqual([b["t"] for b in merged], [b["t"] for b in yahoo])
        self.assertEqual([b["c"] for b in merged], [100, 50.5, 50.5, 103, 50.5])
        self.assertEqual([b["v"] for b in merged], [b["v"] for b in yahoo])
        seen = []

        def handler(request, _count):
            seen.append(request.full_url)
            return json.dumps({"bars": {}}).encode()

        alpaca_data.trade_bars("AAPL", "1m", "1d", opener=Opener(handler), pause=lambda _s: None, rng=MidRng(), now=NOW)
        self.assertTrue(seen and all("adjustment=split" in url for url in seen), seen)

    def test_minute_bars_are_archived_per_run_and_pruned(self):
        import gzip
        import tempfile
        self.use_keys()
        base = datetime(2026, 11, 20, 14, 30, tzinfo=timezone.utc)
        yahoo = [self.bar(base + timedelta(minutes=i), 100 + i, 1000 + i) for i in range(3)]
        with tempfile.TemporaryDirectory() as tmp:
            old_archive, old_run = dtlib.ARCHIVE, dtlib._archive_run
            dtlib.ARCHIVE, dtlib._archive_run = os.path.join(tmp, "archive"), None
            try:
                os.environ.pop("DT_BAR_ARCHIVE_OFF", None)
                os.makedirs(os.path.join(dtlib.ARCHIVE, "2020-01-02"))
                open(os.path.join(dtlib.ARCHIVE, "2020-01-02", "093000.json.gz"), "wb").close()
                meta = {"shortName": "Apple"}
                dtlib.chart("AAPL", "1m", "5d", yahoo_fetch=lambda *a: (meta, [dict(b) for b in yahoo]))
                dtlib.chart("MSFT", "1m", "5d", yahoo_fetch=lambda *a: (meta, [dict(b) for b in yahoo]))
                dtlib.chart("AAPL", "1d", "3mo", yahoo_fetch=lambda *a: (meta, [dict(b) for b in yahoo]))
                days = sorted(os.listdir(dtlib.ARCHIVE))
                self.assertNotIn("2020-01-02", days)
                self.assertEqual(len(days), 1)
                files = os.listdir(os.path.join(dtlib.ARCHIVE, days[0]))
                self.assertEqual(len(files), 1)
                with gzip.open(os.path.join(dtlib.ARCHIVE, days[0], files[0]), "rt", encoding="utf-8") as fh:
                    doc = json.load(fh)
                self.assertEqual(sorted(doc), ["AAPL|1m|5d|0", "MSFT|1m|5d|0"])
                self.assertEqual(doc["AAPL|1m|5d|0"]["t0"], yahoo[0]["t"])
                self.assertEqual(doc["AAPL|1m|5d|0"]["bars"], [[i, b["o"], b["h"], b["l"], b["c"], b["v"]] for i, b in enumerate(yahoo)])
            finally:
                dtlib.ARCHIVE, dtlib._archive_run = old_archive, old_run

    def bar(self, moment, close, volume):
        return {
            "t": int(moment.timestamp()),
            "dt": moment.astimezone(dtlib.ET),
            "o": close - 0.4,
            "h": close + 0.6,
            "l": close - 0.8,
            "c": close,
            "v": volume,
        }

    def test_overlay_keeps_rvol_weights_and_premarket_yahoo_bars(self):
        pre = datetime(2026, 1, 2, 13, 0, tzinfo=timezone.utc)
        regular = datetime(2026, 1, 2, 14, 30, tzinfo=timezone.utc)
        later = datetime(2026, 1, 2, 15, 0, tzinfo=timezone.utc)
        yahoo = [self.bar(pre, 10, 500_000), self.bar(regular, 10.5, 800_000), self.bar(later, 10.4, 900_000)]
        alpaca = [
            {**self.bar(regular, 11, 50), "v": 50},
            {**self.bar(later, 11.2, 40), "v": 40},
        ]
        merged = alpaca_data.overlay_trade_bars(yahoo, alpaca, daily=False)
        self.assertEqual(set(merged[0]), {"t", "dt", "o", "h", "l", "c", "v"})
        self.assertEqual(merged[0]["c"], 10)
        self.assertEqual(merged[0]["v"], 500_000)
        self.assertEqual(merged[1]["c"], 11)
        self.assertEqual(merged[1]["v"], 800_000)
        self.assertEqual(merged[2]["c"], 11.2)
        self.assertEqual(merged[2]["v"], 900_000)

        def ratio(bars):
            base = sum(bar["v"] for bar in bars[:-1]) / (len(bars) - 1)
            return bars[-1]["v"] / base

        iex = [dict(bar, v=50) for bar in yahoo]
        self.assertEqual(ratio(merged), ratio(yahoo))
        self.assertGreaterEqual(ratio(merged), 1)
        self.assertNotEqual(ratio(merged), ratio(iex))
        daily_yahoo = self.bar(datetime(2026, 1, 2, 14, 30, tzinfo=timezone.utc), 10, 2_000_000)
        daily_alpaca = self.bar(datetime(2026, 1, 2, 5, 0, tzinfo=timezone.utc), 12, 100)
        daily = alpaca_data.overlay_trade_bars([daily_yahoo], [daily_alpaca], daily=True)
        self.assertEqual(daily[0]["t"], daily_yahoo["t"])
        self.assertEqual(daily[0]["c"], 12)
        self.assertEqual(daily[0]["v"], 2_000_000)

    def test_chart_overlays_alpaca_ohlc_on_yahoo_volume(self):
        self.use_keys()
        moment = datetime(2026, 1, 2, 15, 0, tzinfo=timezone.utc)
        yahoo_bar = self.bar(moment, 10.5, 800_000)

        def yahoo_fetch(sym, interval, rng, prepost):
            return {"shortName": "Apple", "instrumentType": "EQUITY"}, [dict(yahoo_bar)]

        def handler(request, count):
            self.assert_data_url(request.full_url)
            self.assertIn("feed=iex", request.full_url)
            self.assertIn("timeframe=1Min", request.full_url)
            self.assertIn("adjustment=split", request.full_url)
            self.assertIn("start=", request.full_url)
            start, end = window_of(request.full_url)
            self.assertEqual((end - start).days, alpaca_data.history_days("1d", "1Min"))
            self.assertLess((end - start).days, 30)
            if count == 1:
                return http_error(request, 429, retry_after=9, reason=SECRET)
            body = {"bars": {"AAPL": [stock_ohlc(moment, 10.75, volume=8675309)]}, "echo": SECRET}
            return json.dumps(body).encode()

        opener = Opener(handler)
        sleeps = []
        buf = StringIO()
        with redirect_stdout(buf):
            meta, bars = dtlib.chart(
                "AAPL",
                "1m",
                "1d",
                yahoo_fetch=yahoo_fetch,
                opener=opener,
                pause=lambda seconds: sleeps.append(seconds),
                random_rng=MidRng(),
            )
        self.assertEqual(meta["shortName"], "Apple")
        self.assertEqual(set(bars[0]), {"t", "dt", "o", "h", "l", "c", "v"})
        self.assertEqual(bars[0]["c"], 10.75)
        self.assertEqual(bars[0]["v"], 800_000)
        self.assertNotEqual(bars[0]["v"], 8675309)
        self.assertEqual(sleeps, [9.0])
        self.assert_clean(buf.getvalue())

    def test_keys_absent_chart_does_not_call_alpaca(self):
        moment = datetime(2026, 1, 2, 15, 0, tzinfo=timezone.utc)
        yahoo_bar = self.bar(moment, 10.5, 800_000)

        def yahoo_fetch(sym, interval, rng, prepost):
            return {"shortName": "Apple"}, [dict(yahoo_bar)]

        def handler(request, _count):
            raise AssertionError("Alpaca was called")

        buf = StringIO()
        with redirect_stdout(buf):
            _meta, bars = dtlib.chart(
                "AAPL",
                "1m",
                "1d",
                yahoo_fetch=yahoo_fetch,
                opener=Opener(handler),
                pause=lambda _seconds: None,
            )
        self.assertEqual(bars[0]["c"], 10.5)
        self.assertEqual(bars[0]["v"], 800_000)
        self.assertIn("Alpaca keys not set; using Yahoo", buf.getvalue())

    def test_missing_yahoo_volume_does_not_return_iex_bars(self):
        self.use_keys()
        moment = datetime(2026, 1, 2, 15, 0, tzinfo=timezone.utc)

        def yahoo_fetch(sym, interval, rng, prepost):
            raise dtlib.DataError("no chart for AAPL")

        def handler(request, _count):
            body = {"bars": {"AAPL": [stock_ohlc(moment, 10.75, volume=8675309)]}}
            return json.dumps(body).encode()

        buf = StringIO()
        with redirect_stdout(buf):
            with self.assertRaises(dtlib.DataError):
                dtlib.chart(
                    "AAPL",
                    "1m",
                    "1d",
                    yahoo_fetch=yahoo_fetch,
                    opener=Opener(handler),
                    pause=lambda _seconds: None,
                    random_rng=MidRng(),
                )
        output = buf.getvalue()
        self.assertIn("not using IEX volume", output)
        self.assertNotIn("8675309", output)
        self.assert_clean(output)

    def test_alpaca_failure_message_drops_the_key(self):
        self.use_keys()
        moment = datetime(2026, 1, 2, 15, 0, tzinfo=timezone.utc)
        yahoo_bar = self.bar(moment, 10.5, 800_000)

        def yahoo_fetch(sym, interval, rng, prepost):
            return {"shortName": "Apple"}, [dict(yahoo_bar)]

        def handler(request, _count):
            return urllib.error.URLError(SECRET)

        buf = StringIO()
        with redirect_stdout(buf):
            _meta, bars = dtlib.chart(
                "AAPL",
                "1m",
                "1d",
                yahoo_fetch=yahoo_fetch,
                opener=Opener(handler),
                pause=lambda _seconds: None,
                random_rng=MidRng(),
            )
        output = buf.getvalue()
        self.assertEqual(bars[0]["c"], 10.5)
        self.assertEqual(bars[0]["v"], 800_000)
        self.assertIn("Alpaca failed (", output)
        self.assert_clean(output)
        self.assertEqual(alpaca_data.redact(KEY + " " + SECRET + " tail"), "[redacted] [redacted] tail")


class SipDailyBatchTest(Isolated):
    def test_multi_maps_class_shares_and_uses_sip(self):
        self.use_keys()
        seen = []

        def handler(request, _count):
            self.assert_data_url(request.full_url)
            self.assertIn("feed=sip", request.full_url)
            self.assertNotIn("feed=iex", request.full_url)
            symbols = query_value(request.full_url, "symbols")
            seen.append(symbols)
            self.assertIn("UHAL.B", symbols)
            self.assertIn("BRK.B", symbols)
            self.assertNotIn("UHAL-B", symbols)
            self.assertNotIn("BRK-B", symbols)
            stamp = "2026-12-22T05:00:00Z"
            payload = {
                "bars": {
                    "UHAL.B": [{"t": stamp, "o": 44.0, "h": 45.0, "l": 43.5, "c": 44.5, "v": 800000}],
                    "BRK.B": [{"t": stamp, "o": 500.0, "h": 505.0, "l": 498.0, "c": 502.0, "v": 900000}],
                    "NNI": [{"t": stamp, "o": 10.0, "h": 11.0, "l": 9.5, "c": 10.5, "v": 100000}],
                }
            }
            return json.dumps(payload).encode()

        opener = Opener(handler)
        start = datetime(2026, 12, 22, tzinfo=timezone.utc)
        end = datetime(2026, 12, 24, tzinfo=timezone.utc)
        found = alpaca_data.sip_daily_bars_multi(
            ["UHAL-B", "BRK-B", "NNI"],
            start,
            end,
            opener=opener,
            pause=lambda _seconds: None,
            rng=MidRng(),
        )
        self.assertEqual(len(opener.urls), 1)
        self.assertEqual(seen, ["UHAL.B,BRK.B,NNI"])
        self.assertEqual(found["UHAL-B"][0]["close"], 44.5)
        self.assertEqual(found["BRK-B"][0]["close"], 502.0)
        self.assertEqual(found["NNI"][0]["volume"], 100000)
        self.assertNotIn("UHAL.B", found)
        self.assert_clean(json.dumps(found))

    def test_multi_chunks_a_large_symbol_list(self):
        self.use_keys()

        def handler(request, _count):
            self.assertIn("feed=sip", request.full_url)
            symbols = query_value(request.full_url, "symbols").split(",")
            self.assertLessEqual(len(symbols), alpaca_data.SIP_CHUNK)
            bars = {
                symbol: [{"t": "2026-12-22T05:00:00Z", "o": 10, "h": 11, "l": 9, "c": 10.5, "v": 1000}]
                for symbol in symbols
            }
            return json.dumps({"bars": bars}).encode()

        opener = Opener(handler)
        names = ["S" + str(index) for index in range(alpaca_data.SIP_CHUNK + 5)]
        found = alpaca_data.sip_daily_bars_multi(
            names,
            datetime(2026, 12, 22, tzinfo=timezone.utc),
            datetime(2026, 12, 24, tzinfo=timezone.utc),
            opener=opener,
            pause=lambda _seconds: None,
            rng=MidRng(),
        )
        self.assertEqual(len(opener.urls), 2)
        self.assertEqual(len(found), len(names))

    def test_multi_deadline_stops_before_the_next_chunk(self):
        self.use_keys()
        opener = Opener(lambda request, _count: json.dumps({"bars": {}}).encode())
        found = alpaca_data.sip_daily_bars_multi(
            ["NNI", "IBCP"],
            datetime(2026, 12, 22, tzinfo=timezone.utc),
            datetime(2026, 12, 24, tzinfo=timezone.utc),
            opener=opener,
            pause=lambda _seconds: None,
            rng=MidRng(),
            deadline=0,
        )
        self.assertEqual(found, {})
        self.assertEqual(opener.urls, [])

    def test_multi_records_http_error_without_keys(self):
        self.use_keys()

        def handler(request, _count):
            return http_error(request, 403, reason=SECRET)

        opener = Opener(handler)
        errors = {}
        found = alpaca_data.sip_daily_bars_multi(
            ["UHAL-B"],
            datetime(2026, 12, 22, tzinfo=timezone.utc),
            datetime(2026, 12, 24, tzinfo=timezone.utc),
            opener=opener,
            pause=lambda _seconds: None,
            rng=MidRng(),
            errors=errors,
        )
        self.assertEqual(found, {})
        self.assertIn("UHAL-B", errors)
        self.assertIn("403", errors["UHAL-B"])
        self.assertNotIn(KEY, errors["UHAL-B"])
        self.assertNotIn(SECRET, errors["UHAL-B"])

    def test_deadline_caps_request_timeout_and_skips_retry_when_spent(self):
        import time

        self.use_keys()
        seen = []

        def handler(request, _count):
            seen.append(True)
            time.sleep(0.25)
            raise TimeoutError("slow")

        opener = Opener(handler)
        # Opener.open ignores timeout in this helper, so wrap it.
        original_open = opener.open

        def open_with_timeout(request, timeout=30):
            opener.timeouts = getattr(opener, "timeouts", [])
            opener.timeouts.append(timeout)
            return original_open(request, timeout)

        opener.open = open_with_timeout
        deadline = time.monotonic() + 0.2
        started = time.monotonic()
        errors = {}
        found = alpaca_data.sip_daily_bars_multi(
            ["NNI"],
            datetime(2026, 12, 22, tzinfo=timezone.utc),
            datetime(2026, 12, 24, tzinfo=timezone.utc),
            opener=opener,
            pause=lambda _seconds: None,
            rng=MidRng(),
            deadline=deadline,
            errors=errors,
        )
        elapsed = time.monotonic() - started
        self.assertEqual(found, {})
        self.assertTrue(opener.timeouts)
        self.assertLessEqual(opener.timeouts[0], 0.25)
        self.assertEqual(len(opener.urls), 1)
        self.assertLess(elapsed, 0.7)
        self.assertIn("NNI", errors)
        self.assertNotIn(KEY, errors["NNI"])
        self.assertNotIn(SECRET, errors["NNI"])


class WorkflowTest(Isolated):
    def test_crons_are_unchanged_and_secrets_are_on_the_fetch_step_only(self):
        expected = {
            "crypto-refresh.yml": ["- cron: '15 0 * * *'"],
            # No schedule: the Cloudflare Worker in workers/cron-dispatch/ dispatches it.
            "stock-quote-refresh.yml": [],
            "stock-screener.yml": [
                "- cron: '30 20 * * 1-5'",
                "- cron: '30 21 * * 1-5'",
                "- cron: '37 22 * * 1-5'",
                "- cron: '41 23 * * 1-5'",
                "- cron: '43 1 * * 2-6'",
                "- cron: '15 12 * * 0'",
            ],
            # The Worker starts the book; these two are only a late backup for the close review.
            "day-trade.yml": [
                "- cron: '29 20 * * 1-5'",
                "- cron: '29 21 * * 1-5'",
            ],
        }
        for name, crons in expected.items():
            text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            found = [line.strip() for line in text.splitlines() if "cron:" in line]
            self.assertEqual(found, crons, name)
            self.assertEqual(text.count("ALPACA_API_KEY_ID: ${{ secrets.ALPACA_API_KEY_ID }}"), 1, name)
            self.assertEqual(text.count("ALPACA_API_SECRET_KEY: ${{ secrets.ALPACA_API_SECRET_KEY }}"), 1, name)
            self.assertEqual(text.count("APCA_API_BASE_URL: ${{ secrets.APCA_API_BASE_URL }}"), 1, name)
            self.assertNotIn("ALPACA_API_KEY_ID", text.split("jobs:", 1)[1].split("steps:", 1)[0])

    def test_client_never_reads_the_trading_host_or_places_an_order(self):
        text = (ROOT / "scripts" / "alpaca_data.py").read_text(encoding="utf-8")
        self.assertIn("https://data.alpaca.markets", text)
        self.assertNotIn('os.environ.get("APCA_API_BASE_URL")', text)
        self.assertNotIn("os.environ[\"APCA_API_BASE_URL\"]", text)
        self.assertNotIn("/v2/orders", text)
        self.assertNotIn("paper-api.alpaca.markets", text)
        self.assertNotIn(KEY, text)
        self.assertNotIn(SECRET, text)


if __name__ == "__main__":
    unittest.main()
