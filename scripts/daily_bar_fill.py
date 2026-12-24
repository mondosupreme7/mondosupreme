#!/usr/bin/env python3
"""Fill a missing completed daily session when Yahoo's 1d series stops short.

Yahoo's daily chart sometimes omits the latest completed NYSE session even
though that session's 1-minute bars are already published. This module appends
that session only when a real source has it:

1. Alpaca SIP daily bars, batched across symbols, when ALPACA_API_KEY_ID and
   ALPACA_API_SECRET_KEY are set. Missing keys skip this step quietly. A
   ticker that is not in the batched cache uses a single-ticker SIP read
   under the same hard fill deadline.
2. Yahoo 1-minute bars aggregated over the regular session (09:30 to 16:00
   Eastern, or 13:00 on an early close).

Nothing is forward-filled or guessed. If neither source has a usable bar for
the missing session, the original series is returned and the freshness gate
still fails closed. A miss logs one diagnosable line per ticker. Key values
are never written to logs or to the stale snapshot.
"""

from __future__ import annotations

import json
import threading
import time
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
SIP_BUDGET_SECONDS = 90
MINUTE_BUDGET_SECONDS = 60
DIAG_SAMPLE_CAP = 20

_lock = threading.Lock()
# Cache keys are (expected session ISO date, Yahoo ticker). A ticker-only key
# would reuse bars across a session roll, such as 13:15 ET on an early close.
_sip_cache = {}
_sip_errors = {}
_sip_attempted = set()
_sip_batch = {}
_sip_session = None
_misses = []
_fills = []
_sip_deadline = None
_minute_deadline = None
_minute_started = None


def reset_fill_state():
    """Drop cached SIP bars, budgets, and miss diagnostics. Tests call this."""
    global _sip_deadline, _minute_deadline, _minute_started, _sip_session
    with _lock:
        _sip_cache.clear()
        _sip_errors.clear()
        _sip_attempted.clear()
        _sip_batch.clear()
        _misses.clear()
        _fills.clear()
        _sip_session = None
        _sip_deadline = None
        _minute_deadline = None
        _minute_started = None


def _session_key(session):
    if hasattr(session, "isoformat"):
        return session.isoformat()
    return str(session)


def _sip_key(session, symbol):
    return (_session_key(session), symbol)


def _drop_other_sip_sessions(session_key):
    """Caller holds _lock. Bars from another expected session are not reused."""
    global _sip_session
    for mapping in (_sip_cache, _sip_errors):
        for key in [item for item in mapping if not (isinstance(item, tuple) and item[0] == session_key)]:
            mapping.pop(key, None)
    for key in [item for item in list(_sip_attempted) if not (isinstance(item, tuple) and item[0] == session_key)]:
        _sip_attempted.discard(key)
    for key in [item for item in list(_sip_batch) if item != session_key]:
        _sip_batch.pop(key, None)
    _sip_session = session_key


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


def _redact(text):
    try:
        import alpaca_data

        return alpaca_data.redact(text)
    except Exception:
        return str(text)


def _latest_day(bars, day_of):
    latest = None
    for bar in bars or []:
        day = day_of(bar)
        if day is None:
            continue
        if latest is None or day > latest:
            latest = day
    return latest.isoformat() if latest else None


def _error_status(error):
    if isinstance(error, urllib.error.HTTPError):
        return "HTTP " + str(int(getattr(error, "code", 0) or 0))
    if isinstance(error, TimeoutError):
        return "timeout"
    text = _redact(str(error)).splitlines()[0][:120]
    lowered = text.lower()
    if "timed out" in lowered or "timeout" in lowered:
        return "timeout"
    if "HTTP " in text:
        start = text.index("HTTP ")
        code = text[start + 5:start + 8]
        if code.isdigit():
            return "HTTP " + code
        return text[start:start + 12]
    if text.startswith("429"):
        return "HTTP 429"
    return text or type(error).__name__


def fetch_yahoo_minutes(symbol, opener=None):
    bars, _info = fetch_yahoo_minutes_result(symbol, opener=opener)
    return bars


