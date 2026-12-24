#!/usr/bin/env python3
"""Read-only Alpaca market data for the paper price refresh.

Stocks use https://data.alpaca.markets/v2/stocks/bars with feed=iex and
adjustment=split, the same split-only basis as Yahoo's chart quote closes, so a
Yahoo session that Alpaca did not return is not on a different dividend basis.
Crypto uses https://data.alpaca.markets/v1beta3/crypto/us/bars.
Daily reads pass an explicit start, end, timeframe=1Day, and limit=10000, then
follow next_page_token until it is gone. The paper trading host is not read
and no order is sent.

IEX volume is a subset of consolidated volume, and Alpaca crypto volume is
venue volume. Neither is copied onto bars that feed a volume gate. Callers
keep Yahoo (or CoinGecko) volume for those gates and use Alpaca for OHLC
when the session lines up. A missing close falls back; it is not invented.
"""

from __future__ import annotations

import json
import os
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from email.message import Message
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
DATA_BASE = "https://data.alpaca.markets"
STOCK_BARS = "/v2/stocks/bars"
CRYPTO_BARS = "/v1beta3/crypto/us/bars"
ATTEMPTS = 3
REQUEST_TIMEOUT = 30
CHUNK = 40
# SIP daily fill only needs a few sessions, so a larger chunk keeps a
# ~5,000-name scan inside the time budget. IEX history stays on CHUNK.
SIP_CHUNK = 100
# Split-adjusted only, to match Yahoo quote.close (split-adjusted, not dividend-adjusted).
STOCK_ADJUSTMENT = "split"
PAGE_LIMIT = 10000
# Safety stop only. A token still outstanding after this many pages means the
# series was cut off, so the read fails instead of returning a short history.
PAGE_CAP = 40
# Free tier is 200 requests a minute. Stay under that, including retries.
MIN_GAP = 0.35
# Named spans are calendar days. Daily requests also apply DAILY_CALENDAR_FLOOR
# and a trading-session conversion; see history_days.
SPAN_DAYS = {
    "1d": 5,
    "5d": 14,
    "10d": 20,
    "3mo": 120,
    "6mo": 220,
    "1y": 420,
    "2y": 820,
}
# At least ~300 calendar days, so a daily read is not a short recent page.
DAILY_CALENDAR_FLOOR = 320
# Screener: 252-session high/low, or the 200-day average taken 20 sessions
# earlier (220). 272 leaves room for holidays. Day-trade daily is a 20-day
# average. Six-month quote marks only need a few bars, but the request is
# still a daily bar read and keeps the floor.
SCREEN_SESSIONS = 272
QUOTE_SESSIONS = 140
DAY_TRADE_DAILY_SESSIONS = 40
TIMEFRAME = {
    "1m": "1Min",
    "5m": "5Min",
    "15m": "15Min",
    "1d": "1Day",
}
# Yahoo tickers such as BTC-USD map to Alpaca's BTC/USD. Canton has no pair
# here and stays on its existing CoinGecko chart.
CRYPTO_PAIRS = {
    "BTC": "BTC/USD",
    "ETH": "ETH/USD",
    "SOL": "SOL/USD",
    "XRP": "XRP/USD",
    "ADA": "ADA/USD",
    "DOGE": "DOGE/USD",
    "SHIB": "SHIB/USD",
}
# Crypto trades every day. 420 calendar days covers the 200-day screen, the
# slope day, and the ~300 day floor, with room for a gap.
CRYPTO_LOOKBACK_DAYS = 420

_lock = threading.Lock()
_next_at = 0.0
_missing_logged = False
_logged_failure = False
_crypto_failed = False
_crypto = {}
_stock = {}
_stock_loaded = set()


class AlpacaError(RuntimeError):
    """A market-data read failed. The message never includes a key."""


def reset():
    """Drop cached bars and the one-time logs. Tests call this."""
    global _next_at, _missing_logged, _logged_failure, _crypto_failed
    with _lock:
        _next_at = 0.0
        _missing_logged = False
        _logged_failure = False
        _crypto_failed = False
        _crypto.clear()
        _stock.clear()
        _stock_loaded.clear()


def _credentials():
    key = (os.environ.get("ALPACA_API_KEY_ID") or "").strip()
    secret = (os.environ.get("ALPACA_API_SECRET_KEY") or "").strip()
    return key, secret


