#!/usr/bin/env python3
"""Fill a missing completed daily session when Yahoo's 1d series stops short.

Yahoo's daily chart sometimes omits the latest completed NYSE session even
though that session's 1-minute bars are already published. This module appends
that session only when a real source has it:

1. Alpaca SIP daily bars, when ALPACA_API_KEY_ID and ALPACA_API_SECRET_KEY
   are set. Missing keys skip this step quietly.
2. Yahoo 1-minute bars aggregated over the regular session (09:30 to 16:00
   Eastern, or 13:00 on an early close).

Nothing is forward-filled or guessed. If neither source has a usable bar for
the missing session, the original series is returned and the freshness gate
still fails closed.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import data_freshness as freshness

EASTERN = ZoneInfo("America/New_York")
YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
UA = "MondosupremeStocks/1.0 (+https://mondosupreme.com/stocks/)"
# A Yahoo daily outage of more than a few sessions is not a one-bar lag.
# Leave a longer hole for the freshness gate.
MAX_FILL_SESSIONS = 5
# Regular session is 390 minutes; an early close is 210. Require most of the
# session and a print near both the open and the close.
MIN_COVERAGE = 0.80
OPEN_GRACE = timedelta(minutes=10)
CLOSE_GRACE = timedelta(minutes=5)


def _moment(now):
    moment = now or datetime.now(EASTERN)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=EASTERN)
    return moment.astimezone(EASTERN)


def session_close_minutes(day):
    settle = freshness._nyse()
    if day in settle.nyse_early_closes(day.year):
        return 13 * 60
    return 16 * 60


def session_bounds(day):
    opened = datetime(day.year, day.month, day.day, 9, 30, tzinfo=EASTERN)
    close_minutes = session_close_minutes(day)
    closed = datetime(
        day.year, day.month, day.day, close_minutes // 60, close_minutes % 60, tzinfo=EASTERN
    )
    return opened, closed


def expected_minute_count(day):
    opened, closed = session_bounds(day)
    return int((closed - opened).total_seconds() // 60)


def bar_session_day(bar):
    return freshness.bar_day(bar)


def last_session_day(bars):
    if not bars:
        return None
    return bar_session_day(bars[-1])


def missing_completed_sessions(bars, now=None):
    """Completed sessions after the last daily bar, through the expected session.

    Returns an empty list when the series is already current, empty, or so far
    behind that filling would invent a long history.
    """
    expected = freshness.expected_stock_session(_moment(now))
    last = last_session_day(bars)
    if last is None or last >= expected:
        return []
    missing = []
    probe = last
    settle = freshness._nyse()
    for _ in range(MAX_FILL_SESSIONS + 1):
        nxt = settle.next_nyse_session(probe)
        if nxt is None or nxt > expected:
            break
        missing.append(nxt)
        probe = nxt
    if not missing or missing[-1] != expected or len(missing) > MAX_FILL_SESSIONS:
        return []
    return missing


def _plain_ohlcv(opened, high, low, close, volume):
    try:
        opened = float(opened)
        high = float(high)
        low = float(low)
        close = float(close)
        volume = float(volume)
    except (TypeError, ValueError):
        return None
    if min(opened, high, low, close) <= 0 or volume < 0:
        return None
    if high < max(opened, close, low) or low > min(opened, close, high):
        return None
    return opened, high, low, close, volume


def daily_bar_stamp(day):
    """Unix time at the regular open, so the Eastern session date matches Yahoo."""
    return int(datetime(day.year, day.month, day.day, 9, 30, tzinfo=EASTERN).timestamp())


def make_daily_bar(day, opened, high, low, close, volume):
    prices = _plain_ohlcv(opened, high, low, close, volume)
    if prices is None:
        return None
    opened, high, low, close, volume = prices
    return {
        "time": daily_bar_stamp(day),
        "open": opened,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
        "barDate": day.isoformat(),
    }


def _session_day_of_alpaca(bar):
    if not isinstance(bar, dict):
        return None
    if bar.get("barDate"):
        return freshness.parse_day(bar.get("barDate"))
    moment = bar.get("time", bar.get("t"))
    if isinstance(moment, (int, float)) and not isinstance(moment, bool):
        return datetime.fromtimestamp(moment, EASTERN).date()
    return freshness.parse_day(bar.get("date"))


def alpaca_bar_for_session(bars, day):
    for bar in bars or []:
        if _session_day_of_alpaca(bar) != day:
            continue
        built = make_daily_bar(
            day,
            bar.get("open", bar.get("o")),
            bar.get("high", bar.get("h")),
            bar.get("low", bar.get("l")),
            bar.get("close", bar.get("c")),
            bar.get("volume", bar.get("v")),
        )
        if built:
            return built
    return None


def _minute_moment(bar):
    if not isinstance(bar, dict):
        return None
    stamp = bar.get("dt")
    if isinstance(stamp, datetime):
        return stamp.astimezone(EASTERN) if stamp.tzinfo else stamp.replace(tzinfo=EASTERN)
    moment = bar.get("time", bar.get("t"))
    if isinstance(moment, (int, float)) and not isinstance(moment, bool):
        return datetime.fromtimestamp(moment, EASTERN)
    return None


def regular_session_minutes(minute_bars, day):
    opened, closed = session_bounds(day)
    kept = []
    for bar in minute_bars or []:
        moment = _minute_moment(bar)
        if moment is None or moment < opened or moment >= closed:
            continue
        prices = _plain_ohlcv(
            bar.get("open", bar.get("o")),
            bar.get("high", bar.get("h")),
            bar.get("low", bar.get("l")),
            bar.get("close", bar.get("c")),
            bar.get("volume", bar.get("v", 0)),
        )
        if prices is None:
            continue
        kept.append((moment, prices))
    kept.sort(key=lambda item: item[0])
    return kept


def aggregate_session_bar(minute_bars, day):
    """Build one daily bar from regular-session 1-minute bars.

    Open is the first open, high is the max, low is the min, close is the last
    close, and volume is the sum. The series is accepted only when it covers
    the session through the cash close.
    """
    kept = regular_session_minutes(minute_bars, day)
    if not kept:
        return None
    opened, closed = session_bounds(day)
    first_moment = kept[0][0]
    last_moment = kept[-1][0]
    if first_moment > opened + OPEN_GRACE:
        return None
    if last_moment < closed - CLOSE_GRACE:
        return None
    needed = max(1, int(expected_minute_count(day) * MIN_COVERAGE))
    if len(kept) < needed:
        return None
    first_open = kept[0][1][0]
    high = max(item[1][1] for item in kept)
    low = min(item[1][2] for item in kept)
    last_close = kept[-1][1][3]
    volume = sum(item[1][4] for item in kept)
    return make_daily_bar(day, first_open, high, low, last_close, volume)


def _yahoo_minute_url(symbol):
    return (
        YAHOO_CHART.format(symbol=urllib.parse.quote(symbol, safe=""))
        + "?interval=1m&range=5d&includePrePost=false"
    )


def fetch_yahoo_minutes(symbol, opener=None):
    opener = opener or urllib.request.build_opener()
    request = urllib.request.Request(
        _yahoo_minute_url(symbol),
        headers={"User-Agent": UA, "Accept": "application/json"},
    )
    with opener.open(request, timeout=30) as response:
        payload = json.loads(response.read())
    result = ((payload.get("chart") or {}).get("result") or [None])[0]
    if not isinstance(result, dict):
        return []
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    bars = []
    for index, moment in enumerate(timestamps):
        try:
            opened = quote["open"][index]
            high = quote["high"][index]
            low = quote["low"][index]
            close = quote["close"][index]
            volume = quote["volume"][index]
        except (TypeError, IndexError, KeyError):
            continue
        if None in (opened, high, low, close):
            continue
        bars.append({
            "time": int(moment),
            "open": opened,
            "high": high,
            "low": low,
            "close": close,
            "volume": 0 if volume is None else volume,
        })
    return bars


def fetch_alpaca_sip_daily(symbol, day, opener=None, pause=None, rng=None):
    import alpaca_data

    if not alpaca_data.configured():
        return []
    start = datetime(day.year, day.month, day.day, tzinfo=EASTERN).astimezone(timezone.utc)
    end = start + timedelta(days=2)
    return alpaca_data.sip_daily_bars(
        symbol, start, end, opener=opener, pause=pause, rng=rng
    )


def _log_fill(day, symbol, source):
    print(
        "daily bar " + day.isoformat() + " " + symbol + " filled from " + source,
        flush=True,
    )


def fill_missing_daily_bars(
    symbol,
    bars,
    now=None,
    *,
    alpaca_fetch=None,
    yahoo_minute_fetch=None,
    alpaca_opener=None,
    yahoo_opener=None,
):
    """Append missing completed sessions. Original bars stay when fill fails."""
    series = [dict(bar) for bar in (bars or [])]
    missing = missing_completed_sessions(series, now)
    if not missing:
        return series
    minute_bars = None
    for day in missing:
        filled = None
        source = None
        try:
            if alpaca_fetch is not None:
                alpaca_rows = alpaca_fetch(symbol, day)
            else:
                alpaca_rows = fetch_alpaca_sip_daily(symbol, day, opener=alpaca_opener)
            filled = alpaca_bar_for_session(alpaca_rows, day)
            if filled:
                source = "alpaca-sip"
        except Exception:
            filled = None
        if filled is None:
            try:
                if minute_bars is None:
                    if yahoo_minute_fetch is not None:
                        minute_bars = yahoo_minute_fetch(symbol)
                    else:
                        minute_bars = fetch_yahoo_minutes(symbol, opener=yahoo_opener)
                filled = aggregate_session_bar(minute_bars, day)
                if filled:
                    source = "yahoo-1m"
            except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, TypeError, ValueError, KeyError):
                filled = None
        if filled is None:
            return [dict(bar) for bar in (bars or [])]
        series.append(filled)
        _log_fill(day, symbol, source)
    return series


def fill_trade_daily_bars(symbol, bars, now=None, **kwargs):
    """Fill day-trade daily bars shaped as t/dt/o/h/l/c/v."""
    canonical = []
    for bar in bars or []:
        canonical.append({
            "time": bar.get("t", bar.get("time")),
            "open": bar.get("o", bar.get("open")),
            "high": bar.get("h", bar.get("high")),
            "low": bar.get("l", bar.get("low")),
            "close": bar.get("c", bar.get("close")),
            "volume": bar.get("v", bar.get("volume", 0)),
            "dt": bar.get("dt"),
        })
    filled = fill_missing_daily_bars(symbol, canonical, now, **kwargs)
    if len(filled) == len(canonical):
        return bars
    out = list(bars or [])
    for bar in filled[len(canonical):]:
        stamp = int(bar["time"])
        out.append({
            "t": stamp,
            "dt": datetime.fromtimestamp(stamp, EASTERN),
            "o": bar["open"],
            "h": bar["high"],
            "l": bar["low"],
            "c": bar["close"],
            "v": bar["volume"],
        })
    return out


def fill_settlement_bars(symbol, bars_by_day, now=None, **kwargs):
    """Fill settlement maps keyed by session date. Volume is not stored."""
    canonical = []
    for day_key, bar in sorted((bars_by_day or {}).items()):
        day = freshness.parse_day(day_key)
        if day is None or not isinstance(bar, dict):
            continue
        canonical.append({
            "time": daily_bar_stamp(day),
            "open": bar.get("open"),
            "high": bar.get("high"),
            "low": bar.get("low"),
            "close": bar.get("close"),
            "volume": bar.get("volume", 1),
            "barDate": day.isoformat(),
        })
    filled = fill_missing_daily_bars(symbol, canonical, now, **kwargs)
    if len(filled) == len(canonical):
        return bars_by_day
    out = dict(bars_by_day or {})
    for bar in filled[len(canonical):]:
        day = bar_session_day(bar)
        if day is None:
            continue
        out[day.isoformat()] = {
            "open": bar["open"],
            "high": bar["high"],
            "low": bar["low"],
            "close": bar["close"],
        }
    return out