def fetch_yahoo_minutes_result(symbol, opener=None):
    opener = opener or urllib.request.build_opener()
    request = urllib.request.Request(
        _yahoo_minute_url(symbol),
        headers={"User-Agent": UA, "Accept": "application/json"},
    )
    try:
        with opener.open(request, timeout=30) as response:
            payload = json.loads(response.read())
            status = "HTTP " + str(getattr(response, "status", 200) or 200)
    except Exception as error:
        return [], {
            "status": _error_status(error),
            "bars": 0,
            "latest": None,
        }
    result = ((payload.get("chart") or {}).get("result") or [None])[0]
    if not isinstance(result, dict):
        return [], {"status": status, "bars": 0, "latest": None}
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
    return bars, {
        "status": status,
        "bars": len(bars),
        "latest": _latest_day(bars, lambda bar: datetime.fromtimestamp(bar["time"], EASTERN).date()),
    }


def _session_window(day):
    start = datetime(day.year, day.month, day.day, tzinfo=EASTERN).astimezone(timezone.utc)
    return start, start + timedelta(days=2)


def _fill_window(expected):
    """SIP window covering the sessions a Yahoo daily hole is allowed to fill."""
    start_day = expected
    settle = freshness._nyse()
    for _ in range(MAX_FILL_SESSIONS):
        previous = settle.previous_nyse_session(start_day)
        if previous is None:
            break
        start_day = previous
    start = datetime(start_day.year, start_day.month, start_day.day, tzinfo=EASTERN).astimezone(timezone.utc)
    end = datetime(expected.year, expected.month, expected.day, tzinfo=EASTERN).astimezone(timezone.utc) + timedelta(days=2)
    return start, end


def _sip_fill_deadline():
    """Hard SIP fill deadline. Starts the 90s budget if prefetch has not."""
    global _sip_deadline
    with _lock:
        if _sip_deadline is None:
            _sip_deadline = time.monotonic() + SIP_BUDGET_SECONDS
        return _sip_deadline


def fetch_alpaca_sip_daily(symbol, day, opener=None, pause=None, rng=None, deadline=None):
    rows, _info = fetch_alpaca_sip_result(
        symbol, day, opener=opener, pause=pause, rng=rng, deadline=deadline
    )
    return rows


def fetch_alpaca_sip_result(symbol, day, opener=None, pause=None, rng=None, deadline=None):
    import alpaca_data

    if not alpaca_data.configured():
        return [], {
            "status": "creds missing",
            "credsMissing": True,
            "bars": 0,
            "latest": None,
        }
    if deadline is None:
        deadline = _sip_fill_deadline()
    if time.monotonic() >= deadline:
        return [], {
            "status": "timeout",
            "bars": 0,
            "latest": None,
        }
    start, end = _session_window(day)
    try:
        rows = alpaca_data.sip_daily_bars(
            symbol, start, end, opener=opener, pause=pause, rng=rng, deadline=deadline
        )
    except Exception as error:
        return [], {
            "status": _error_status(error),
            "bars": 0,
            "latest": None,
        }
    return rows, {
        "status": "ok",
        "bars": len(rows),
        "latest": _latest_day(rows, _session_day_of_alpaca),
    }