def _secret_values():
    values = []
    for secret in _credentials():
        if len(secret) < 4 or secret in values:
            continue
        values.append(secret)
    return values


def redact(text):
    """Remove key material from a message before it is printed or stored."""
    value = str(text)
    for secret in _secret_values():
        value = value.replace(secret, "[redacted]")
    return value


def configured():
    key, secret = _credentials()
    return bool(key) and bool(secret)


def enabled():
    """True when both market-data keys are set. Logs once when they are not."""
    global _missing_logged
    if configured():
        return True
    with _lock:
        first = not _missing_logged
        _missing_logged = True
    if first:
        print("Alpaca keys not set; using Yahoo", flush=True)
    return False


def to_alpaca_equity(symbol):
    return str(symbol).replace("-", ".")


def to_yahoo_equity(symbol):
    return str(symbol).replace(".", "-")


def parse_time(value):
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, str):
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            moment = datetime.fromisoformat(text)
        except ValueError:
            return None
    else:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment


def eastern_session_day(moment):
    """New York session date, matching the screener's trading_date."""
    if isinstance(moment, (int, float)):
        moment = datetime.fromtimestamp(moment, EASTERN)
    elif isinstance(moment, datetime):
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        moment = moment.astimezone(EASTERN)
    else:
        raise TypeError("session time is missing")
    return moment.date().isoformat()


def _prices(raw):
    if not isinstance(raw, dict):
        return None
    try:
        opened = float(raw["o"])
        high = float(raw["h"])
        low = float(raw["l"])
        close = float(raw["c"])
    except (TypeError, ValueError, KeyError):
        return None
    if min(opened, high, low, close) <= 0:
        return None
    return opened, high, low, close


def stock_bar(raw):
    """OHLC only. The IEX volume on the payload is dropped on purpose."""
    moment = parse_time(raw.get("t")) if isinstance(raw, dict) else None
    prices = _prices(raw)
    if moment is None or prices is None:
        return None
    opened, high, low, close = prices
    return {
        "time": int(moment.timestamp()),
        "open": opened,
        "high": high,
        "low": low,
        "close": close,
    }


def sip_daily_bar(raw):
    """SIP daily OHLCV. Consolidated volume is kept; IEX volume is not."""
    bar = stock_bar(raw)
    if not bar or not isinstance(raw, dict):
        return None
    try:
        volume = float(raw["v"])
    except (TypeError, ValueError, KeyError):
        return None
    if volume < 0:
        return None
    bar["volume"] = volume
    return bar


def trade_bar(raw):
    """Day-trade OHLC. Volume is not copied from the IEX bar."""
    base = stock_bar(raw)
    if not base or not isinstance(raw, dict):
        return None
    moment = parse_time(raw.get("t")).astimezone(EASTERN)
    return {
        "t": base["time"],
        "dt": moment,
        "o": base["open"],
        "h": base["high"],
        "l": base["low"],
        "c": base["close"],
    }


def crypto_closes(rows, now):
    """Completed 00:00 UTC closes. A bar stamped at UTC midnight closes the next midnight.

    Bars that are not stamped at 00:00 UTC are ignored so a session-shaped
    stamp cannot be stored as the crypto daily close. Volume is not returned.
    """
    import update_crypto as crypto

    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    end = crypto.mark_day(now)
    now_utc = now.astimezone(timezone.utc)
    closes_by_day = {}
    for raw in rows or []:
        if not isinstance(raw, dict):
            continue
        moment = parse_time(raw.get("t"))
        if moment is None:
            continue
        moment = moment.astimezone(timezone.utc)
        if (moment.hour, moment.minute, moment.second, moment.microsecond) != (0, 0, 0, 0):
            continue
        close_day = moment.date() + timedelta(days=1)
        if close_day > end:
            continue
        if moment + timedelta(days=1) > now_utc:
            continue
        close = crypto.as_decimal(raw.get("c"))
        if close is None or close <= 0:
            continue
        closes_by_day[close_day] = close
    try:
        return crypto.trailing(closes_by_day, end)
    except crypto.RefreshError:
        return None


