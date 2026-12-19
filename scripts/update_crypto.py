#!/usr/bin/env python3
"""Refresh the paper crypto watchlist from the latest 00:00 UTC close.

Paper book only. This does not place an order and it is not advice. Closes
are read from Alpaca's crypto bars when the market-data keys are set, then
from the Yahoo chart for BTC-USD, ETH-USD, SOL-USD, XRP-USD, ADA-USD, and
DOGE-USD, then from the CoinGecko market chart. Those six try Yahoo twice
and then CoinGecko; the eight-try wait is only for a source nothing else can
replace. Shiba Inu and Canton stay on
CoinGecko when Alpaca has no completed close. The $20M volume gate stays on
Yahoo or CoinGecko volume; Alpaca's venue volume is not used for that gate.
Shiba Inu keeps the source's full decimal. The job writes price, 30-day
change, percent versus the 200-day, the 200-day, and the note. It also writes
updatedAt and the status line. Sleeve and rules are left as stored. A failed
or incomplete quote leaves the file untouched. No partial book and no
stand-in price.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATH = ROOT / "stocks" / "crypto.json"
YAHOO = (
    "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    "?range=1y&interval=1d&includePrePost=false"
)
GECKO = (
    "https://api.coingecko.com/api/v3/coins/{coin}/market_chart"
    "?vs_currency=usd&days=365"
)
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
# Eight reads is the last resort, for a source nothing else can replace.
# The seven waits sum to 400s (~6.7 min). Jitter of 0.85x-1.15x keeps that
# band inside about 5.7-7.7 minutes. Coins that CoinGecko can price do not
# spend this budget on Yahoo; see QUICK_ATTEMPTS.
ATTEMPTS = 8
BACKOFF_SCHEDULE = (6, 12, 24, 48, 80, 110, 120)
JITTER_LOW = 0.85
JITTER_HIGH = 1.15
RETRY_AFTER_CAP = 120
SYMBOL_PAUSE = 2.0
FALLBACK_ATTEMPTS = 3
# Two Yahoo tries, then CoinGecko. One wait is the first backoff slot (~6s),
# so six coins stay inside a few minutes even when Yahoo has no 00:00 close.
QUICK_ATTEMPTS = 2
# 200-day average plus the earlier day the slope reads. A series that covers
# this window is enough; extra fallback history is pre-listing length.
REQUIRED_CLOSES = 201
RETRYABLE_HTTP = (429, 500, 502, 503, 504)
MISSING_CLOSE = "missing the 00:00 UTC close"
# Free CoinGecko ids for the Yahoo symbols. Same public market_chart endpoint
# SHIB and CC already use. No API key.
YAHOO_GECKO = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
    "XRP": "ripple",
    "ADA": "cardano",
    "DOGE": "dogecoin",
}
_YAHOO_HOST = re.compile(r"query[12](?=\.finance\.yahoo\.com)")
# symbol, venue, market id, full decimal precision
SOURCES = (
    ("BTC", "yahoo", "BTC-USD", False),
    ("ETH", "yahoo", "ETH-USD", False),
    ("SOL", "yahoo", "SOL-USD", False),
    ("XRP", "yahoo", "XRP-USD", False),
    ("ADA", "yahoo", "ADA-USD", False),
    ("DOGE", "yahoo", "DOGE-USD", False),
    ("SHIB", "gecko", "shiba-inu", True),
    ("CC", "gecko", "canton-network", False),
)
SOURCE_BY_SYMBOL = {symbol: (venue, market, full) for symbol, venue, market, full in SOURCES}
CHANGE_DAYS = 30


class RefreshError(RuntimeError):
    """A quote or a file problem that must leave the JSON untouched."""


def parse_now(text):
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as error:
        raise RefreshError("clock time is not an ISO datetime") from error
    if moment.tzinfo is None:
        raise RefreshError("clock time must include a timezone")
    return moment


def mark_day(now):
    moment = now.astimezone(timezone.utc)
    return datetime(moment.year, moment.month, moment.day, tzinfo=timezone.utc).date()


def stamp(now):
    return now.astimezone(EASTERN).isoformat(timespec="seconds")


def whole_number(value):
    try:
        number = value if isinstance(value, Decimal) else Decimal(str(value))
    except (ArithmeticError, ValueError):
        return None
    if not number.is_finite() or number != number.to_integral_value():
        return None
    return int(number)


def midnight_date(seconds):
    moment = datetime.fromtimestamp(int(seconds), timezone.utc)
    if (moment.hour, moment.minute, moment.second, moment.microsecond) != (0, 0, 0, 0):
        return None
    return moment.date()


def point_day(raw_time):
    number = whole_number(raw_time)
    if number is None:
        return None
    if number > 10**11:
        if number % 1000 != 0:
            return None
        number //= 1000
    return midnight_date(number)


def as_decimal(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = value if isinstance(value, Decimal) else Decimal(str(value))
    except (ArithmeticError, ValueError):
        return None
    if not number.is_finite():
        return None
    return number


def plain_number(value):
    if isinstance(value, bool):
        raise RefreshError("bad number")
    if isinstance(value, int):
        return str(value)
    number = value if isinstance(value, Decimal) else Decimal(str(value))
    text = format(number, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in ("", "-", "-0"):
        return "0"
    return text


def read_rules(rules):
    """Pull the daily screen out of the stored rule strings.

    The screen is the Bitcoin close versus its own average, each coin versus
    its own rising average, and the dollar-volume minimum. An order's stop,
    payoff, and size are not in a daily quote, so those rules are not scored.
    """
    if not isinstance(rules, list) or not any(isinstance(rule, str) and rule.strip() for rule in rules):
        raise RefreshError("rules are missing")
    lengths = set()
    volume = None
    label = None
    btc_gate = False
    rising = False
    for rule in rules:
        if not isinstance(rule, str):
            continue
        low = rule.lower()
        for found in re.findall(r"(\d+)\s*-\s*day", rule, re.I):
            if any(word in low for word in ("above", "rising", "bitcoin")):
                lengths.add(int(found))
        if "bitcoin" in low and "above" in low and "day" in low:
            btc_gate = True
        if "rising" in low and "day" in low:
            rising = True
        match = re.search(r"\$(\d+(?:\.\d+)?)\s*([mb])\b", rule, re.I)
        if match and "volume" in low:
            amount = Decimal(match.group(1))
            unit = match.group(2).upper()
            volume = amount * (Decimal(1_000_000) if unit == "M" else Decimal(1_000_000_000))
            label = "$" + match.group(1) + unit
    if len(lengths) != 1 or volume is None or not btc_gate or not rising:
        raise RefreshError("rules do not state the daily screen")
    days = lengths.pop()
    if days < CHANGE_DAYS or volume <= 0:
        raise RefreshError("rules do not state the daily screen")
    return {"days": days, "volume": volume, "label": label, "btc_gate": btc_gate, "rising": rising}


def average(values):
    total = sum(values, Decimal(0))
    return (total / Decimal(len(values))).quantize(Decimal("1e-18"), rounding=ROUND_HALF_UP)


def publish_price(value, full):
    # Shiba Inu keeps the source decimal. Rounding it is what loses the quote.
    if full:
        return value
    magnitude = abs(value)
    if magnitude >= 1:
        quantum = Decimal("0.01")
    elif magnitude >= Decimal("0.01"):
        quantum = Decimal("0.0001")
    else:
        quantum = Decimal("1e-8")
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def as_int_percent(value):
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def metrics(mark, spec, full):
    closes = mark["closes"]
    days = spec["days"]
    if len(closes) < days + 1:
        raise RefreshError("not enough daily closes")
    current = average(closes[-days:])
    previous = average(closes[-days - 1:-1])
    if current <= 0 or previous <= 0 or closes[-1] <= 0 or closes[-1 - CHANGE_DAYS] <= 0:
        raise RefreshError("bad close")
    if current > previous:
        slope = "rising"
    elif current < previous:
        slope = "falling"
    else:
        slope = "flat"
    price = publish_price(closes[-1], full)
    ma200 = publish_price(current, full)
    if price <= 0 or ma200 <= 0:
        raise RefreshError("bad close")
    change = as_int_percent((closes[-1] / closes[-1 - CHANGE_DAYS] - 1) * Decimal(100))
    versus = as_int_percent((price / ma200 - 1) * Decimal(100))
    volume = mark["volume"]
    if volume is None or volume < 0:
        raise RefreshError("missing volume")
    if volume < spec["volume"]:
        note = "under the " + spec["label"] + " volume minimum."
    else:
        note = ""
    return {
        "price": price,
        "chg30d": change,
        "vs200d": versus,
        "ma200": ma200,
        "note": note,
        "slope": slope,
        "volume": volume,
        "barDate": mark.get("barDate"),
    }


def qualifies(stats, btc_above, spec):
    if spec["btc_gate"] and not btc_above:
        return False
    if stats["price"] <= stats["ma200"]:
        return False
    if spec["rising"] and stats["slope"] != "rising":
        return False
    if stats["volume"] < spec["volume"]:
        return False
    return True


def eligible_sentence(symbols):
    if not symbols:
        return "No coin is eligible."
    if len(symbols) == 1:
        return symbols[0] + " is eligible."
    if len(symbols) == 2:
        return symbols[0] + " and " + symbols[1] + " are eligible."
    return ", ".join(symbols[:-1]) + ", and " + symbols[-1] + " are eligible."


def btc_sentence(versus, slope, days):
    if versus > 0:
        relation = str(versus) + "% above"
    elif versus < 0:
        relation = str(abs(versus)) + "% under"
    else:
        relation = "on"
    return "Bitcoin is " + relation + " a " + slope + " " + str(days) + "-day."


def status_sentence(btc, symbols, days):
    return eligible_sentence(symbols) + " " + btc_sentence(btc["vs200d"], btc["slope"], days)


def place(row, stats):
    ordered = {
        "symbol": row["symbol"],
        "name": row["name"],
        "price": stats["price"],
        "chg30d": stats["chg30d"],
        "vs200d": stats["vs200d"],
        "ma200": stats["ma200"],
        "note": stats["note"],
    }
    if stats.get("barDate"):
        ordered["barDate"] = stats["barDate"]
    for key, value in row.items():
        if key not in ordered:
            ordered[key] = value
    row.clear()
    row.update(ordered)


def apply_quotes(book, marks, now):
    spec = read_rules(book.get("rules"))
    rows = book.get("watchlist")
    if not isinstance(rows, list) or not rows:
        raise RefreshError("watchlist is missing")
    scored = []
    for row in rows:
        if not isinstance(row, dict):
            raise RefreshError("watchlist row is missing a symbol")
        symbol = row.get("symbol")
        name = row.get("name")
        if not isinstance(symbol, str) or not symbol or not isinstance(name, str):
            raise RefreshError("watchlist row is missing a symbol")
        if symbol not in SOURCE_BY_SYMBOL:
            raise RefreshError("no quote source for " + symbol)
        mark = marks.get(symbol)
        if not isinstance(mark, dict):
            raise RefreshError("missing quote for " + symbol)
        full = SOURCE_BY_SYMBOL[symbol][2]
        stats = metrics(mark, spec, full)
        place(row, stats)
        scored.append(stats)
    btc_index = next((index for index, row in enumerate(rows) if row["symbol"] == "BTC"), None)
    if btc_index is None:
        raise RefreshError("watchlist has no BTC")
    btc = scored[btc_index]
    btc_above = btc["price"] > btc["ma200"]
    eligible = []
    for row, stats in zip(rows, scored):
        if qualifies(stats, btc_above, spec) and row["symbol"] not in eligible:
            eligible.append(row["symbol"])
    book["status"] = status_sentence(btc, eligible, spec["days"])
    book["updatedAt"] = stamp(now)
    return book


def trailing(by_date, end):
    if end not in by_date:
        raise RefreshError(MISSING_CLOSE)
    closes = []
    day = end
    while day in by_date:
        closes.append(by_date[day])
        day -= timedelta(days=1)
    closes.reverse()
    return closes


def parse_yahoo(payload, now):
    result = ((payload.get("chart") or {}).get("result") or [None])[0] if isinstance(payload, dict) else None
    if not isinstance(result, dict):
        raise RefreshError("empty chart")
    meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
    if meta.get("currency") not in (None, "USD"):
        raise RefreshError("not USD")
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [None])[0]
    if not isinstance(quote, dict):
        raise RefreshError("empty chart")
    raw_closes = quote.get("close") or []
    raw_volumes = quote.get("volume") or []
    end = mark_day(now)
    now_utc = now.astimezone(timezone.utc)
    closes_by_day = {}
    volume_by_day = {}
    for index, raw_time in enumerate(timestamps):
        seconds = whole_number(raw_time)
        if seconds is None:
            continue
        start = midnight_date(seconds)
        if start is None:
            continue
        close_day = start + timedelta(days=1)
        if close_day > end:
            continue
        if datetime.fromtimestamp(seconds, timezone.utc) + timedelta(days=1) > now_utc:
            continue
        if index >= len(raw_closes):
            continue
        close = as_decimal(raw_closes[index])
        if close is None or close <= 0:
            continue
        closes_by_day[close_day] = close
        if index < len(raw_volumes):
            volume = as_decimal(raw_volumes[index])
            if volume is not None and volume >= 0:
                volume_by_day[close_day] = volume
    closes = trailing(closes_by_day, end)
    if end not in volume_by_day:
        raise RefreshError("missing volume")
    return {"closes": closes, "volume": volume_by_day[end], "barDate": end.isoformat()}


def parse_gecko(payload, now):
    if not isinstance(payload, dict):
        raise RefreshError("empty chart")
    raw_prices = payload.get("prices")
    raw_volumes = payload.get("total_volumes")
    if not isinstance(raw_prices, list) or not isinstance(raw_volumes, list):
        raise RefreshError("empty chart")
    end = mark_day(now)
    closes_by_day = {}
    volume_by_day = {}
    for point in raw_prices:
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            continue
        day = point_day(point[0])
        if day is None or day > end:
            continue
        price = as_decimal(point[1])
        if price is None or price <= 0:
            continue
        closes_by_day[day] = price
    for point in raw_volumes:
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            continue
        day = point_day(point[0])
        if day is None or day > end:
            continue
        volume = as_decimal(point[1])
        if volume is None or volume < 0:
            continue
        volume_by_day[day] = volume
    closes = trailing(closes_by_day, end)
    if end not in volume_by_day:
        raise RefreshError("missing volume")
    return {"closes": closes, "volume": volume_by_day[end], "barDate": end.isoformat()}


def yahoo_url_for_attempt(url, attempt):
    """Alternate query1 and query2. Other hosts stay as written."""
    if "finance.yahoo.com" not in url:
        return url
    host = "query1" if attempt % 2 == 0 else "query2"
    return _YAHOO_HOST.sub(host, url, count=1)


def retry_after_seconds(error):
    """Seconds from a Retry-After header, or None when the header is absent."""
    headers = getattr(error, "headers", None)
    if headers is None or not hasattr(headers, "get"):
        return None
    raw = headers.get("Retry-After")
    if raw is None or isinstance(raw, bool):
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return (when - datetime.now(timezone.utc)).total_seconds()


def backoff_seconds(retry_index, retry_after, rng=None):
    """Wait before the next try. A Retry-After header replaces the schedule."""
    if retry_after is not None:
        seconds = float(retry_after)
        if seconds < 0:
            seconds = 0.0
        if seconds > RETRY_AFTER_CAP:
            seconds = float(RETRY_AFTER_CAP)
        return seconds
    rng = rng or random
    slot = min(max(int(retry_index), 0), len(BACKOFF_SCHEDULE) - 1)
    return BACKOFF_SCHEDULE[slot] * rng.uniform(JITTER_LOW, JITTER_HIGH)


def _release(error):
    close = getattr(error, "close", None)
    if not close:
        return
    try:
        close()
    except Exception:
        return


def run_retries(operation, pause, attempts=ATTEMPTS, rng=None):
    """Call operation(attempt) until it returns or the budget is spent.

    One budget covers HTTP 429, 500, 502, 503, 504, timeouts, and a chart
    that parsed but is missing the 00:00 UTC close. pause(seconds) is the
    sleep, so tests can pass a fake. Other failures raise immediately.
    """
    if attempts < 1:
        raise RefreshError("quote source failed")
    for attempt in range(attempts):
        try:
            return operation(attempt)
        except urllib.error.HTTPError as error:
            _release(error)
            if error.code not in RETRYABLE_HTTP:
                raise RefreshError("quote source failed (HTTP " + str(error.code) + ")") from error
            label = "429" if error.code == 429 else "HTTP " + str(error.code)
            if attempt + 1 >= attempts:
                raise RefreshError(label + " after " + str(attempt + 1) + " tries") from error
            pause(backoff_seconds(attempt, retry_after_seconds(error), rng))
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            if attempt + 1 >= attempts:
                raise RefreshError("timeout after " + str(attempt + 1) + " tries") from error
            pause(backoff_seconds(attempt, None, rng))
        except RefreshError as error:
            if str(error) != MISSING_CLOSE:
                raise
            if attempt + 1 >= attempts:
                raise RefreshError("missing close after " + str(attempt + 1) + " tries") from error
            pause(backoff_seconds(attempt, None, rng))
    raise RefreshError("quote source failed")


def http_get(opener, url):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept": "application/json,text/plain;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with opener.open(request, timeout=30) as response:
        return response.read()


def read_url(opener, url, pause=time.sleep, attempts=ATTEMPTS, rng=None):
    def operation(attempt):
        return http_get(opener, yahoo_url_for_attempt(url, attempt))

    return run_retries(operation, pause, attempts=attempts, rng=rng)


def load_mark(opener, url, parse, now, pause, attempts, rng):
    def operation(attempt):
        body = http_get(opener, yahoo_url_for_attempt(url, attempt))
        try:
            payload = json.loads(body, parse_float=Decimal)
        except json.JSONDecodeError as error:
            raise RefreshError("quote source failed (bad JSON)") from error
        return parse(payload, now)

    return run_retries(operation, pause, attempts=attempts, rng=rng)


def public_error(error):
    import alpaca_data
    return alpaca_data.redact(str(error).splitlines()[0][:200])


def yahoo_attempts(symbol):
    """Yahoo tries before CoinGecko.

    The six coins with a CoinGecko id get a short budget. Eight tries only
    when Yahoo is the only source left for that symbol.
    """
    if symbol in YAHOO_GECKO:
        return QUICK_ATTEMPTS
    return ATTEMPTS


def apply_alpaca_closes(symbol, mark, closes, required=None):
    """Use Alpaca's completed closes with the fallback's volume.

    The comparison is the screen's window, not the fallback's full length.
    A coin that listed on Alpaca later can be shorter overall and still cover
    every close the 200-day reads. A series that is short of that window
    keeps the fallback so a gap cannot shrink the average. Alpaca's own
    volume is never the volume gate.
    """
    if required is None:
        required = REQUIRED_CLOSES
    if not closes:
        return mark
    fallback = mark["closes"]
    if len(closes) >= required or len(closes) >= len(fallback):
        kept = {"closes": closes, "volume": mark["volume"]}
        if mark.get("barDate"):
            kept["barDate"] = mark["barDate"]
        return kept
    print(
        symbol + " Alpaca close series is shorter than the fallback. Using fallback closes.",
        flush=True,
    )
    return mark


def _alpaca_closes(symbol):
    import alpaca_data

    if not alpaca_data.configured():
        return None
    if alpaca_data.crypto_missing(symbol):
        print(symbol + " Alpaca had no completed close. Trying the next source.", flush=True)
        return None
    return alpaca_data.cached_crypto_closes(symbol)


def fetch_symbol(symbol, now, opener, pause, rng):
    venue, market, _full = SOURCE_BY_SYMBOL[symbol]
    alpaca_closes = _alpaca_closes(symbol)
    if venue != "yahoo":
        url = GECKO.format(coin=urllib.parse.quote(market, safe=""))
        mark = load_mark(opener, url, parse_gecko, now, pause, ATTEMPTS, rng)
        return apply_alpaca_closes(symbol, mark, alpaca_closes)
    url = YAHOO.format(symbol=urllib.parse.quote(market, safe=""))
    try:
        mark = load_mark(opener, url, parse_yahoo, now, pause, yahoo_attempts(symbol), rng)
    except RefreshError as yahoo_error:
        coin = YAHOO_GECKO.get(symbol)
        if not coin:
            raise
        print(symbol + " Yahoo failed (" + public_error(yahoo_error) + "). Trying CoinGecko.", flush=True)
        gecko_url = GECKO.format(coin=urllib.parse.quote(coin, safe=""))
        try:
            mark = load_mark(opener, gecko_url, parse_gecko, now, pause, FALLBACK_ATTEMPTS, rng)
        except RefreshError as gecko_error:
            raise RefreshError(
                str(yahoo_error) + "; CoinGecko fallback failed (" + str(gecko_error) + ")"
            ) from gecko_error
        return apply_alpaca_closes(symbol, mark, alpaca_closes)
    return apply_alpaca_closes(symbol, mark, alpaca_closes)


def fetch_marks(symbols, now, opener=None, pause=time.sleep, rng=None):
    import alpaca_data

    opener = opener or urllib.request.build_opener()
    rng = rng or random
    alpaca_data.prefetch_crypto(symbols, now, opener, pause, rng)
    marks = {}
    for index, symbol in enumerate(symbols):
        if index:
            pause(SYMBOL_PAUSE)
        print("Fetching " + symbol + ".", flush=True)
        marks[symbol] = fetch_symbol(symbol, now, opener, pause, rng)
    return marks


def literal(value):
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    if isinstance(value, (int, Decimal)):
        return plain_number(value)
    if isinstance(value, float):
        return plain_number(Decimal(str(value)))
    raise RefreshError("bad number")


def one_line(value):
    if not isinstance(value, dict):
        return literal(value) if not isinstance(value, (dict, list)) else render_value(value, 0)
    parts = []
    for key, item in value.items():
        rendered = render_value(item, 0) if isinstance(item, (dict, list)) else literal(item)
        parts.append(json.dumps(key, ensure_ascii=False) + ": " + rendered)
    return "{" + ", ".join(parts) + "}"


def render_value(value, level):
    indent = "  " * level
    if isinstance(value, dict):
        if not value:
            return "{}"
        lines = ["{"]
        items = list(value.items())
        for index, (key, item) in enumerate(items):
            comma = "," if index + 1 < len(items) else ""
            if key == "watchlist" and isinstance(item, list):
                rendered = render_watchlist(item, level + 1)
            else:
                rendered = render_value(item, level + 1)
            lines.append(indent + "  " + json.dumps(key, ensure_ascii=False) + ": " + rendered + comma)
        lines.append(indent + "}")
        return "\n".join(lines)
    if isinstance(value, list):
        if not value:
            return "[]"
        lines = ["["]
        for index, item in enumerate(value):
            comma = "," if index + 1 < len(value) else ""
            lines.append(indent + "  " + render_value(item, level + 1) + comma)
        lines.append(indent + "]")
        return "\n".join(lines)
    return literal(value)


def render_watchlist(rows, level):
    indent = "  " * level
    if not rows:
        return "[]"
    lines = ["["]
    for index, row in enumerate(rows):
        comma = "," if index + 1 < len(rows) else ""
        lines.append(indent + "  " + one_line(row) + comma)
    lines.append(indent + "]")
    return "\n".join(lines)


def render(book):
    return render_value(book, 0) + "\n"


def atomic_write(path, text):
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def confirm_buy(position):
    """Record one filled paper spot buy.

    A watchlist row, an eligibility line, and an expired or unfilled order are
    not buys. This does not size a trade or change a gate.
    """
    if not isinstance(position, dict) or position.get("filled") is False:
        return False
    status = str(position.get("status") or "").strip().lower()
    if status in {"expired", "canceled", "cancelled", "rejected", "unfilled", "working", "pending", "open", "placed", "skipped"}:
        return False
    if status and status not in {"filled", "buy", "bought"}:
        return False
    qty = position.get("qty", position.get("shares"))
    filled_at = position.get("at") or position.get("filledAt")
    if position.get("entry") is None or position.get("stop") is None or qty is None or not filled_at:
        return False
    if not isinstance(position.get("symbol"), str):
        return False
    import buys_feed
    try:
        return buys_feed.record_buy(
            "crypto",
            position["symbol"],
            "buy",
            qty,
            position["entry"],
            position["stop"],
            position.get("target"),
            filled_at,
            status=status or "filled",
        )
    except buys_feed.FeedError:
        print("Buy feed skipped a crypto position that is not a fill.")
        return False


def refresh_path(path, now, fetch):
    path = Path(path)
    original = path.read_text(encoding="utf-8")
    book = json.loads(original, parse_float=Decimal)
    rows = book.get("watchlist") if isinstance(book, dict) else None
    if not isinstance(rows, list):
        raise RefreshError("watchlist is missing")
    symbols = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("symbol"), str):
            raise RefreshError("watchlist row is missing a symbol")
        if row["symbol"] not in symbols:
            symbols.append(row["symbol"])
    marks = fetch(symbols, now)
    import data_freshness

    try:
        data_freshness.gate_crypto_marks(marks, symbols, now)
    except data_freshness.FreshnessError as error:
        raise RefreshError(str(error)) from error
    apply_quotes(book, marks, now)
    try:
        data_freshness.gate_crypto_book(book, now)
    except data_freshness.FreshnessError as error:
        raise RefreshError(str(error)) from error
    book.pop("stale", None)
    book.pop("staleReason", None)
    book.pop("staleAt", None)
    sleeve = book.get("sleeve") if isinstance(book.get("sleeve"), dict) else {}
    for position in sleeve.get("positions") or []:
        confirm_buy(position)
    text = render(book)
    if text == original:
        print("Crypto watchlist unchanged.")
        return 0
    atomic_write(path, text)
    print(book["status"])
    print("Updated " + ", ".join(symbols) + ".")
    return 0


def main(argv=None, *, opener=None, pause=None, rng=None):
    parser = argparse.ArgumentParser(description="Refresh the paper crypto watchlist from the 00:00 UTC close.")
    parser.add_argument("--file", default=str(DEFAULT_PATH))
    parser.add_argument("--now", default="", help="ISO datetime with a timezone. Defaults to now.")
    args = parser.parse_args(argv)
    now = parse_now(args.now) if args.now else datetime.now(timezone.utc)

    def fetch(symbols, moment):
        return fetch_marks(symbols, moment, opener=opener, pause=pause or time.sleep, rng=rng)

    try:
        code = refresh_path(Path(args.file), now, fetch)
    except (OSError, json.JSONDecodeError, RefreshError, ArithmeticError) as error:
        reason = public_error(error)
        print("Crypto refresh failed (" + reason + "). File not written.")
        import data_freshness

        data_freshness.mark_stale(Path(args.file), reason, dumps=lambda document: render(document))
        code = 1
    try:
        import config_drift

        config_drift.report_drift()
    except Exception as drift_error:
        print("CONFIG_DRIFT check failed (" + str(drift_error).splitlines()[0][:120] + "). Gates were not changed.")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