def prefetch_sip_daily(symbols, now=None, budget_seconds=SIP_BUDGET_SECONDS, opener=None, pause=None, rng=None):
    """One batched SIP daily read for the expected session. Stops at the time budget."""
    global _sip_deadline
    import alpaca_data

    expected = freshness.expected_stock_session(_moment(now))
    session_key = expected.isoformat()
    wanted = []
    for symbol in symbols or []:
        if symbol and symbol not in wanted:
            wanted.append(symbol)
    deadline = time.monotonic() + max(0, float(budget_seconds))
    with _lock:
        if _sip_session != session_key:
            _drop_other_sip_sessions(session_key)
        _sip_deadline = deadline
        _sip_batch[session_key] = {
            "status": "pending",
            "symbols": len(wanted),
        }
    if not wanted:
        return
    if not alpaca_data.configured():
        with _lock:
            _sip_batch[session_key] = {
                "status": "creds missing",
                "credsMissing": True,
                "symbols": len(wanted),
            }
            for symbol in wanted:
                key = _sip_key(session_key, symbol)
                _sip_attempted.add(key)
                _sip_cache[key] = []
                _sip_errors[key] = {
                    "status": "creds missing",
                    "credsMissing": True,
                    "bars": 0,
                    "latest": None,
                }
        return
    start, end = _fill_window(expected)
    errors = {}
    try:
        found = alpaca_data.sip_daily_bars_multi(
            wanted, start, end, opener=opener, pause=pause, rng=rng, deadline=deadline, errors=errors
        )
        status = "ok"
        error = None
    except Exception as caught:
        found = {}
        status = _error_status(caught)
        error = status
        for symbol in wanted:
            errors.setdefault(symbol, error)
    unfinished = [symbol for symbol in wanted if symbol not in found]
    timed_out = bool(unfinished) and (
        time.monotonic() >= deadline or status == "timeout" or (error or "").startswith("timeout")
    )
    if unfinished and not timed_out and not errors and status == "ok":
        timed_out = time.monotonic() >= deadline
    with _lock:
        batch_status = status
        if timed_out and status == "ok":
            batch_status = "timeout"
        elif errors and status == "ok" and not found:
            batch_status = _error_status(Exception(next(iter(errors.values()))))
        _sip_batch[session_key] = {
            "status": batch_status,
            "symbols": len(wanted),
            "returned": len(found),
            "error": error or (next(iter(errors.values())) if errors else None),
        }
        for symbol in wanted:
            key = _sip_key(session_key, symbol)
            _sip_attempted.add(key)
            if symbol in found:
                rows = list(found.get(symbol) or [])
                _sip_cache[key] = rows
                _sip_errors[key] = {
                    "status": "ok",
                    "bars": len(rows),
                    "latest": _latest_day(rows, _session_day_of_alpaca),
                }
            elif symbol in errors:
                err_status = _error_status(Exception(errors[symbol]))
                timed_out_error = err_status == "timeout" or "timeout" in str(errors[symbol]).lower()
                _sip_cache[key] = None if timed_out_error or timed_out else []
                _sip_errors[key] = {
                    "status": "timeout" if timed_out_error or timed_out else err_status,
                    "bars": 0,
                    "latest": None,
                }
            elif timed_out:
                _sip_cache[key] = None
                _sip_errors[key] = {"status": "timeout", "bars": 0, "latest": None}
            else:
                _sip_cache[key] = []
                _sip_errors[key] = {"status": "ok", "bars": 0, "latest": None}


def _cached_sip(symbol, session):
    key = _sip_key(session, symbol)
    session_key = _session_key(session)
    with _lock:
        if _sip_session is not None and _sip_session != session_key:
            return False, None, None
        if key not in _sip_attempted:
            return False, None, None
        rows = _sip_cache.get(key)
        info = dict(_sip_errors.get(key) or {})
        batch = dict(_sip_batch.get(session_key) or {})
    if rows is None:
        return True, [], {
            "status": "timeout",
            "bars": 0,
            "latest": None,
        }
    if not info:
        info = {
            "status": batch.get("status") or "ok",
            "bars": len(rows or []),
            "latest": _latest_day(rows, _session_day_of_alpaca),
        }
    else:
        info["bars"] = len(rows or [])
        info["latest"] = _latest_day(rows, _session_day_of_alpaca)
    if batch.get("credsMissing") or info.get("credsMissing"):
        info["status"] = "creds missing"
        info["credsMissing"] = True
    return True, list(rows or []), info


def _minute_budget_open():
    global _minute_deadline, _minute_started
    with _lock:
        if _minute_started is None:
            _minute_started = time.monotonic()
            _minute_deadline = _minute_started + MINUTE_BUDGET_SECONDS
        return time.monotonic() < _minute_deadline


def _source_clause(name, info):
    info = info or {}
    parts = [name]
    if info.get("credsMissing"):
        parts.append("creds missing")
    else:
        parts.append(str(info.get("status") or "not tried"))
    parts.append("bars=" + str(info.get("bars") or 0))
    parts.append("latest=" + str(info.get("latest") or "none"))
    return " ".join(parts)


def _log_fill(day, symbol, source):
    print(
        "daily bar " + day.isoformat() + " " + symbol + " filled from " + source,
        flush=True,
    )
    with _lock:
        _fills.append({
            "symbol": symbol,
            "day": day.isoformat(),
            "source": source,
        })


def fill_records():
    """Successful hole fills for this run. Never includes key values."""
    with _lock:
        return [dict(item) for item in _fills]