def overlay_daily(yahoo_bars, alpaca_bars):
    """Keep Yahoo's timestamp and volume. Replace OHLC when the New York session matches."""
    by_day = {}
    for bar in alpaca_bars or []:
        close = bar.get("close")
        if close is None or close <= 0 or "time" not in bar:
            continue
        by_day[eastern_session_day(bar["time"])] = bar
    merged = []
    for bar in yahoo_bars or []:
        alt = by_day.get(eastern_session_day(bar["time"]))
        if not alt:
            merged.append(dict(bar))
            continue
        merged.append({
            "time": bar["time"],
            "open": alt["open"],
            "high": alt["high"],
            "low": alt["low"],
            "close": alt["close"],
            "volume": bar["volume"],
        })
    return merged


def price_only_bars(alpaca_bars):
    """Closes for a quote refresh when Yahoo returned nothing.

    volume is None so an IEX print cannot fall into an average-volume gate.
    """
    out = []
    for bar in alpaca_bars or []:
        if "close" not in bar or bar["close"] <= 0:
            continue
        out.append({
            "time": bar["time"],
            "open": bar["open"],
            "high": bar["high"],
            "low": bar["low"],
            "close": bar["close"],
            "volume": None,
        })
    return out


def combine_daily(yahoo_bars, alpaca_bars, *, price_only, min_bars):
    """Yahoo bars keep their volume. Alpaca OHLC overlays the same session.

    Without Yahoo, a volume-gated scan fails closed. A price-only refresh may
    use the Alpaca close and leaves volume empty.
    """
    if yahoo_bars is not None:
        if alpaca_bars:
            merged = overlay_daily(yahoo_bars, alpaca_bars)
        else:
            merged = [dict(bar) for bar in yahoo_bars]
        if len(merged) < min_bars:
            raise RuntimeError("not enough bars")
        return merged
    if price_only and alpaca_bars:
        built = price_only_bars(alpaca_bars)
        if len(built) < min_bars:
            raise RuntimeError("not enough bars")
        return built
    raise RuntimeError("missing yahoo volume")


def _trade_key(bar, daily):
    if daily:
        return bar["dt"].astimezone(EASTERN).date().isoformat()
    return int(bar["t"]) // 60


def overlay_trade_bars(yahoo_bars, alpaca_bars, daily):
    """Day-trade bars keep Yahoo volume, including VWAP weights and RVOL.

    OHLC is replaced only when the minute, or the New York session for a
    daily bar, matches. Premarket Yahoo bars stay as they are because the
    IEX stock-bar feed used here is the regular session.
    """
    found = {}
    for bar in alpaca_bars or []:
        if bar.get("c") is None or bar["c"] <= 0 or "dt" not in bar:
            continue
        found[_trade_key(bar, daily)] = bar
    merged = []
    for bar in yahoo_bars or []:
        out = dict(bar)
        alt = found.get(_trade_key(bar, daily))
        if alt:
            out["o"] = alt["o"]
            out["h"] = alt["h"]
            out["l"] = alt["l"]
            out["c"] = alt["c"]
        merged.append(out)
    return merged


def _unique(symbols):
    found = []
    for symbol in symbols or []:
        if not symbol or symbol in found:
            continue
        found.append(symbol)
    return found


def _chunks(symbols, size):
    for index in range(0, len(symbols), size):
        yield symbols[index:index + size]


def _encode(pairs):
    return "&".join(
        urllib.parse.quote(str(key), safe="") + "=" + urllib.parse.quote(str(value), safe=",")
        for key, value in pairs
    )


