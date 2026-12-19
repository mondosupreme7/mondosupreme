#!/usr/bin/env python3
"""Logging-only StockTwits sentiment snapshot for the paper day-trade watchlist.

Fetches the public symbol stream (last 30 posts, no auth) and writes one
count row per ticker. This file does not place orders, does not change
entries, gates, or books, and is not a trading rule. Strategy Tester has
not backtested these counts.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[4]
ENGINE_WATCHLIST = ROOT / "stocks" / "day-trade" / "engine" / "watchlist.json"
IDEAS_DIR = ROOT / "stocks" / "day-trade" / "ideas"
ARCHIVE_DIR = ROOT / "paper-trading" / "watchlists"
OUT_DIR = ROOT / "stocks" / "day-trade" / "stocktwits"
STREAM_URL = "https://api.stocktwits.com/api/2/streams/symbol/{ticker}.json"
IDEAS_BRANCH = "day-trade-ideas"
IDEAS_GIT_PATH = "stocks/day-trade/ideas"
GITHUB_IDEAS_API = (
    "https://api.github.com/repos/mondosupreme7/mondosupreme/contents/"
    "stocks/day-trade/ideas?ref=day-trade-ideas"
)
GITHUB_IDEAS_RAW = (
    "https://raw.githubusercontent.com/mondosupreme7/mondosupreme/"
    "day-trade-ideas/stocks/day-trade/ideas/{name}"
)
UA = (
    "mondosupreme-stocktwits-snapshot/1.0 "
    "(logging only; paper day-trade; +https://github.com/mondosupreme7/mondosupreme)"
)
TIMEOUT_SEC = 15
SLEEP_SEC = 1.1
DATE_FILE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json$")
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,14}$")
ENV_TICKERS = "STOCKTWITS_TICKERS"
# Fixed as of 2026-12-18. Changes need a new dated note.
BASKET = (
    "SPY", "QQQ", "IWM",
    "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY",
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "AVGO", "TSLA", "BRK.B", "JPM",
)


class SnapshotError(RuntimeError):
    """A stream could not be turned into a row. Callers record the reason."""


def utc_now_iso(now=None):
    stamp = now or datetime.now(timezone.utc)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def et_date(now=None):
    stamp = now or datetime.now(timezone.utc)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(ET).date().isoformat()


def normalize_ticker(value):
    if not isinstance(value, str):
        return None
    ticker = value.strip().upper()
    if not ticker or not TICKER_RE.match(ticker):
        return None
    return ticker


def parse_extra_tickers(values):
    out = []
    for raw in values or []:
        if raw is None:
            continue
        for part in re.split(r"[\s,]+", str(raw)):
            ticker = normalize_ticker(part)
            if ticker:
                out.append(ticker)
    return out


def _read_json_file(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def tickers_from_ideas(payload):
    if not isinstance(payload, dict):
        return []
    out = []
    for item in payload.get("candidates") or []:
        if not isinstance(item, dict):
            continue
        ticker = normalize_ticker(item.get("ticker") or item.get("symbol"))
        if ticker:
            out.append(ticker)
    return out


def tickers_from_watchlist(payload):
    if not isinstance(payload, dict):
        return []
    out = []
    for item in payload.get("names") or []:
        if not isinstance(item, dict):
            continue
        ticker = normalize_ticker(item.get("symbol") or item.get("ticker"))
        if ticker:
            out.append(ticker)
    return out


def newest_dated_json(directory):
    folder = Path(directory)
    if not folder.is_dir():
        return None
    dated = []
    for path in folder.iterdir():
        match = DATE_FILE.match(path.name)
        if match and path.is_file():
            dated.append((match.group(1), path))
    if not dated:
        return None
    dated.sort()
    return dated[-1][1]


def _git(args, timeout=20):
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout


def _http_get(url, timeout=TIMEOUT_SEC, opener=None):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": UA, "Accept": "application/json"},
    )
    open_fn = opener or urllib.request.urlopen
    with open_fn(request, timeout=timeout) as response:
        status = getattr(response, "status", None) or response.getcode()
        if status != 200:
            raise SnapshotError(f"HTTP {status}")
        return response.read()


def _load_json_bytes(raw):
    try:
        text = raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else raw
        return json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, AttributeError):
        raise SnapshotError("bad JSON")


def ideas_from_git():
    _git(["fetch", "origin", IDEAS_BRANCH], timeout=25)
    listing = _git(["ls-tree", "--name-only", f"origin/{IDEAS_BRANCH}", "--", IDEAS_GIT_PATH])
    if listing is None:
        listing = _git(["ls-tree", "--name-only", IDEAS_BRANCH, "--", IDEAS_GIT_PATH])
        ref_prefix = IDEAS_BRANCH
    else:
        ref_prefix = f"origin/{IDEAS_BRANCH}"
    if not listing:
        return None
    names = []
    for line in listing.splitlines():
        name = Path(line.strip()).name
        if DATE_FILE.match(name):
            names.append(name)
    if not names:
        return None
    names.sort()
    blob = _git(["show", f"{ref_prefix}:{IDEAS_GIT_PATH}/{names[-1]}"])
    if blob is None:
        return None
    try:
        return json.loads(blob)
    except json.JSONDecodeError:
        return None


def ideas_from_github(opener=None):
    try:
        listing = _load_json_bytes(_http_get(GITHUB_IDEAS_API, opener=opener))
    except (SnapshotError, urllib.error.URLError, TimeoutError, OSError):
        return None
    if not isinstance(listing, list):
        return None
    names = []
    for item in listing:
        if isinstance(item, dict) and DATE_FILE.match(str(item.get("name") or "")):
            names.append(item["name"])
    if not names:
        return None
    names.sort()
    try:
        raw = _http_get(GITHUB_IDEAS_RAW.format(name=names[-1]), opener=opener)
        payload = _load_json_bytes(raw)
    except (SnapshotError, urllib.error.URLError, TimeoutError, OSError):
        return None
    return payload if isinstance(payload, dict) else None


def load_newest_ideas(opener=None):
    """Newest nightly ideas JSON. Prefer day-trade-ideas; local files are a fallback."""
    payload = ideas_from_git()
    if isinstance(payload, dict):
        return payload
    payload = ideas_from_github(opener=opener)
    if isinstance(payload, dict):
        return payload
    path = newest_dated_json(IDEAS_DIR)
    if path is None:
        return None
    payload = _read_json_file(path)
    return payload if isinstance(payload, dict) else None


def collect_tickers(extra=None, ideas=None, engine_watchlist=None, archive_watchlist=None):
    seen = []

    def add_many(values):
        for ticker in values:
            if ticker not in seen:
                seen.append(ticker)

    add_many(BASKET)
    if ideas is None:
        ideas = load_newest_ideas()
    add_many(tickers_from_ideas(ideas) if ideas else [])
    if engine_watchlist is None and ENGINE_WATCHLIST.is_file():
        engine_watchlist = _read_json_file(ENGINE_WATCHLIST)
    add_many(tickers_from_watchlist(engine_watchlist) if engine_watchlist else [])
    if archive_watchlist is None:
        archive_path = newest_dated_json(ARCHIVE_DIR)
        archive_watchlist = _read_json_file(archive_path) if archive_path else None
    add_many(tickers_from_watchlist(archive_watchlist) if archive_watchlist else [])
    add_many(parse_extra_tickers(extra or []))
    env_extra = os.environ.get(ENV_TICKERS, "")
    add_many(parse_extra_tickers([env_extra]))
    return seen


def parse_created_at(value):
    """Parse a StockTwits created_at stamp. Trailing Z is UTC."""
    if not isinstance(value, str) or not value.strip():
        raise SnapshotError("missing created_at")
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        raise SnapshotError("bad created_at") from None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def format_created_at(stamp):
    utc = stamp.astimezone(timezone.utc)
    if utc.microsecond:
        return utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")


def _sentiment_basic(message):
    if not isinstance(message, dict):
        return None
    entities = message.get("entities")
    if not isinstance(entities, dict):
        return None
    sentiment = entities.get("sentiment")
    if not isinstance(sentiment, dict):
        return None
    basic = sentiment.get("basic")
    if not isinstance(basic, str) or not basic.strip():
        return None
    return basic.strip()


def summarize_stream(ticker, payload, fetched_at):
    if not isinstance(payload, dict):
        raise SnapshotError("bad JSON")
    messages = payload.get("messages")
    if not isinstance(messages, list) or not messages:
        raise SnapshotError("empty messages")
    symbol = payload.get("symbol")
    if not isinstance(symbol, dict) or "watchlist_count" not in symbol:
        raise SnapshotError("missing watchlist_count")
    watchlist_count = symbol.get("watchlist_count")
    if not isinstance(watchlist_count, int) or isinstance(watchlist_count, bool):
        raise SnapshotError("missing watchlist_count")
    created = []
    bullish = bearish = untagged = 0
    for message in messages:
        if not isinstance(message, dict):
            raise SnapshotError("bad message")
        created.append(parse_created_at(message.get("created_at")))
        basic = _sentiment_basic(message)
        if basic is None:
            untagged += 1
        elif basic.lower() == "bullish":
            bullish += 1
        elif basic.lower() == "bearish":
            bearish += 1
        else:
            untagged += 1
    posts = len(messages)
    if bullish + bearish + untagged != posts:
        raise SnapshotError("sentiment count mismatch")
    return {
        "ticker": ticker,
        "fetchedAt": fetched_at,
        "posts": posts,
        "bullish": bullish,
        "bearish": bearish,
        "untagged": untagged,
        "newestPost": format_created_at(max(created)),
        "oldestPost": format_created_at(min(created)),
        "watchlistCount": watchlist_count,
    }


def fetch_stream(ticker, opener=None, timeout=TIMEOUT_SEC):
    url = STREAM_URL.format(ticker=ticker)
    try:
        raw = _http_get(url, timeout=timeout, opener=opener)
    except urllib.error.HTTPError as exc:
        raise SnapshotError(f"HTTP {exc.code}") from None
    except TimeoutError:
        raise SnapshotError("timeout") from None
    except urllib.error.URLError as exc:
        reason = exc.reason
        text = str(reason).lower() if reason is not None else str(exc).lower()
        if isinstance(reason, TimeoutError) or "timed out" in text:
            raise SnapshotError("timeout") from None
        raise SnapshotError("network error") from None
    except OSError as exc:
        text = str(exc).lower()
        if "timed out" in text:
            raise SnapshotError("timeout") from None
        raise SnapshotError("network error") from None
    return _load_json_bytes(raw)


def snapshot_tickers(tickers, opener=None, sleeper=None, clock=None, timeout=TIMEOUT_SEC):
    sleep = sleeper or time.sleep
    rows = []
    failed = []
    for index, ticker in enumerate(tickers):
        if index:
            sleep(SLEEP_SEC)
        fetched_at = utc_now_iso(clock() if clock else None)
        try:
            payload = fetch_stream(ticker, opener=opener, timeout=timeout)
            rows.append(summarize_stream(ticker, payload, fetched_at))
        except SnapshotError as exc:
            failed.append({"ticker": ticker, "reason": str(exc)})
    return rows, failed


def write_snapshot(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
    os.replace(tmp, path)


def build_payload(date, rows, failed):
    return {
        "date": date,
        "source": "https://api.stocktwits.com/api/2/streams/symbol/<TICKER>.json",
        "note": "logging only",
        "rows": rows,
        "failed": failed,
    }


def run(argv=None, opener=None, sleeper=None, clock=None, now=None):
    parser = argparse.ArgumentParser(
        description="Logging-only StockTwits sentiment snapshot. Does not affect entries."
    )
    parser.add_argument("tickers", nargs="*", help="Extra tickers to snapshot")
    parser.add_argument("--tickers", dest="tickers_opt", default="", help="Extra tickers, comma or space separated")
    parser.add_argument("--out-dir", default=str(OUT_DIR), help="Directory for YYYY-MM-DD.json")
    parser.add_argument(
        "--skip-watchlists",
        action="store_true",
        help="Snapshot only the fixed basket plus extra tickers (tests)",
    )
    args = parser.parse_args(argv)

    extra = list(args.tickers) + [args.tickers_opt]
    if args.skip_watchlists:
        tickers = collect_tickers(extra=extra, ideas={}, engine_watchlist={}, archive_watchlist={})
    else:
        tickers = collect_tickers(extra=extra)

    rows, failed = snapshot_tickers(
        tickers, opener=opener, sleeper=sleeper, clock=clock
    )
    if not rows:
        print("stocktwits snapshot: zero rows succeeded; wrote nothing", file=sys.stderr)
        for item in failed:
            print(f"  {item['ticker']}: {item['reason']}", file=sys.stderr)
        return 1

    date = et_date(now)
    dest = Path(args.out_dir) / f"{date}.json"
    write_snapshot(dest, build_payload(date, rows, failed))
    print(f"stocktwits snapshot: wrote {dest} ({len(rows)} rows, {len(failed)} failed)")
    return 0


def main(argv=None):
    return run(argv)


if __name__ == "__main__":
    sys.exit(main())
