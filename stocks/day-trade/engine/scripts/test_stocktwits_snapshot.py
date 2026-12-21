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
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stocktwits_snapshot as S


NOW = datetime(2026, 12, 18, 23, 5, 0, tzinfo=timezone.utc)


def _sources(count):
    return [{"name": "basket", "found": True, "count": count}]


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
            with patch.object(S, "plan_watchlist", return_value=(["SPY", "MU"], _sources(2))):
                code = S.run(
                    ["--out-dir", tmp, "--skip-watchlists"],
                    opener=opener,
                    sleeper=lambda _s: None,
                    clock=lambda: NOW,
                    now=NOW,
                )
            self.assertNotEqual(code, 0)
            self.assertFalse(os.path.exists(dest))
            self.assertEqual(os.listdir(tmp), ["watchlist.json"])
            with open(os.path.join(tmp, "watchlist.json"), encoding="utf-8") as handle:
                watch = json.load(handle)
            self.assertEqual(watch["date"], "2026-12-18")
            self.assertEqual(watch["tickers"], ["MU", "SPY"])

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
            with patch.object(S, "plan_watchlist", return_value=(["SPY", "MU"], _sources(2))):
                code = S.run(
                    ["--out-dir", tmp],
                    opener=opener,
                    sleeper=sleeps.append,
                    clock=lambda: NOW,
                    now=NOW,
                )
            self.assertEqual(code, 0)
            self.assertEqual(sleeps, [1.1])
            with open(os.path.join(tmp, "watchlist.json"), encoding="utf-8") as handle:
                watch = json.load(handle)
            self.assertEqual(watch["tickers"], ["MU", "SPY"])
            self.assertEqual(watch["date"], "2026-12-18")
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

    def test_watchlist_is_written_before_fetch_and_is_the_only_ticker_source(self):
        requested = []

        with tempfile.TemporaryDirectory() as tmp:
            watch_path = os.path.join(tmp, "watchlist.json")

            def opener(request, timeout=15):
                self.assertTrue(os.path.isfile(watch_path))
                with open(watch_path, encoding="utf-8") as handle:
                    watch = json.load(handle)
                ticker = request.full_url.rsplit("/", 1)[-1].replace(".json", "")
                self.assertEqual(watch["tickers"][len(requested)], ticker)
                requested.append(ticker)
                return FakeResponse(_stream(
                    [_message("2026-12-18T20:00:00Z", {"basic": "Bullish"})],
                    ticker=ticker,
                ))

            real_write = S.write_snapshot

            def drop_planned_ticker(path, payload):
                if os.path.basename(path) == "watchlist.json":
                    payload = dict(payload)
                    payload["tickers"] = ["SPY"]
                real_write(path, payload)

            sleeps = []
            with patch.object(S, "plan_watchlist", return_value=(["MU", "SPY", "QQQ"], _sources(3))):
                with patch.object(S, "write_snapshot", side_effect=drop_planned_ticker):
                    code = S.run(
                        ["--out-dir", tmp, "--skip-watchlists"],
                        opener=opener,
                        sleeper=sleeps.append,
                        clock=lambda: NOW,
                        now=NOW,
                    )
            self.assertEqual(code, 0)
            self.assertEqual(requested, ["SPY"])
            self.assertEqual(sleeps, [])
            with open(watch_path, encoding="utf-8") as handle:
                watch = json.load(handle)
            with open(os.path.join(tmp, "2026-12-18.json"), encoding="utf-8") as handle:
                snapshot = json.load(handle)
        self.assertEqual(watch["tickers"], ["SPY"])
        self.assertEqual([row["ticker"] for row in snapshot["rows"]], ["SPY"])
        self.assertEqual(snapshot["failed"], [])

    def test_sorted_watchlist_sets_fetch_and_row_order(self):
        requested = []

        def opener(request, timeout=15):
            ticker = request.full_url.rsplit("/", 1)[-1].replace(".json", "")
            requested.append(ticker)
            return FakeResponse(_stream(
                [_message("2026-12-18T20:00:00Z", {"basic": "Bullish"})],
                ticker=ticker,
            ))

        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"STOCKTWITS_TICKERS": ""}):
                code = S.run(
                    ["--out-dir", tmp, "--skip-watchlists", "hood"],
                    opener=opener,
                    sleeper=lambda _s: None,
                    clock=lambda: NOW,
                    now=NOW,
                )
            with open(os.path.join(tmp, "watchlist.json"), encoding="utf-8") as handle:
                watch = json.load(handle)
            with open(os.path.join(tmp, "2026-12-18.json"), encoding="utf-8") as handle:
                snapshot = json.load(handle)
        expected = sorted(set(S.BASKET) | {"HOOD"})
        self.assertEqual(code, 0)
        self.assertEqual(watch["date"], "2026-12-18")
        self.assertEqual(watch["tickers"], expected)
        self.assertEqual(requested, expected)
        self.assertEqual([row["ticker"] for row in snapshot["rows"]], expected)
        names = [row["name"] for row in watch["sources"]]
        self.assertEqual(names, ["basket", "ideas", "engine", "archive", "cli", "env"])
        by_name = {row["name"]: row for row in watch["sources"]}
        self.assertEqual(by_name["basket"]["count"], len(S.BASKET))
        self.assertEqual(by_name["cli"]["count"], 1)
        self.assertEqual(by_name["env"]["count"], 0)
        self.assertEqual(sum(row["count"] for row in watch["sources"]), len(expected))
        self.assertNotIn("STOCKTWITS_TICKERS", json.dumps(watch))

    def test_rejected_watchlist_does_not_fetch(self):
        def opener(request, timeout=15):
            raise AssertionError(request.full_url)

        real_write = S.write_snapshot

        def unsorted(path, payload):
            if os.path.basename(path) == "watchlist.json":
                payload = dict(payload)
                payload["tickers"] = ["SPY", "AAPL"]
            real_write(path, payload)

        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(S, "plan_watchlist", return_value=(["AAPL", "SPY"], _sources(2))):
                with patch.object(S, "write_snapshot", side_effect=unsorted):
                    code = S.run(
                        ["--out-dir", tmp],
                        opener=opener,
                        sleeper=lambda _s: None,
                        clock=lambda: NOW,
                        now=NOW,
                    )
            self.assertNotEqual(code, 0)
            self.assertFalse(os.path.exists(os.path.join(tmp, "2026-12-18.json")))
            self.assertTrue(os.path.exists(os.path.join(tmp, "watchlist.json")))

    def test_read_watchlist_rejects_guessable_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "watchlist.json")

            def dump(payload):
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump(payload, handle)

            dump({"date": "2026-12-18", "tickers": ["SPY", "AAPL"]})
            with self.assertRaises(S.SnapshotError):
                S.read_watchlist(path)
            dump({"date": "2026-12-18", "tickers": ["AAPL", "AAPL"]})
            with self.assertRaises(S.SnapshotError):
                S.read_watchlist(path)
            dump({"date": "2026-12-18", "tickers": ["spy"]})
            with self.assertRaises(S.SnapshotError):
                S.read_watchlist(path)
            dump({"date": "12/18/2026", "tickers": ["AAPL"]})
            with self.assertRaises(S.SnapshotError):
                S.read_watchlist(path)
            dump({"date": "2026-12-18"})
            with self.assertRaises(S.SnapshotError):
                S.read_watchlist(path)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("{")
            with self.assertRaises(S.SnapshotError):
                S.read_watchlist(path)
            dump({"date": "2026-12-18", "tickers": ["AAPL", "SPY"]})
            self.assertEqual(S.read_watchlist(path), ("2026-12-18", ["AAPL", "SPY"]))

    def test_plan_watchlist_sources_match_union_and_hide_env_text(self):
        ideas = {"candidates": [{"ticker": "nke"}, {"symbol": "SPY"}]}
        engine = {"names": [{"symbol": "DRI"}, {"symbol": "nope!"}]}
        archive = {"names": [{"symbol": "COIN"}]}
        raw_env = "pltr, !!!, hood"
        with patch.dict(os.environ, {"STOCKTWITS_TICKERS": raw_env}):
            tickers, sources = S.plan_watchlist(
                extra=["hood", "aapl"],
                ideas=ideas,
                engine_watchlist=engine,
                archive_watchlist=archive,
            )
            again = S.collect_tickers(
                extra=["hood", "aapl"],
                ideas=ideas,
                engine_watchlist=engine,
                archive_watchlist=archive,
            )
        self.assertEqual(again, tickers)
        self.assertEqual(tickers[: len(S.BASKET)], list(S.BASKET))
        self.assertIn("NKE", tickers)
        self.assertIn("DRI", tickers)
        self.assertIn("COIN", tickers)
        self.assertIn("HOOD", tickers)
        self.assertIn("PLTR", tickers)
        self.assertNotIn("NOPE!", tickers)
        by_name = {row["name"]: row for row in sources}
        self.assertEqual([row["name"] for row in sources], [
            "basket", "ideas", "engine", "archive", "cli", "env",
        ])
        self.assertEqual(by_name["ideas"]["via"], "argument")
        self.assertEqual(by_name["ideas"]["count"], 1)
        self.assertEqual(by_name["engine"]["count"], 1)
        self.assertNotIn("path", by_name["engine"])
        self.assertEqual(by_name["archive"]["count"], 1)
        self.assertEqual(by_name["cli"]["count"], 1)
        self.assertEqual(by_name["env"]["count"], 1)
        self.assertEqual(sum(row["count"] for row in sources), len(tickers))
        self.assertNotIn(raw_env, json.dumps(sources))

    def test_plan_watchlist_records_newest_archive_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = root / "engine-watchlist.json"
            archive = root / "archive"
            archive.mkdir()
            engine.write_text(json.dumps({"names": [{"symbol": "dri"}]}), encoding="utf-8")
            (archive / "2026-12-17.json").write_text(
                json.dumps({"names": [{"symbol": "OLD"}]}), encoding="utf-8"
            )
            (archive / "2026-12-18.json").write_text(
                json.dumps({"names": [{"symbol": "coin"}]}), encoding="utf-8"
            )
            (archive / "notes.json").write_text("{}", encoding="utf-8")
            with patch.object(S, "ENGINE_WATCHLIST", engine), patch.object(S, "ARCHIVE_DIR", archive):
                with patch.dict(os.environ, {"STOCKTWITS_TICKERS": ""}):
                    tickers, sources = S.plan_watchlist(
                        ideas={}, engine_watchlist=None, archive_watchlist=None
                    )
        self.assertIn("DRI", tickers)
        self.assertIn("COIN", tickers)
        self.assertNotIn("OLD", tickers)
        by_name = {row["name"]: row for row in sources}
        self.assertTrue(by_name["engine"]["found"])
        self.assertTrue(by_name["engine"]["path"].endswith("engine-watchlist.json"))
        self.assertNotIn("via", by_name["engine"])
        self.assertTrue(by_name["archive"]["found"])
        self.assertTrue(by_name["archive"]["path"].endswith("2026-12-18.json"))
        self.assertEqual(by_name["ideas"]["via"], "argument")
        self.assertEqual(by_name["ideas"]["count"], 0)

    def test_missing_ideas_engine_and_archive_stay_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "no-engine.json"
            empty = Path(tmp) / "archive"
            empty.mkdir()
            with patch.object(S, "ENGINE_WATCHLIST", missing), patch.object(S, "ARCHIVE_DIR", empty):
                with patch.object(S, "load_newest_ideas", return_value=(None, None)):
                    with patch.dict(os.environ, {"STOCKTWITS_TICKERS": ""}):
                        tickers, sources = S.plan_watchlist()
        self.assertEqual(tickers, list(S.BASKET))
        by_name = {row["name"]: row for row in sources}
        self.assertFalse(by_name["ideas"]["found"])
        self.assertNotIn("path", by_name["ideas"])
        self.assertEqual(by_name["ideas"]["count"], 0)
        self.assertFalse(by_name["engine"]["found"])
        self.assertEqual(by_name["engine"]["path"], S.ENGINE_REL)
        self.assertFalse(by_name["archive"]["found"])
        self.assertEqual(by_name["archive"]["path"], S.ARCHIVE_REL)

    def test_loaded_ideas_source_keeps_ref_and_path(self):
        payload = {"candidates": [{"ticker": "NKE"}]}
        meta = {
            "via": "git",
            "ref": "origin/day-trade-ideas",
            "path": "stocks/day-trade/ideas/2026-12-20.json",
        }
        with patch.object(S, "load_newest_ideas", return_value=(payload, meta)):
            with patch.dict(os.environ, {"STOCKTWITS_TICKERS": ""}):
                _tickers, sources = S.plan_watchlist(
                    ideas=None, engine_watchlist={}, archive_watchlist={}
                )
        ideas = sources[1]
        self.assertEqual(ideas["name"], "ideas")
        self.assertEqual(ideas["via"], "git")
        self.assertEqual(ideas["ref"], "origin/day-trade-ideas")
        self.assertEqual(ideas["path"], "stocks/day-trade/ideas/2026-12-20.json")
        self.assertTrue(ideas["found"])
        self.assertEqual(ideas["count"], 1)


if __name__ == "__main__":
    unittest.main()