def _rfc3339(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _window(now, days):
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    end = moment.astimezone(timezone.utc) + timedelta(days=1)
    start = end - timedelta(days=days)
    return start, end


def calendar_days_for_sessions(sessions):
    """Calendar days that hold `sessions` weekday sessions, plus a holiday buffer.

    Five sessions are a week. The extra 14 days cover holidays and a weekend
    that falls on the edge of the window.
    """
    weeks = (int(sessions) + 4) // 5
    return weeks * 7 + 14


def _sessions_for(range_name):
    if range_name in {"1y", "2y"}:
        return SCREEN_SESSIONS
    if range_name == "6mo":
        return QUOTE_SESSIONS
    return DAY_TRADE_DAILY_SESSIONS


def history_days(range_name, timeframe):
    """Calendar days to request for one chart range.

    Intraday ranges stay on the named span. A one-minute week is not a year
    of minutes. Daily bars start at least DAILY_CALENDAR_FLOOR days back, and
    a stock span also counts the trading sessions its indicators need.
    """
    if timeframe != "1Day":
        return SPAN_DAYS.get(range_name, 10)
    named = SPAN_DAYS.get(range_name, SPAN_DAYS["2y"])
    return max(named, DAILY_CALENDAR_FLOOR, calendar_days_for_sessions(_sessions_for(range_name)))


def crypto_history_days():
    """Calendar days of 00:00 UTC crypto bars. Crypto has a session every day."""
    return max(CRYPTO_LOOKBACK_DAYS, DAILY_CALENDAR_FLOOR)


def _stock_query(symbols, timeframe, start, end, feed="iex"):
    return [
        ("symbols", ",".join(symbols)),
        ("timeframe", timeframe),
        ("start", _rfc3339(start)),
        ("end", _rfc3339(end)),
        ("limit", PAGE_LIMIT),
        ("adjustment", STOCK_ADJUSTMENT),
        ("feed", feed),
        ("sort", "asc"),
    ]


def _crypto_query(pairs, start, end):
    return [
        ("symbols", ",".join(pairs)),
        ("timeframe", "1Day"),
        ("start", _rfc3339(start)),
        ("end", _rfc3339(end)),
        ("limit", PAGE_LIMIT),
        ("sort", "asc"),
    ]


def _remaining(deadline):
    if deadline is None:
        return None
    return deadline - time.monotonic()


def _budget_spent(deadline):
    remaining = _remaining(deadline)
    return remaining is not None and remaining <= 0


def _request_timeout(deadline, timeout=REQUEST_TIMEOUT):
    remaining = _remaining(deadline)
    if remaining is None:
        return timeout
    if remaining <= 0:
        raise TimeoutError("timeout")
    return min(float(timeout), remaining)


def _pace(pause, deadline=None):
    global _next_at
    with _lock:
        now = time.monotonic()
        wait = _next_at - now
        if wait < 0:
            wait = 0.0
        remaining = None if deadline is None else deadline - now
        if remaining is not None and remaining <= 0:
            raise TimeoutError("timeout")
        if remaining is not None and wait >= remaining:
            raise TimeoutError("timeout")
        _next_at = max(now, _next_at) + MIN_GAP
    if wait > 0:
        pause(wait)
    if _budget_spent(deadline):
        raise TimeoutError("timeout")


def _close(error):
    close = getattr(error, "close", None)
    if not close:
        return
    try:
        close()
    except Exception:
        return


def _retry_headers(error):
    headers = getattr(error, "headers", None)
    if headers is None or not hasattr(headers, "get"):
        return None
    raw = headers.get("Retry-After")
    if raw is None or isinstance(raw, bool):
        return None
    text = redact(str(raw)).strip()
    if not text or text == "[redacted]":
        return None
    safe = Message()
    safe["Retry-After"] = text
    return safe


def _read(url, opener, pause, deadline=None):
    """GET one data URL. The error that escapes has no headers and no key."""
    if _budget_spent(deadline):
        raise TimeoutError("timeout")
    if pause is time.sleep:
        _pace(pause, deadline=deadline)
    timeout = _request_timeout(deadline)
    key, secret = _credentials()
    request = urllib.request.Request(
        url,
        headers={
            "APCA-API-KEY-ID": key,
            "APCA-API-SECRET-KEY": secret,
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        code = int(getattr(error, "code", 0) or 0)
        headers = _retry_headers(error)
        _close(error)
        raise urllib.error.HTTPError(DATA_BASE, code, "HTTP " + str(code), headers, None) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise urllib.error.URLError("request failed") from None


def _retry_wait(attempt, error, rng):
    import update_crypto as crypto

    retry_after = None
    if isinstance(error, urllib.error.HTTPError):
        retry_after = crypto.retry_after_seconds(error)
    return crypto.backoff_seconds(attempt, retry_after, rng)


def _request_with_deadline(url, opener, pause, rng, deadline):
    """Retry a SIP read without crossing `deadline`.

    Each attempt's timeout and the wait before the next try are capped at the
    remaining budget. A retry is not started once the budget is spent.
    """
    import update_crypto as crypto

    last_label = "timeout"
    for attempt in range(ATTEMPTS):
        if _budget_spent(deadline):
            raise AlpacaError("timeout")
        try:
            return _read(url, opener, pause, deadline=deadline)
        except urllib.error.HTTPError as error:
            _close(error)
            if error.code not in crypto.RETRYABLE_HTTP:
                raise AlpacaError("quote source failed (HTTP " + str(error.code) + ")") from None
            last_label = "429" if error.code == 429 else "HTTP " + str(error.code)
            if attempt + 1 >= ATTEMPTS:
                raise AlpacaError(last_label + " after " + str(attempt + 1) + " tries") from None
            wait = _retry_wait(attempt, error, rng)
        except (urllib.error.URLError, TimeoutError, OSError):
            last_label = "timeout"
            if attempt + 1 >= ATTEMPTS:
                raise AlpacaError("timeout after " + str(attempt + 1) + " tries") from None
            wait = _retry_wait(attempt, None, rng)
        remaining = _remaining(deadline)
        if remaining is None or remaining <= 0:
            raise AlpacaError("timeout")
        pause(min(float(wait), remaining))
        if _budget_spent(deadline):
            raise AlpacaError("timeout")
    raise AlpacaError(last_label)


def _request(url, opener, pause, rng, deadline=None):
    import update_crypto as crypto

    if deadline is not None:
        return _request_with_deadline(url, opener, pause, rng, deadline)

    def operation(_attempt):
        return _read(url, opener, pause)

    try:
        return crypto.run_retries(operation, pause, attempts=ATTEMPTS, rng=rng)
    except crypto.RefreshError as error:
        raise AlpacaError(redact(str(error))) from None


def _opener(opener):
    return opener or urllib.request.build_opener()


def _pause(pause):
    return pause or time.sleep


def _rng(rng):
    return rng or random


def _log_failure(error):
    global _logged_failure
    message = redact(str(error)).splitlines()[0][:200]
    with _lock:
        if _logged_failure:
            return
        _logged_failure = True
    print("Alpaca failed (" + message + "). Using Yahoo.", flush=True)


def _stop_prefetch(error):
    text = str(error)
    return text.startswith("429") or text.startswith("HTTP 5") or text.startswith("timeout")


def _merge_rows(into, symbol, rows):
    """Append one symbol's page. A later page may be the only place that symbol appears."""
    bucket = into.setdefault(symbol, [])
    seen = set()
    for row in bucket:
        if isinstance(row, dict) and row.get("t") is not None:
            seen.add(row.get("t"))
    for row in rows:
        if not isinstance(row, dict):
            continue
        stamp = row.get("t")
        if stamp is not None and stamp in seen:
            continue
        if stamp is not None:
            seen.add(stamp)
        bucket.append(row)


def _collect(payload, into):
    if not isinstance(payload, dict):
        raise AlpacaError("empty response")
    bars = payload.get("bars")
    if bars is None:
        bars = {}
    if not isinstance(bars, dict):
        raise AlpacaError("empty response")
    for symbol, rows in bars.items():
        if isinstance(symbol, str) and isinstance(rows, list):
            _merge_rows(into, symbol, rows)
    token = payload.get("next_page_token")
    if not isinstance(token, str) or not token.strip():
        return None
    return token.strip()


def _sort_bars(found):
    for rows in found.values():
        rows.sort(key=lambda row: row.get("t") if isinstance(row, dict) and isinstance(row.get("t"), str) else "")


def _pages(path, pairs, opener, pause, rng, deadline=None):
    found = {}
    token = None
    for _page in range(PAGE_CAP):
        if deadline is not None and time.monotonic() >= deadline:
            raise AlpacaError("timeout")
        query = list(pairs)
        if token:
            query.append(("page_token", token))
        url = DATA_BASE + path + "?" + _encode(query)
        body = _request(url, opener, pause, rng, deadline=deadline)
        try:
            payload = json.loads(body, parse_float=Decimal)
        except json.JSONDecodeError as error:
            raise AlpacaError("bad JSON") from error
        token = _collect(payload, found)
        if not token:
            break
    else:
        raise AlpacaError("history page limit")
    _sort_bars(found)
    return found


def _stock_pages(symbols, timeframe, start, end, opener, pause, rng, feed="iex", deadline=None):
    return _pages(
        STOCK_BARS,
        _stock_query(symbols, timeframe, start, end, feed=feed),
        opener,
        pause,
        rng,
        deadline=deadline,
    )


def _crypto_pages(pairs, start, end, opener, pause, rng):
    return _pages(CRYPTO_BARS, _crypto_query(pairs, start, end), opener, pause, rng)


def _crypto_rows(pairs, now, opener, pause, rng):
    start, end = _window(now, crypto_history_days())
    try:
        return _crypto_pages(pairs, start, end, opener, pause, rng)
    except AlpacaError as error:
        if len(pairs) <= 1 or _stop_prefetch(error):
            raise
        merged = {}
        limited = None
        for pair in pairs:
            try:
                merged.update(_crypto_pages([pair], start, end, opener, pause, rng))
            except AlpacaError as single:
                if _stop_prefetch(single):
                    limited = single
                    break
        if limited and not merged:
            raise limited
        return merged


def prefetch_crypto(symbols, now, opener=None, pause=None, rng=None):
    """One batched crypto read for the watchlist. Missing pairs stay unset."""
    global _crypto_failed
    symbols = _unique(symbols)
    if not symbols or not enabled():
        return
    opener = _opener(opener)
    pause = _pause(pause)
    rng = _rng(rng)
    pair_of = {}
    for symbol in symbols:
        pair = CRYPTO_PAIRS.get(symbol)
        if pair and pair not in pair_of:
            pair_of[pair] = symbol
    if not pair_of:
        return
    try:
        rows = _crypto_rows(list(pair_of), now, opener, pause, rng)
    except AlpacaError as error:
        _log_failure(error)
        with _lock:
            _crypto_failed = True
            for symbol in pair_of.values():
                _crypto[symbol] = None
        return
    parsed = {}
    for pair, symbol in pair_of.items():
        parsed[symbol] = crypto_closes(rows.get(pair) or [], now)
    with _lock:
        _crypto_failed = False
        _crypto.update(parsed)


def cached_crypto_closes(symbol):
    with _lock:
        if not configured() or _crypto_failed:
            return None
        closes = _crypto.get(symbol)
        if closes:
            return list(closes)
        return None


def crypto_missing(symbol):
    with _lock:
        if _crypto_failed or not configured():
            return False
        return symbol in _crypto and not _crypto[symbol]


def _rate_limited(error):
    return str(error).startswith("429")


def _store_stock(mapping, chunk, rows):
    for symbol in chunk:
        raw = rows.get(to_alpaca_equity(symbol)) or []
        normalized = []
        for item in raw:
            bar = stock_bar(item)
            if bar:
                normalized.append(bar)
        mapping[symbol] = normalized


def _retry_symbols_after_429(mapping, chunk, start, end, opener, pause, rng):
    """A batch still rate limited after its retries is read one symbol at a time.

    Each symbol gets the same retry budget with backoff (_request). A symbol
    that still fails is skipped and logged; it keeps no Alpaca bars, so the
    caller falls back to Yahoo for it. The other symbols are unaffected.
    """
    skipped = []
    for symbol in chunk:
        try:
            rows = _stock_pages([to_alpaca_equity(symbol)], "1Day", start, end, opener, pause, rng)
        except AlpacaError:
            skipped.append(symbol)
            continue
        _store_stock(mapping, [symbol], rows)
    if skipped:
        shown = ", ".join(skipped[:20]) + (" ..." if len(skipped) > 20 else "")
        print(
            "Alpaca rate limit: skipped " + str(len(skipped)) + " symbol(s) after retries: " + shown
            + ". Using Yahoo for them.",
            flush=True,
        )


def _fill_stock(mapping, span, opener, pause, rng, now):
    start, end = _window(now, history_days(span, "1Day"))
    aborted = False
    for chunk in _chunks(list(mapping), CHUNK):
        if aborted:
            break
        alpaca_symbols = [to_alpaca_equity(symbol) for symbol in chunk]
        try:
            rows = _stock_pages(alpaca_symbols, "1Day", start, end, opener, pause, rng)
        except AlpacaError as error:
            _log_failure(error)
            if _rate_limited(error):
                if len(chunk) > 1:
                    _retry_symbols_after_429(mapping, chunk, start, end, opener, pause, rng)
                else:
                    print("Alpaca rate limit: skipped " + chunk[0] + " after retries. Using Yahoo for it.", flush=True)
                continue
            if _stop_prefetch(error):
                aborted = True
            continue
        _store_stock(mapping, chunk, rows)


def prefetch_stock_daily(symbols, span, opener=None, pause=None, rng=None, now=None):
    """Batch regular-session daily bars. A 429 retries symbol by symbol and skips only the symbols that still fail."""
    symbols = _unique(symbols)
    if not symbols or not enabled():
        return
    opener = _opener(opener)
    pause = _pause(pause)
    rng = _rng(rng)
    mapping = {symbol: [] for symbol in symbols}
    try:
        _fill_stock(mapping, span, opener, pause, rng, now)
    finally:
        note_stock_span(span, mapping)


def note_stock_span(span, mapping):
    with _lock:
        _stock_loaded.add(span)
        for symbol, bars in mapping.items():
            _stock[(span, symbol)] = list(bars or [])


def stock_bars(symbol, span):
    with _lock:
        if span not in _stock_loaded:
            return None
        return list(_stock.get((span, symbol), []))


def sip_daily_bars(symbol, start, end, opener=None, pause=None, rng=None, deadline=None):
    """Completed SIP daily bars for one equity. Empty when keys are absent.

    Callers use this only to fill a Yahoo daily session that never arrived.
    The IEX overlay path stays on feed=iex and still drops volume. `deadline`
    is the same hard stop as the batched SIP read: timeout and retry sleep
    cannot exceed the remaining budget, and a request is not started once
    that budget is spent. A spent budget raises timeout instead of returning
    an empty series that could look like a successful miss.
    """
    if _budget_spent(deadline):
        raise AlpacaError("timeout")
    found = sip_daily_bars_multi(
        [symbol],
        start,
        end,
        opener=opener,
        pause=pause,
        rng=rng,
        deadline=deadline,
        raise_on_error=True,
    )
    if symbol not in found and _budget_spent(deadline):
        raise AlpacaError("timeout")
    return list(found.get(symbol) or [])


def sip_daily_bars_multi(
    symbols,
    start,
    end,
    opener=None,
    pause=None,
    rng=None,
    deadline=None,
    errors=None,
    raise_on_error=False,
):
    """Batched SIP daily bars. `deadline` is a hard stop for the whole read.

    Each request timeout and retry sleep is capped at the remaining budget,
    and a retry is not started once that budget is spent. Yahoo class shares
    such as UHAL-B and BRK-B are requested as UHAL.B and BRK.B. Results stay
    keyed by the Yahoo symbol. A later timeout leaves the rest unset so the
    caller can fail closed instead of waiting out the scan. Chunk errors are
    recorded in `errors` when that dict is passed; a single failed chunk does
    not drop bars already returned for earlier chunks.
    """
    symbols = _unique(symbols)
    if not symbols or not configured():
        return {}
    opener = _opener(opener)
    pause = _pause(pause)
    rng = _rng(rng)
    found = {}
    for chunk in _chunks(symbols, SIP_CHUNK):
        if deadline is not None and time.monotonic() >= deadline:
            break
        alpaca_symbols = [to_alpaca_equity(symbol) for symbol in chunk]
        try:
            rows = _stock_pages(
                alpaca_symbols, "1Day", start, end, opener, pause, rng, feed="sip", deadline=deadline
            )
        except Exception as error:
            if raise_on_error:
                raise
            message = redact(str(error)).splitlines()[0][:120]
            if errors is not None:
                for symbol in chunk:
                    errors[symbol] = message
            if _stop_prefetch(error) or (deadline is not None and time.monotonic() >= deadline):
                break
            continue
        for symbol in chunk:
            parsed = []
            for item in rows.get(to_alpaca_equity(symbol)) or []:
                bar = sip_daily_bar(item)
                if bar:
                    parsed.append(bar)
            found[symbol] = parsed
    return found


def trade_bars(symbol, interval, range_name, opener=None, pause=None, rng=None, now=None):
    """Intraday or daily OHLC for one equity. No volume field."""
    timeframe = TIMEFRAME.get(interval)
    if not timeframe:
        raise AlpacaError("unsupported timeframe")
    if not configured():
        return []
    opener = _opener(opener)
    pause = _pause(pause)
    rng = _rng(rng)
    start, end = _window(now, history_days(range_name, timeframe))
    alpaca_symbol = to_alpaca_equity(symbol)
    rows = _stock_pages([alpaca_symbol], timeframe, start, end, opener, pause, rng)
    out = []
    for item in rows.get(alpaca_symbol) or []:
        bar = trade_bar(item)
        if bar:
            out.append(bar)
    return out