def _log_miss(day, symbol, sip_info, minute_info):
    line = (
        "daily bar " + day.isoformat() + " " + symbol + " unfilled: "
        + _source_clause("alpaca-sip", sip_info)
        + "; "
        + _source_clause("yahoo-1m", minute_info)
    )
    print(_redact(line), flush=True)
    record = {
        "symbol": symbol,
        "day": day.isoformat(),
        "alpacaSip": {
            "status": (sip_info or {}).get("status"),
            "credsMissing": bool((sip_info or {}).get("credsMissing")),
            "bars": (sip_info or {}).get("bars") or 0,
            "latest": (sip_info or {}).get("latest"),
        },
        "yahoo1m": {
            "status": (minute_info or {}).get("status"),
            "bars": (minute_info or {}).get("bars") or 0,
            "latest": (minute_info or {}).get("latest"),
        },
    }
    with _lock:
        _misses.append(record)


def fill_diagnostics():
    """Capped miss summary for the stale snapshot. Never includes key values."""
    with _lock:
        samples = [_redact_record(item) for item in _misses[:DIAG_SAMPLE_CAP]]
        missed = len(_misses)
        batch = {day: dict(info) for day, info in _sip_batch.items()}
        raw_samples = list(_misses[:DIAG_SAMPLE_CAP])
    summary = []
    for item in raw_samples:
        summary.append(
            item.get("symbol", "")
            + " "
            + item.get("day", "")
            + " "
            + _source_clause("alpaca-sip", item.get("alpacaSip"))
            + "; "
            + _source_clause("yahoo-1m", item.get("yahoo1m"))
        )
    return {
        "missed": missed,
        "sampleCap": DIAG_SAMPLE_CAP,
        "sipBatch": batch,
        "samples": samples,
        "summary": [_redact(line) for line in summary],
    }


def _redact_record(item):
    text = _redact(json.dumps(item, sort_keys=True))
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"symbol": item.get("symbol"), "day": item.get("day"), "status": "redacted"}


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
    expected = freshness.expected_stock_session(_moment(now))
    minute_bars = None
    minute_info = None
    for day in missing:
        filled = None
        source = None
        sip_info = {"status": "not tried", "bars": 0, "latest": None}
        try:
            if alpaca_fetch is not None:
                alpaca_rows = alpaca_fetch(symbol, day) or []
                sip_info = {
                    "status": "ok",
                    "bars": len(alpaca_rows),
                    "latest": _latest_day(alpaca_rows, _session_day_of_alpaca),
                }
            else:
                cached, alpaca_rows, sip_info = _cached_sip(symbol, expected)
                if not cached:
                    alpaca_rows, sip_info = fetch_alpaca_sip_result(
                        symbol, day, opener=alpaca_opener, deadline=_sip_fill_deadline()
                    )
            filled = alpaca_bar_for_session(alpaca_rows, day)
            if filled:
                source = "alpaca-sip"
        except Exception as error:
            sip_info = {"status": _error_status(error), "bars": 0, "latest": None}
            filled = None
        if filled is None:
            if yahoo_minute_fetch is None and not _minute_budget_open():
                minute_info = {"status": "timeout", "bars": 0, "latest": None}
            else:
                try:
                    if minute_bars is None:
                        if yahoo_minute_fetch is not None:
                            minute_bars = yahoo_minute_fetch(symbol) or []
                            minute_info = {
                                "status": "ok",
                                "bars": len(minute_bars),
                                "latest": _latest_day(
                                    minute_bars,
                                    lambda bar: (
                                        _minute_moment(bar).date() if _minute_moment(bar) else None
                                    ),
                                ),
                            }
                        else:
                            minute_bars, minute_info = fetch_yahoo_minutes_result(
                                symbol, opener=yahoo_opener
                            )
                    filled = aggregate_session_bar(minute_bars, day)
                    if filled:
                        source = "yahoo-1m"
                    elif minute_bars and minute_info and minute_info.get("status") == "ok":
                        minute_info = dict(minute_info)
                        minute_info["status"] = "ok coverage incomplete"
                except Exception as error:
                    minute_info = {"status": _error_status(error), "bars": 0, "latest": None}
                    filled = None
        if filled is None:
            _log_miss(day, symbol, sip_info, minute_info or {"status": "not tried", "bars": 0, "latest": None})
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
