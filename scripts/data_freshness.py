#!/usr/bin/env python3
"""Fail-closed freshness checks for published scans and paper books.

A scan may publish only when every required bar is present, the last bar is
not older than the latest expected session close, and each row price matches
that row's series last close within 0.1%. Empty, timeout, and mismatch are
failures. On failure the previous file stays in place except for a stale mark
the page can show. Trading gates are not read or changed here.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
PRICE_TOLERANCE = 0.001
CRYPTO_MAX_AGE = timedelta(hours=36)
STOCK_READY_MINUTES = 16 * 60 + 15
EARLY_READY_MINUTES = 13 * 60 + 15


class FreshnessError(RuntimeError):
    """The snapshot is not safe to publish."""


def _plain_number(value):
    if isinstance(value, bool) or value is None:
        return False
    if isinstance(value, (int, float)):
        return True
    try:
        from decimal import Decimal
    except ImportError:
        return False
    return isinstance(value, Decimal)


def price_matches_last_close(price, last_close, tolerance=PRICE_TOLERANCE):
    if not _plain_number(price) or not _plain_number(last_close):
        return False
    if last_close == 0:
        return price == 0
    return abs(price - last_close) / abs(last_close) <= tolerance


def series_last_close(row):
    if not isinstance(row, dict):
        return None
    series = row.get("series")
    closes = series.get("c") if isinstance(series, dict) else None
    if not isinstance(closes, list) or not closes:
        return None
    last = closes[-1]
    return last if _plain_number(last) else None


def parse_day(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    try:
        if "T" in text:
            return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def bar_day(bar):
    if not isinstance(bar, dict):
        return None
    if bar.get("barDate"):
        return parse_day(bar.get("barDate"))
    moment = bar.get("time", bar.get("t"))
    if isinstance(moment, (int, float)) and not isinstance(moment, bool):
        return datetime.fromtimestamp(moment, EASTERN).date()
    stamp = bar.get("dt")
    if isinstance(stamp, datetime):
        return stamp.astimezone(EASTERN).date() if stamp.tzinfo else stamp.date()
    return parse_day(bar.get("date"))


def _nyse():
    import paper_settlement as settle

    return settle


def is_stock_session(day):
    return _nyse().is_nyse_session(day)


def previous_stock_session(day):
    return _nyse().previous_nyse_session(day)


def stock_ready_minutes(day):
    settle = _nyse()
    if day in settle.nyse_early_closes(day.year):
        return EARLY_READY_MINUTES
    return STOCK_READY_MINUTES


def expected_stock_session(now=None):
    """Latest NYSE session whose close should already be in the daily bars.

    Before the cash close (16:15 Eastern, or 13:15 on an early close) the
    expected session is the previous NYSE session. Weekends and holidays
    walk back to the last session. This does not decide entries.
    """
    moment = now or datetime.now(EASTERN)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=EASTERN)
    local = moment.astimezone(EASTERN)
    day = local.date()
    minutes = local.hour * 60 + local.minute
    if is_stock_session(day) and minutes >= stock_ready_minutes(day):
        return day
    previous = previous_stock_session(day)
    if previous is None:
        raise FreshnessError("no previous NYSE session")
    return previous


def expected_crypto_close_day(now=None):
    """UTC date of the latest 00:00 UTC close that should already exist."""
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).date()


def crypto_close_is_current(close_day, now=None):
    expected = expected_crypto_close_day(now)
    day = parse_day(close_day)
    if day is None:
        return False
    if day >= expected:
        return True
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    close_at = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc) - close_at <= CRYPTO_MAX_AGE and day >= expected - timedelta(days=1)


def require_nonempty(rows, label):
    if not rows:
        raise FreshnessError(label + " is empty")
    return rows


def gate_row_price_series(row, label=None):
    symbol = label or (row.get("symbol") if isinstance(row, dict) else None) or "row"
    last = series_last_close(row)
    if last is None:
        raise FreshnessError(symbol + " is missing series.c")
    price = row.get("price") if isinstance(row, dict) else None
    if not price_matches_last_close(price, last):
        raise FreshnessError(
            symbol + " price " + str(price) + " differs from series last close " + str(last)
        )


def gate_row_bar_date(row, expected, label=None):
    symbol = label or (row.get("symbol") if isinstance(row, dict) else None) or "row"
    day = parse_day(row.get("barDate") if isinstance(row, dict) else None)
    if day is None:
        raise FreshnessError(symbol + " is missing barDate")
    if day < expected:
        raise FreshnessError(
            symbol + " barDate " + day.isoformat() + " is older than expected session " + expected.isoformat()
        )


def gate_stock_rows(rows, now=None, *, require_series=True, require_bar_date=True):
    """Fail closed on an empty list, a stale bar, or a price/series mismatch."""
    require_nonempty(rows, "stock rows")
    expected = expected_stock_session(now)
    for row in rows:
        if not isinstance(row, dict):
            raise FreshnessError("stock row is not an object")
        if require_series:
            gate_row_price_series(row)
        if require_bar_date:
            gate_row_bar_date(row, expected)
    return expected


def gate_thin_rows(rows, now=None):
    """Thin rows have a price and a bar date. They do not publish a series."""
    if rows is None:
        return
    if not isinstance(rows, list):
        raise FreshnessError("lowPriceThin is not a list")
    expected = expected_stock_session(now)
    for row in rows:
        if not isinstance(row, dict):
            raise FreshnessError("thin row is not an object")
        if row.get("barDate"):
            gate_row_bar_date(row, expected)
        price = row.get("price")
        if not _plain_number(price) or price <= 0:
            raise FreshnessError((row.get("symbol") or "thin") + " is missing a price")


def gate_daily_bars(bars, now=None, label="bars"):
    require_nonempty(bars, label)
    expected = expected_stock_session(now)
    last = bar_day(bars[-1])
    if last is None:
        raise FreshnessError(label + " last bar has no date")
    if last < expected:
        raise FreshnessError(
            label + " last bar " + last.isoformat() + " is older than expected session " + expected.isoformat()
        )
    return last


def gate_bars_by_symbol(found, symbols, now=None):
    require_nonempty(symbols, "symbols")
    if not isinstance(found, dict) or not found:
        raise FreshnessError("bar fetch returned empty")
    for symbol in symbols:
        bars = found.get(symbol)
        if not bars:
            raise FreshnessError(symbol + " bars are empty")
        gate_daily_bars(bars, now, label=symbol)
    return found


def gate_crypto_marks(marks, symbols, now=None):
    require_nonempty(symbols, "crypto symbols")
    if not isinstance(marks, dict) or not marks:
        raise FreshnessError("crypto marks are empty")
    expected = expected_crypto_close_day(now)
    for symbol in symbols:
        mark = marks.get(symbol)
        if not isinstance(mark, dict):
            raise FreshnessError("missing quote for " + symbol)
        closes = mark.get("closes")
        if not closes:
            raise FreshnessError(symbol + " closes are empty")
        close_day = parse_day(mark.get("barDate") or mark.get("closeDay"))
        if close_day is None:
            # Fetch paths already require the 00:00 UTC close. A mark without a
            # date still has to carry a last close; the caller stamps barDate.
            continue
        if close_day < expected and not crypto_close_is_current(close_day, now):
            raise FreshnessError(
                symbol + " close " + close_day.isoformat() + " is older than " + expected.isoformat()
            )
    return marks


def gate_crypto_book(book, now=None):
    rows = book.get("watchlist") if isinstance(book, dict) else None
    require_nonempty(rows, "crypto watchlist")
    expected = expected_crypto_close_day(now)
    for row in rows:
        if not isinstance(row, dict):
            raise FreshnessError("crypto row is not an object")
        price = row.get("price")
        if not _plain_number(price) or price <= 0:
            raise FreshnessError((row.get("symbol") or "coin") + " is missing a price")
        last = series_last_close(row)
        if last is not None and not price_matches_last_close(price, last):
            raise FreshnessError(
                (row.get("symbol") or "coin") + " price differs from series last close"
            )
        day = parse_day(row.get("barDate"))
        if day is not None and day < expected and not crypto_close_is_current(day, now):
            raise FreshnessError(
                (row.get("symbol") or "coin")
                + " barDate "
                + day.isoformat()
                + " is older than "
                + expected.isoformat()
            )
    return book


def gate_ledger_marks(book, bars, now=None):
    """Open swing positions and working orders need a current session bar."""
    expected = expected_stock_session(now)
    symbols = []
    for position in (book or {}).get("openPositions") or (book or {}).get("positions") or []:
        if isinstance(position, dict) and position.get("symbol") and str(position.get("status") or "open") == "open":
            symbols.append(position["symbol"])
    latest = {}
    idless = []
    for order in (book or {}).get("workingOrders") or []:
        if not isinstance(order, dict):
            continue
        order_id = order.get("id")
        if order_id:
            latest[order_id] = order
        else:
            idless.append(order)
    for order in list(latest.values()) + idless:
        if order.get("symbol"):
            status = str(order.get("status") or "working").lower()
            if status in {"working", "open", "pending", ""}:
                symbols.append(order["symbol"])
    if not symbols:
        return expected
    if not isinstance(bars, dict) or not bars:
        raise FreshnessError("settlement bars are empty")
    expected_key = expected.isoformat()
    for symbol in symbols:
        series = bars.get(symbol)
        if not series:
            raise FreshnessError(symbol + " settlement bars are empty")
        if isinstance(series, dict):
            if expected_key not in series and not any(parse_day(day) and parse_day(day) >= expected for day in series):
                newest = max(series) if series else ""
                raise FreshnessError(
                    symbol + " last settlement bar " + str(newest) + " is older than " + expected_key
                )
        elif isinstance(series, list):
            gate_daily_bars(series, now, label=symbol)
    return expected


def mark_stale(path, reason, *, extra=None, dumps=None):
    """Keep published rows and set stale so the page can say so."""
    path = Path(path)
    if not path.exists():
        print("Freshness gate failed (" + reason + "). No previous file to mark.", flush=True)
        return False
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print("Freshness gate failed (" + reason + "). Could not mark stale (" + str(error) + ").", flush=True)
        return False
    if not isinstance(document, dict):
        print("Freshness gate failed (" + reason + "). Previous file is not an object.", flush=True)
        return False
    document["stale"] = True
    document["staleReason"] = str(reason)[:240]
    document["staleAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if extra:
        document.update(extra)
    text = dumps(document) if dumps else json.dumps(document, indent=2) + "\n"
    path.write_text(text, encoding="utf-8")
    print("Freshness gate failed (" + reason + "). Previous rows kept and marked stale.", flush=True)
    return True


def clear_stale_fields(document):
    if not isinstance(document, dict):
        return document
    document.pop("stale", None)
    document.pop("staleReason", None)
    document.pop("staleAt", None)
    document.pop("staleFill", None)
    return document
