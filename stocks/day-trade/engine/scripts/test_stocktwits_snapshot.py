#!/usr/bin/env python3
"""StockTwits snapshot counts and fail-closed rules. Mocked HTTP, no network."""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime, timezone
from email.message import Message
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stocktwits_snapshot as S


NOW = datetime(2026, 12, 18, 23, 5, 0, tzinfo=timezone.utc)


def _message(created_at, sentiment="__omit__"):
    entities = {"media": []}
    if sentiment != "__omit__":
        entities["sentiment"] = sentiment
    return {
        "id": 1,
        "body": "fixture post",
        "created_at": created_at,
        "entities": entities,
    }


def _stream(messages, watchlist_count=100, ticker="SPY"):
    return {
        "symbol": {"symbol": ticker, "watchlist_count": watchlist_count},
        "messages": messages,
        "response": {"status": 200},
    }


class FakeResponse:
    def __init__(self, payload, status=200):
        self._raw = payload if isinstance(payload, (bytes, bytearray)) else json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self):
        return self._raw

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def http_error(code, url="https://api.stocktwits.com/api/2/streams/symbol/SPY.json"):
    return urllib.error.HTTPError(url, code, "error", hdrs=Message(), fp=io.BytesIO(b"{}"))


class StocktwitsSnapshotTests(unittest.TestCase):
    def test_normal_stream_counts_bullish_and_bearish(self):
        payload = _stream(
            [
                _message("2026-12-18T20:00:00Z", {"basic": "Bullish"}),
                _message("2026-12-18T19:00:00Z", {"basic": "Bearish"}),
                _message("2026-12-18T18:30:00Z", {"basic": "Bullish"}),
                _message("2026-12-18T18:00:00Z", None),
            ],
            watchlist_count=642169,
        )
        row = S.summarize_stream("SPY", payload, "2026-12-18T23:05:00Z")
        self.assertEqual(row["ticker"], "SPY")
        self.assertEqual(row["fetchedAt"], "2026-12-18T23:05:00Z")
        self.assertEqual(row["posts"], 4)
        self.assertEqual(row["bullish"], 2)
        self.assertEqual(row["bearish"], 1)
        self.assertEqual(row["untagged"], 1)
        self.assertEqual(row["newestPost"], "2026-12-18T20:00:00Z")
        self.assertEqual(row["oldestPost"], "2026-12-18T18:00:00Z")
        self.assertEqual(row["watchlistCount"], 642169)

    def test_null_sentiment_stream_counts_untagged(self):
        payload = _stream(
            [
                _message("2026-12-18T20:00:00Z", None),
                _message("2026-12-18T19:00:00Z", {"basic": None}),
                _message("2026-12-18T18:00:00Z"),
                {
                    "id": 4,
                    "body": "no entities",
                    "created_at": "2026-12-18T17:00:00Z",
                },
            ]
        )
        row = S.summarize_stream("MU", payload, "2026-12-18T23:05:00Z")
        self.assertEqual(row["posts"], 4)
        self.assertEqual(row["bullish"], 0)
        self.assertEqual(row["bearish"], 0)
        self.assertEqual(row["untagged"], 4)

    def test_empty_stream_writes_no_row(self):
        def opener(request, timeout=15):
            self.assertEqual(timeout, 15)
            ua = request.get_header("User-agent") or request.get_header("User-Agent")
            self.assertTrue(ua)
            self.assertIn("mondosupreme-stocktwits-snapshot", ua)
            return FakeResponse(_stream([]))

        rows, failed = S.snapshot_tickers(["SPY"], opener=opener, sleeper=lambda _s: None, clock=lambda: NOW)
        self.assertEqual(rows, [])
        self.assertEqual(failed, [{"ticker": "SPY", "reason": "empty messages"}])

    def test_http_error_writes_no_row(self):
        def opener(request, timeout=15):
            raise http_error(404)

        rows, failed = S.snapshot_tickers(["ZZZZ"], opener=opener, sleeper=lambda _s: None, clock=lambda: NOW)
        self.assertEqual(rows, [])
        self.assertEqual(failed, [{"ticker": "ZZZZ", "reason": "HTTP 404"}])

    def test_all_failed_exits_nonzero_and_writes_nothing(self):
        def opener(request, timeout=15):
            raise http_error(503)

        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "2026-12-18.json")
            with patch.object(S, "collect_tickers", return_value=["SPY", "MU"]):
                code = S.run(
                    ["--out-dir", tmp, "--skip-watchlists"],
                    opener=opener,
                    sleeper=lambda _s: None,
                    clock=lambda: NOW,
                    now=NOW,
                )
            self.assertNotEqual(code, 0)
            self.assertFalse(os.path.exists(dest))
            self.assertEqual(os.listdir(tmp), [])

    def test_timeout_and_bad_json_fail_closed(self):
        def timeout_opener(request, timeout=15):
            raise TimeoutError("timed out")

        rows, failed = S.snapshot_tickers(["SPY"], opener=timeout_opener, sleeper=lambda _s: None, clock=lambda: NOW)
        self.assertEqual(rows, [])
        self.assertEqual(failed[0]["reason"], "timeout")

        def bad_json_opener(request, timeout=15):
            return FakeResponse(b"not-json")

        rows, failed = S.snapshot_tickers(["SPY"], opener=bad_json_opener, sleeper=lambda _s: None, clock=lambda: NOW)
        self.assertEqual(rows, [])
        self.assertEqual(failed[0]["reason"], "bad JSON")

    def test_partial_success_writes_rows_and_failed(self):
        streams = {
            "SPY": _stream(
                [_message("2026-12-18T20:00:00Z", {"basic": "Bullish"})],
                watchlist_count=10,
                ticker="SPY",
            ),
        }

        def opener(request, timeout=15):
            url = request.full_url
            if url.endswith("/SPY.json"):
                return FakeResponse(streams["SPY"])
            raise http_error(500, url)

        sleeps = []
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(S, "collect_tickers", return_value=["SPY", "MU"]):
                code = S.run(
                    ["--out-dir", tmp],
                    opener=opener,
                    sleeper=sleeps.append,
                    clock=lambda: NOW,
                    now=NOW,
                )
            self.assertEqual(code, 0)
            self.assertEqual(sleeps, [1.1])
            with open(os.path.join(tmp, "2026-12-18.json"), encoding="utf-8") as handle:
                payload = json.load(handle)
        self.assertEqual(payload["note"], "logging only")
        self.assertEqual(payload["date"], "2026-12-18")
        self.assertEqual(len(payload["rows"]), 1)
        self.assertEqual(payload["rows"][0]["ticker"], "SPY")
        self.assertEqual(payload["failed"], [{"ticker": "MU", "reason": "HTTP 500"}])

    def test_collect_tickers_unions_watchlists_spy_and_extras(self):
        ideas = {"candidates": [{"ticker": "nke"}, {"ticker": "MU"}]}
        engine = {"names": [{"symbol": "DRI"}, {"symbol": "MU"}]}
        archive = {"names": [{"symbol": "COIN"}]}
        tickers = S.collect_tickers(
            extra=["aapl", "SPY"],
            ideas=ideas,
            engine_watchlist=engine,
            archive_watchlist=archive,
        )
        self.assertEqual(tickers[0], "SPY")
        for ticker in S.BASKET:
            self.assertIn(ticker, tickers)
        self.assertEqual(tickers.count("AAPL"), 1)
        self.assertEqual(tickers.count("MU"), 1)
        self.assertIn("NKE", tickers)
        self.assertIn("DRI", tickers)
        self.assertIn("COIN", tickers)
        self.assertEqual(len(tickers), len(set(tickers)))

    def test_basket_always_present_and_deduped_with_nightly_candidates(self):
        ideas = {"candidates": [{"ticker": "SPY"}, {"ticker": "AAPL"}, {"ticker": "nke"}, {"ticker": "BRK.B"}]}
        tickers = S.collect_tickers(
            extra=["QQQ", "spy"],
            ideas=ideas,
            engine_watchlist={"names": [{"symbol": "JPM"}, {"symbol": "MU"}]},
            archive_watchlist={},
        )
        self.assertEqual(list(S.BASKET), [
            "SPY", "QQQ", "IWM",
            "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY",
            "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "AVGO", "TSLA", "BRK.B", "JPM",
        ])
        self.assertEqual(tickers[: len(S.BASKET)], list(S.BASKET))
        for ticker in S.BASKET:
            self.assertEqual(tickers.count(ticker), 1)
        self.assertEqual(tickers.count("NKE"), 1)
        self.assertEqual(tickers.count("MU"), 1)
        self.assertEqual(len(tickers), len(set(tickers)))
        empty = S.collect_tickers(ideas={}, engine_watchlist={}, archive_watchlist={})
        self.assertEqual(empty, list(S.BASKET))

    def test_min_max_created_at_with_mixed_timestamp_formats(self):
        # String order would pick the wrong ends: 19:00-05:00 is 00:00Z the next day,
        # and 18:00-05:00 is 23:00Z, later than 22:00Z.
        payload = _stream(
            [
                _message("2026-12-18T23:00:00Z", {"basic": "Bullish"}),
                _message("2026-12-18T19:00:00-05:00", None),
                _message("2026-12-18T22:00:00+00:00", {"basic": "Bearish"}),
                _message("2026-12-18T18:00:00-05:00"),
            ]
        )
        row = S.summarize_stream("SPY", payload, "2026-12-18T23:05:00Z")
        self.assertEqual(row["newestPost"], "2026-12-19T00:00:00Z")
        self.assertEqual(row["oldestPost"], "2026-12-18T22:00:00Z")
        self.assertTrue(row["newestPost"].endswith("Z"))
        self.assertTrue(row["oldestPost"].endswith("Z"))


if __name__ == "__main__":
    unittest.main()
