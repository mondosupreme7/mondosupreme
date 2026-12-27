#!/usr/bin/env python3
"""Settle stocks/paper/ledger.json from regular-session daily OHLC.

Paper / simulated book only. This does not place live orders, does not talk to
a brokerage, and is not financial advice. Quotes stay Yahoo-first, from the
same public Yahoo Finance daily chart the screener and the quote refresh
already use:

    https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1y&interval=1d&includePrePost=false

No key. includePrePost=false keeps the regular session. Prices are rounded
half-up to cents before any comparison.

When Yahoo is missing, stale, or fails OHLC validation, settlement reads
Alpaca SIP daily bars from https://data.alpaca.markets as a fallback. A
missing latest Yahoo session is filled the same way: Alpaca SIP first, then
the existing Yahoo 1-minute aggregate. The settlement log records `yahoo` or
`alpaca_sip_fallback` per symbol. Market-data keys only. The paper trading
host is not called and no order is sent. If Alpaca also fails, the run holds,
marks the ledger stale, and does not exit a position on a bad price.
A session stays due until every in-play order and position has settled
it. Settlement is tracked by order id and position id, so one record
cannot skip another. A good record is applied once per session. A later
good settle clears that symbol's stale flag. Book-level stale stays set
while any symbol is stale.

Sessions
    America/New_York. A session is a weekday that is not an NYSE full-day
    closure. Weekends are not sessions. A US federal holiday is still a
    session when the NYSE is open: Veterans Day 2026-11-11 is a session, and
    so is Columbus Day. Early closes (1:00 p.m.) are sessions; the daily bar
    is still the regular-session OHLC.
    The published NYSE calendar for 2026-2028 is the source for closures and
    for 1:00 p.m. early closes. Those early closes are the Friday after
    Thanksgiving, July 3 when that weekday is not itself closed, and
    December 24 when that weekday is not itself closed. July 2 is a full
    session in 2026 and 2027. December 24, 2027 is the Christmas closure.
    When January 1 falls on Saturday, NYSE does not close the Friday before
    (the published 2028 rule). Other fixed holidays move to Friday when they
    fall on Saturday and to Monday when they fall on Sunday.
    A session is settleable only at or after 16:30 America/New_York on that
    date. A regular cash session ends at 16:00 and an early close ends at
    13:00; 16:30 leaves room for the daily bar on either day.
    Holidays are skipped and do not count toward a fill window or a time stop.
    If Yahoo is missing, stale, or fails validation, Alpaca SIP daily bars are
    tried for that symbol. If both sources fail, or a symbol that must be
    settled has no usable OHLC on a session being settled, the run stops and
    does not write the ledger. Usable OHLC means open, high, low, and close
    are present and positive, the high is at least the open, close, and low,
    and the low is at most the open and the close. A failed quote holds every
    open position; it never exits on a bad price.

Orders
    Existing working buy limits, plus an explicit next-open (market-on-open)
    buy. This does not create orders and does not change the recorded share
    count, limit, stop, target, or reserved cash on the original record. Any
    other working order fails the run without writing. A next-open buy fills
    at that session's open; the per-side cost is a separate cash debit, the
    same accounting the buy-limit path already uses. Buy-limit fills stay
    min(open, limit) when the low touches the limit.
    The original order record stays. A fill, an expiry, or a cancel appends a
    later record with the same id. Settlement itself does not cancel. A
    canceled latest record is terminal: it is not filled, and its reserved
    cash is released.
    Do not fill before firstEligibleSession. Do not fill on the signal close.
    A working limit is not a fill.
    Fill when that session's low is at or below the limit. The fill price is
    min(open, limit). On the last day of the fill window a touch still fills.
    fillWindowTradingDays is counted in NYSE sessions from firstEligibleSession
    inclusive (the order's value, else the book rules, else 5). If the order
    is still unfilled on that session, it expires. Reserved cash is released.
    Status is expired. That is not a fill.

Exits (open longs)
    Stop when low is at or below the stop. The exit price is min(open, stop).
    A gap down through the stop exits at the open.
    Otherwise target when high reaches the target. The exit price is
    max(open, target). A gap through the target exits at the open.
    If stop and target are both hit on the same bar, the stop wins.
    Fill bar, when the open is above the limit: the position is not on at the
    open, because the limit filled later on the way down. The stop still
    applies if the low reaches it, at min(open, stop), which is the stop.
    The session high is not a target on that bar; the high can print before
    the fill. The target fills only if the close is at or above it, and the
    exit price is the target, not the open.
    Time stop: timeStopTradingDaysAfterFill sessions, counted from the fill
    session inclusive (else the book's timeStopTradingDays, else 8). If the
    position is still open on that session after the stop and target checks,
    exit at that session's close. The reason is a time stop, not a stop and
    not a target.

Marks and accounting
    Append one mark for each settled session, after that session's fills,
    exits, and expiries. Timestamps are five minutes after that session's
    cash close: 16:05 on a regular session and 13:05 on a 1:00 p.m. early
    close, America/New_York, with that date's EST or EDT offset.
    A flat book is still marked. When no order is working and no position is
    open, each later completed session gets a cash mark. Nothing is in play,
    so no quote is fetched. The run starts at the session after the last
    mark, so it does not rewrite an earlier session and does not open an order.
    An open long is marked at the session close. Unrealized P&L is
    (mark - entry) * shares. Cash falls by shares * fill price on a fill and
    rises by shares * exit price on an exit. Reserved cash is the recorded
    reservedCash of orders whose latest record is still working. Available
    cash is cash minus reserved cash. Market value is shares * mark for open
    longs. Equity is cash plus market value. Open risk is the recorded
    riskUsdAtLimit of working orders, plus max(0, entry - stop) * shares for
    open longs. Versus start is equity minus starting cash. Goal progress is
    equity / goalEquity.
    An optional top-level goal object (stretch dates, baseline, and target) is
    kept as stored once it has a start date. A goalHistory array, when
    present, is kept as stored too. Settlement does not use either to size an
    order or to relax a gate.
    A goal with status pending and no start date stays pending until the
    book's first filled official entry. That fill stamps startDate (the fill
    session), startEquity and baselineEquity (equity at the fill), and a
    targetDate 20 NYSE sessions later. A later fill does not move the clock.
    On a fill, the position records bookPctAtEntry: the fill notional divided
    by equity just before that fill. On a close, the closed trade keeps that
    percent when it was recorded, and always records exitAt, realized P&L,
    equityAfter (the book balance after the exit), and a one-line reason.
    Older records that lack the newer fields still settle.
    New paper orders are sized by size_paper_order. From the book's
    sizingEffectiveFrom date, the risk percent is the fixed fraction on the
    ledger (riskPerTradePct, with min and max equal unless the book says
    otherwise). Share count is floor(that percent of equity / (entry - stop)),
    then the lesser of that count, the shares available cash can buy, and the
    shares that would use 100% of the book. Cash only. There is no margin.
    A session before sizingEffectiveFrom reads the prior percent fields, so
    a replay does not resize trades already on the ledger. Settlement does
    not resize an order that is already on the ledger.
    Costs (measurement only). From COST_EFFECTIVE_FROM (rules.costEffectiveFrom
    overrides it), a fill and an exit each pay a per-side cost. S&P 500 names
    keep rules.slippagePerSidePct (default 0.05) percent of that leg's
    notional, the same 0.05% per side the day-trade book applies as slippage.
    Names known to be outside the S&P 500 use the frozen small-cap formula
    cost_side = max(0.10%, 1.5 x h + impact). Unknown membership does not take
    the large-cap path. A small-cap fill whose estimator inputs are short of
    the PREREG minimum is held, not charged the 0.10% floor. The cost is a separate cash debit in
    whole cents, round half up, so a $6 stock is not rounded to a zero cost.
    Stress A (1.5 x cost_side) and Stress B (2.0 x cost_side) are recorded
    beside the base cost. Equity uses the base cost only.
    entryPrice, stop, target, the exit price and every gate stay the raw
    prices. Sizing is not changed. The fill cost is stamped on the position
    (entryCostUsd, costPerSidePct) so its exit pays the same rate. If notional
    plus the fill cost is more than cash, the fill is trimmed by the fewest
    shares that fit. The filled slice is recorded with filledQty and
    remainingQty, and the remainder stays working on a later record with the
    same id. costTrimmedFromShares records the share count before the trim.
    cash never goes negative. The closed trade keeps grossPnlUsd, costUsd and
    a net realizedPnlUsd. A session before costEffectiveFrom pays no cost, so a
    replay of an older session matches the recorded ledger. The cash check
    still runs on that earlier session: an order is fundable when cash covers
    the notional. After the cost start date, cash must cover notional plus
    cost. An unfundable touch does not fill. A fill that would push cash
    below min(0, session-start cash) is refused. Exits, marks, expiries, and
    stale flags still write even when cash is already negative.
    Events, the original order records, and closed trades are append-only.
    Balances are the current snapshot. An open position's mark is current
    state; each session's mark event is the history. A closed position leaves
    the live list and is kept as a closed trade plus an exit event.
    A session that already has a mark event is not filled, exited, expired,
    or marked again. The ledger file is replaced only after every session in
    the run has been applied. A failed quote leaves the file untouched.
"""

from __future__ import annotations

import argparse
import copy
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zoneinfo import ZoneInfo

import spread_cost
import swing_fill_price

EASTERN = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LEDGER = ROOT / "stocks" / "paper" / "ledger.json"
CHART = (
    "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    "?range=1y&interval=1d&includePrePost=false"
)
UA = "MondosupremeStocks/1.0 (+https://mondosupreme.com/stocks/)"
REGULAR_CLOSE_MINUTES = 16 * 60
EARLY_CLOSE_MINUTES = 13 * 60
MARK_LAG_MINUTES = 5
CLOSE_MINUTES = 16 * 60 + 30
TERMINAL = {"filled", "partial", "canceled", "cancelled", "expired", "rejected", "closed"}
CENT = Decimal("0.01")
PENNY = Decimal("1")
# 0.05% per side, the cost the day-trade book applies as slippage. Percent units.
DEFAULT_COST_PER_SIDE_PCT = Decimal("0.05")
COST_EFFECTIVE_FROM = date(2026, 12, 14)
SOURCE_YAHOO = "yahoo"
SOURCE_ALPACA_SIP = "alpaca_sip_fallback"
SIP_LOOKBACK_DAYS = 420
LAST_SOURCES = {}
_SETTLE_NOW = None
_SETTLE_DUE = None
_SP500_MEMBERS = None
_SETTLE_PATH_ACTIVE = False
NEXT_OPEN_TYPES = {"next-open", "next_open", "market-on-open", "market_on_open", "moo"}


class SettlementError(RuntimeError):
    """A quote or a book problem that must leave the ledger file untouched."""


def eastern_now():
    return datetime.now(EASTERN)


def as_eastern(moment):
    if moment.tzinfo is None:
        raise SettlementError("clock time must include a timezone")
    return moment.astimezone(EASTERN)


def parse_now(text):
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as error:
        raise SettlementError("clock time is not an ISO datetime") from error
    return as_eastern(moment)


def parse_day(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError as error:
        raise SettlementError("bad session date") from error


def session_stamp(day):
    minutes = cash_close_minutes(day) + MARK_LAG_MINUTES
    hour, minute = divmod(minutes, 60)
    moment = datetime(day.year, day.month, day.day, hour, minute, tzinfo=EASTERN)
    return moment.isoformat(timespec="seconds")


def chart_session_date(moment):
    """Eastern calendar date of a Yahoo daily bar, matching the screener."""
    return datetime.fromtimestamp(int(moment), EASTERN).date()


def to_cents(value):
    try:
        quantized = Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
    except (ArithmeticError, ValueError) as error:
        raise SettlementError("bad price") from error
    return int(quantized * 100)


def from_cents(cents):
    negative = int(cents) < 0
    whole, frac = divmod(abs(int(cents)), 100)
    number = whole if frac == 0 else whole + frac / 100
    return -number if negative else number


def shares_of(record):
    try:
        count = Decimal(str(record["shares"]))
    except (KeyError, ArithmeticError, ValueError) as error:
        raise SettlementError("shares are missing") from error
    if count <= 0:
        raise SettlementError("shares must be positive")
    return count


def cash_for(shares, price_cents):
    return int((shares * Decimal(int(price_cents))).quantize(PENNY, rounding=ROUND_HALF_UP))


def set_sp500_members(members):
    """Membership used by this settlement run. None means unknown."""
    global _SP500_MEMBERS
    _SP500_MEMBERS = members


def is_next_open_order(order):
    return str((order or {}).get("orderType") or "").lower() in NEXT_OPEN_TYPES


def order_reference_cents(order, fallback=None):
    """Price used to reserve cash when a next-open order has no limit."""
    if not isinstance(order, dict):
        raise SettlementError("working order missing a reserve price")
    for key in ("limitPrice", "referencePrice", "entryPrice", "stop"):
        if order.get(key) not in (None, ""):
            return to_cents(order[key])
    if fallback is not None:
        return int(fallback)
    raise SettlementError("working order missing limitPrice")


def cost_rate(book, day):
    """Per-side cost as a fraction for a fill on this session. 0 before the effective date."""
    rules = book.get("rules") if isinstance(book, dict) and isinstance(book.get("rules"), dict) else {}
    start = COST_EFFECTIVE_FROM
    raw = rules.get("costEffectiveFrom")
    if raw:
        try:
            start = date.fromisoformat(str(raw)[:10])
        except ValueError:
            pass
    if day < start:
        return Decimal(0)
    pct = rules.get("slippagePerSidePct", DEFAULT_COST_PER_SIDE_PCT)
    try:
        pct = Decimal(str(pct))
    except (ArithmeticError, ValueError):
        pct = DEFAULT_COST_PER_SIDE_PCT
    if isinstance(rules.get("slippagePerSidePct"), bool) or pct < 0:
        pct = DEFAULT_COST_PER_SIDE_PCT
    return pct / Decimal(100)


def cost_for_record(book, record, day, bars, price_cents, shares):
    """Base per-side rate and the fill-record cost fields.

    Confirmed S&P 500 membership keeps cost_rate. A confirmed non-member uses
    the frozen small-cap formula. Unknown membership returns rate None so a
    new entry is held. A missing small-cap estimate also returns None for an
    entry. Stress figures are returned beside the base rate.
    """
    base = cost_rate(book, day)
    info = {
        "costSide": float(base) if base else 0.0,
        "h": None,
        "costPath": "large-cap",
        "stressCostSideA": None,
        "stressCostSideB": None,
    }
    if not base:
        return Decimal(0), info
    members = _SP500_MEMBERS if _SETTLE_PATH_ACTIVE else None
    status = spread_cost.membership_status(record, book, members)
    if status == "unknown":
        info.update({"costSide": None, "costPath": "unknown"})
        return None, info
    if status == "member":
        stress_a, stress_b = spread_cost.stress_figures(float(base))
        info["stressCostSideA"] = stress_a
        info["stressCostSideB"] = stress_b
        return base, info
    series = (bars or {}).get((record or {}).get("symbol")) or {}
    try:
        order_usd = float(shares) * (int(price_cents) / 100.0)
    except (TypeError, ValueError):
        order_usd = 0.0
    estimate = spread_cost.estimate_from_prior_bars(series, day, order_usd)
    if estimate.get("cost_side") is None:
        info.update({
            "costSide": None,
            "h": estimate.get("h"),
            "costPath": "small-cap",
            "stressCostSideA": None,
            "stressCostSideB": None,
        })
        return None, info
    rate = Decimal(str(estimate["cost_side"]))
    info.update({
        "costSide": float(rate),
        "h": estimate["h"],
        "costPath": "small-cap",
        "stressCostSideA": estimate["stressA"],
        "stressCostSideB": estimate["stressB"],
    })
    return rate, info


def conservative_exit_cost(book, position, day, bars, price_cents, shares):
    """Exit cost that never holds the exit.

    Uses the 2x stress cost_side when the model can be computed, otherwise
    the last valid cost_side times 2, otherwise 1.00% per side.
    """
    rate, info = cost_for_record(book, position, day, bars, price_cents, shares)
    if rate is not None and info.get("costPath") != "unknown":
        # A complete model still exits at the base cost. Conservative fallbacks
        # apply only when that model cannot be computed.
        return rate, info, False, None
    last = position.get("cost_side")
    if last is None:
        last = position.get("costSide")
    try:
        last = float(last)
    except (TypeError, ValueError):
        last = None
    if last is not None and last > 0:
        estimated = Decimal(str(last * 2))
        reason = "model inputs missing; last valid cost_side x 2"
    else:
        estimated = Decimal(str(spread_cost.EXIT_FALLBACK_COST))
        reason = "model inputs missing; fallback 1.00% per side"
    stress_a, stress_b = spread_cost.stress_figures(float(estimated))
    info = {
        "costSide": float(estimated),
        "h": position.get("h"),
        "costPath": position.get("costPath") or "small-cap",
        "stressCostSideA": stress_a,
        "stressCostSideB": stress_b,
        "costEstimated": True,
        "costEstimateReason": reason,
    }
    return estimated, info, True, reason


def stamp_cost_fields(target, info, notional_cents):
    """Record base cost_side, h, and the two stress figures. Equity ignores stress."""
    if not isinstance(target, dict) or not info or not info.get("costSide"):
        return
    target["cost_side"] = info["costSide"]
    target["costSide"] = info["costSide"]
    target["h"] = info.get("h")
    target["costPath"] = info.get("costPath")
    if info.get("stressCostSideA") is not None:
        target["stressCostSideA"] = info["stressCostSideA"]
        target["stressCostSideB"] = info["stressCostSideB"]
        target["stressCostUsdA"] = from_cents(
            leg_cost_cents(notional_cents, Decimal(str(info["stressCostSideA"])))
        )
        target["stressCostUsdB"] = from_cents(
            leg_cost_cents(notional_cents, Decimal(str(info["stressCostSideB"])))
        )


def leg_cost_cents(notional_cents, rate):
    """Cost of one leg in whole cents, round half up."""
    if not rate:
        return 0
    return int((Decimal(int(notional_cents)) * rate).quantize(PENNY, rounding=ROUND_HALF_UP))


def fit_shares_to_cash(shares, price_cents, rate, cash_cents):
    """Most shares up to `shares` whose notional plus fill cost fits in cash.

    The cash check always runs. Before the cost start date the rate is 0, so
    the order is fundable when cash covers the notional. After that date,
    cash must cover notional plus cost. Costs cannot make cash negative.
    """
    count = int(shares) if Decimal(shares) == Decimal(shares).to_integral_value() else shares
    if not isinstance(count, int):
        needed = cash_for(count, price_cents) + leg_cost_cents(cash_for(count, price_cents), rate)
        return count if needed <= cash_cents else 0
    while count > 0 and cash_for(count, price_cents) + leg_cost_cents(cash_for(count, price_cents), rate) > cash_cents:
        count -= 1
    return count


def require_fill_cash(cash_after, session_start_cash):
    """Refuse a fill that would push cash below min(0, session-start cash).

    A ledger that is already negative may stay negative. Exits, marks,
    expiries, and stale flags are not fills and do not use this check.
    """
    floor = min(0, int(session_start_cash))
    if int(cash_after) < floor:
        raise SettlementError(
            "settlement refused a fill that would push cash below "
            + str(floor)
            + " cents"
        )


def fmt_money(cents):
    negative = int(cents) < 0
    whole, frac = divmod(abs(int(cents)), 100)
    return ("-$" if negative else "$") + f"{whole:,}.{frac:02d}"


def fmt_price(cents):
    whole, frac = divmod(abs(int(cents)), 100)
    sign = "-" if int(cents) < 0 else ""
    return sign + f"{whole}.{frac:02d}"


def json_number(value):
    text = f"{value:.2f}"
    number = Decimal(text)
    if number == number.to_integral_value():
        return int(number)
    return float(text)


def fmt_pct(numerator, denominator):
    if denominator == 0:
        raise SettlementError("cannot divide by a zero price")
    value = (Decimal(int(numerator)) / Decimal(int(denominator)) * Decimal(100)).quantize(CENT, rounding=ROUND_HALF_UP)
    return json_number(value), f"{value:.2f}%"


def positive_int(source, key):
    if not isinstance(source, dict) or key not in source:
        return None
    value = source[key]
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value > 0:
        return value
    if isinstance(value, float) and value > 0 and value == int(value):
        return int(value)
    return None


def rule_int(order, book, order_key, rules_key, default):
    found = positive_int(order, order_key)
    if found is not None:
        return found
    found = positive_int(book.get("rules") if isinstance(book.get("rules"), dict) else {}, rules_key)
    if found is not None:
        return found
    return default


def nth_weekday(year, month, weekday, n):
    first = date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + timedelta(days=offset + 7 * (n - 1))


def last_weekday(year, month, weekday):
    if month == 12:
        probe = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        probe = date(year, month + 1, 1) - timedelta(days=1)
    return probe - timedelta(days=(probe.weekday() - weekday) % 7)


def easter_sunday(year):
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    month = (h + ell - 7 * m + 114) // 31
    day = ((h + ell - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def observed_fixed(year, month, day):
    raw = date(year, month, day)
    if raw.weekday() == 5:
        return raw - timedelta(days=1)
    if raw.weekday() == 6:
        return raw + timedelta(days=1)
    return raw


def nyse_closures(year):
    """Full-day NYSE closures. Early closes stay sessions."""
    closed = set()
    new_year = date(year, 1, 1)
    # The published 2028 calendar does not observe New Year's when January 1
    # is a Saturday. Christmas and the other fixed holidays still move.
    if new_year.weekday() != 5:
        closed.add(observed_fixed(year, 1, 1))
    closed.add(nth_weekday(year, 1, 0, 3))
    closed.add(nth_weekday(year, 2, 0, 3))
    closed.add(easter_sunday(year) - timedelta(days=2))
    closed.add(last_weekday(year, 5, 0))
    closed.add(observed_fixed(year, 6, 19))
    closed.add(observed_fixed(year, 7, 4))
    closed.add(nth_weekday(year, 9, 0, 1))
    closed.add(nth_weekday(year, 11, 3, 4))
    closed.add(observed_fixed(year, 12, 25))
    return closed


def nyse_early_closes(year):
    """1:00 p.m. Eastern early closes. These days stay sessions.

    The published NYSE calendar for 2026-2028 names 2026-11-27, 2026-12-24,
    2027-11-26, 2028-07-03, and 2028-11-24. July 2 is a regular session in
    2026 and 2027, because the Independence Day closures are 2026-07-03 and
    2027-07-05. December 24, 2027 is a full closure, not an early close.
    """
    closed = nyse_closures(year)
    friday_after_thanksgiving = nth_weekday(year, 11, 3, 4) + timedelta(days=1)
    candidates = (
        friday_after_thanksgiving,
        date(year, 7, 3),
        date(year, 12, 24),
    )
    return {day for day in candidates if day.weekday() < 5 and day not in closed}


def cash_close_minutes(day):
    if day in nyse_early_closes(day.year):
        return EARLY_CLOSE_MINUTES
    return REGULAR_CLOSE_MINUTES


def is_nyse_session(day):
    return day.weekday() < 5 and day not in nyse_closures(day.year)


def next_nyse_session(day):
    probe = day + timedelta(days=1)
    for _ in range(14):
        if is_nyse_session(probe):
            return probe
        probe += timedelta(days=1)
    return None


def previous_nyse_session(day):
    probe = day - timedelta(days=1)
    for _ in range(14):
        if is_nyse_session(probe):
            return probe
        probe -= timedelta(days=1)
    return None


def on_or_after_session(day):
    if is_nyse_session(day):
        return day
    return next_nyse_session(day)


def session_dates(start, end):
    if end < start:
        return []
    days = []
    probe = start
    while probe <= end:
        if is_nyse_session(probe):
            days.append(probe)
        probe += timedelta(days=1)
    return days


def session_count(start, end):
    return len(session_dates(start, end))


STRETCH_SESSIONS = 20


def goal_is_pending(goal):
    """A stretch with no start and no deadline. A dated goal is already running."""
    if not isinstance(goal, dict):
        return False
    if goal.get("startDate") or goal.get("targetDate"):
        return False
    return str(goal.get("status") or "") == "pending" or goal.get("target") is not None


def stretch_deadline(start, count=STRETCH_SESSIONS):
    """The session `count` NYSE sessions after start. The start day is not a step."""
    day = start
    for _ in range(count):
        nxt = next_nyse_session(day)
        if nxt is None:
            raise SettlementError("could not count stretch sessions")
        day = nxt
    return day


def maybe_start_stretch(book, day, stamp, equity_cents):
    """Stamp a pending stretch from the first fill. Later fills leave it alone."""
    goal = book.get("goal")
    if not goal_is_pending(goal):
        return False
    if book.get("closedTrades"):
        return False
    deadline = stretch_deadline(day)
    equity = from_cents(equity_cents)
    target = goal.get("target")
    if not isinstance(target, (int, float)) or isinstance(target, bool):
        target = 1000000
    goal["status"] = "active"
    goal["startDate"] = day.isoformat()
    goal["startEquity"] = equity
    goal["baselineEquity"] = equity
    goal["target"] = target
    goal["targetDate"] = deadline.isoformat()
    goal["note"] = (
        "Paper only. The clock started at the first filled official entry on "
        + day.isoformat()
        + ". Baseline is the equity at that fill ("
        + fmt_money(equity_cents)
        + "). The deadline is "
        + str(STRETCH_SESSIONS)
        + " NYSE sessions later, "
        + deadline.isoformat()
        + ". Do not loosen swing gates to chase this."
    )
    append_event(book, {
        "at": stamp,
        "session": day.isoformat(),
        "type": "stretch_goal_started",
        "startDate": goal["startDate"],
        "startEquity": equity,
        "baselineEquity": equity,
        "target": target,
        "targetDate": goal["targetDate"],
        "detail": (
            "Stretch clock started at the first filled official entry on "
            + day.isoformat()
            + ". Equity at the fill "
            + fmt_money(equity_cents)
            + ". Deadline "
            + deadline.isoformat()
            + ", "
            + str(STRETCH_SESSIONS)
            + " NYSE sessions later. This is not a daily mark."
        ),
    })
    return True


def stretch_sessions(goal):
    """NYSE sessions after the baseline date through the target date.

    The baseline close is the starting mark, not a compounding step. The
    target date counts when it is itself a session. Dec 18, 2026 is that
    session for a target of Dec 18; Dec 19 is a Saturday and is not a step.
    """
    if not isinstance(goal, dict):
        raise SettlementError("stretch goal is missing")
    start = parse_day(goal.get("startDate")) + timedelta(days=1)
    end = parse_day(goal.get("targetDate"))
    return session_dates(start, end)


def last_closed_session(now):
    moment = as_eastern(now)
    day = moment.date()
    minutes = moment.hour * 60 + moment.minute
    if is_nyse_session(day) and minutes >= CLOSE_MINUTES:
        return day
    return previous_nyse_session(day)


def is_working(order):
    if not isinstance(order, dict):
        return False
    if order.get("fillPrice") is not None or order.get("filledAt") or order.get("filled") is True:
        return False
    status = str(order.get("status") or "working").lower()
    return status not in TERMINAL


def latest_orders(book):
    latest = {}
    for order in book.get("workingOrders") or []:
        if isinstance(order, dict) and order.get("id"):
            latest[order["id"]] = order
    return list(latest.values())


def is_effectively_working(latest, last_marked_session):
    """True while the latest record is working, or a cancel is still pending.

    A canceled order stays working until its cancelSession has been settled.
    last_marked_session is that settled session, or None when nothing is marked.
    """
    if is_working(latest):
        return True
    if not isinstance(latest, dict):
        return False
    status = str(latest.get("status") or "").lower()
    if status not in {"canceled", "cancelled"} or not latest.get("cancelSession"):
        return False
    if last_marked_session is None:
        return True
    marked = last_marked_session
    if not isinstance(marked, date):
        marked = parse_day(marked)
    return marked < parse_day(latest["cancelSession"])


def working_orders(book, marked=None):
    if marked is None:
        marked = last_marked(book)
    return [
        order for order in latest_orders(book)
        if is_effectively_working(order, marked)
    ]


def slot_count(book):
    """Open positions and working orders, counting a partial and its remainder as one slot."""
    ids = set()
    count = 0
    for position in (book or {}).get("openPositions") or []:
        if not isinstance(position, dict):
            continue
        order_id = position.get("id")
        if order_id:
            if order_id in ids:
                continue
            ids.add(order_id)
        count += 1
    for order in working_orders(book or {}):
        order_id = order.get("id")
        if order_id and order_id in ids:
            continue
        if order_id:
            ids.add(order_id)
        count += 1
    for order in (book or {}).get("workingOrders") or []:
        if isinstance(order, dict) and not order.get("id") and is_working(order):
            count += 1
    return count


def require_buy_limit(order):
    side = str(order.get("side") or "").lower()
    style = str(order.get("orderType") or "").lower()
    if side not in {"buy", "long"} or style != "limit":
        raise SettlementError("only working buy limits are settled")
    for key in ("limitPrice", "stop", "target", "shares", "firstEligibleSession", "id", "symbol"):
        if order.get(key) is None or order.get(key) == "":
            raise SettlementError("working order missing " + key)


def require_working_buy(order):
    """Working buy limit, or an explicit next-open buy. Other types still fail."""
    if is_next_open_order(order):
        side = str(order.get("side") or "").lower()
        if side not in {"buy", "long"}:
            raise SettlementError("only working buy limits are settled")
        for key in ("stop", "target", "shares", "firstEligibleSession", "id", "symbol"):
            if order.get(key) is None or order.get(key) == "":
                raise SettlementError("working order missing " + key)
        return
    require_buy_limit(order)


def require_long(position):
    side = str(position.get("side") or "long").lower()
    if side not in {"buy", "long"}:
        raise SettlementError("only open longs are settled")
    for key in ("id", "symbol", "shares", "entryPrice", "stop", "target"):
        if position.get(key) is None or position.get(key) == "":
            raise SettlementError("open position missing " + key)


def symbols_in_play(book):
    symbols = []
    for order in working_orders(book):
        symbol = order.get("symbol")
        if symbol and symbol not in symbols:
            symbols.append(symbol)
    for position in book.get("openPositions") or []:
        if isinstance(position, dict) and position.get("symbol") and position["symbol"] not in symbols:
            symbols.append(position["symbol"])
    return symbols


def order_record_key(order):
    return "order:" + str(order.get("id") or "")


def position_record_key(position):
    return "position:" + str(position.get("id") or "")


def records_for_session(book, day):
    """Order and position records that must settle before the book-wide mark."""
    keys = []
    for order in orders_for_session(book, day):
        if day < parse_day(order["firstEligibleSession"]):
            continue
        keys.append(order_record_key(order))
    for position in book.get("openPositions") or []:
        if isinstance(position, dict):
            keys.append(position_record_key(position))
    return keys


def record_settled_session(book, record_key, day):
    rows = ((book or {}).get("settledRecordSessions") or {}).get(record_key) or []
    return day.isoformat() in rows


def mark_record_settled_session(book, record_key, day):
    mapping = book.setdefault("settledRecordSessions", {})
    rows = mapping.setdefault(record_key, [])
    token = day.isoformat()
    if token not in rows:
        rows.append(token)


def session_records_complete(book, day):
    return all(record_settled_session(book, key, day) for key in records_for_session(book, day))


SETTLED_RECORD_KEEP_DAYS = 30


def marked_sessions(book):
    found = set()
    for event in book.get("events") or []:
        if isinstance(event, dict) and event.get("type") == "mark" and event.get("session"):
            found.add(str(event["session"]))
    return found


def prune_settled_record_sessions(book, session_day):
    """Drop old per-record session marks that the book-wide mark already covers.

    A session still due, including an old unmarked session, is kept so replay
    can skip records that already settled. Recent marked sessions stay too.
    """
    mapping = book.get("settledRecordSessions")
    if not isinstance(mapping, dict):
        return book
    marked = marked_sessions(book)
    cutoff = session_day - timedelta(days=SETTLED_RECORD_KEEP_DAYS)
    kept = {}
    for key, rows in mapping.items():
        if not isinstance(rows, list):
            continue
        kept_rows = []
        for token in rows:
            text = str(token)
            try:
                day = parse_day(text)
            except (SettlementError, ValueError, TypeError):
                kept_rows.append(text)
                continue
            if text in marked and day < cutoff and already_marked(book, day):
                continue
            kept_rows.append(text)
        if kept_rows:
            kept[key] = kept_rows
    if kept:
        book["settledRecordSessions"] = kept
    else:
        book.pop("settledRecordSessions", None)
    return book


def _symbol_records(book, symbol):
    for position in book.get("openPositions") or []:
        if isinstance(position, dict) and position.get("symbol") == symbol:
            yield position
    for order in book.get("workingOrders") or []:
        if isinstance(order, dict) and order.get("symbol") == symbol:
            yield order


def mark_symbols_stale(book, symbols, reason):
    text = str(reason)[:240]
    for symbol in symbols or []:
        for record in _symbol_records(book, symbol):
            record["stale"] = True
            record["staleReason"] = text
    return book


def clear_symbol_stale(book, symbol):
    for record in _symbol_records(book, symbol):
        record.pop("stale", None)
        record.pop("staleReason", None)
        record.pop("staleAt", None)
    return book


def book_has_stale_symbol(book):
    for position in book.get("openPositions") or []:
        if isinstance(position, dict) and position.get("stale") is True:
            return True
    for order in working_orders(book):
        if order.get("stale") is True:
            return True
    return False


def clear_settled_stale(book, symbols):
    import data_freshness

    for symbol in symbols or []:
        clear_symbol_stale(book, symbol)
    if book_has_stale_symbol(book):
        book["stale"] = True
        return book
    return data_freshness.clear_stale_fields(book)


def earliest_activity(book):
    days = []
    for order in working_orders(book):
        require_working_buy(order)
        days.append(parse_day(order["firstEligibleSession"]))
    for position in book.get("openPositions") or []:
        if not isinstance(position, dict):
            continue
        require_long(position)
        raw = position.get("filledOn") or position.get("entryAt")
        if not raw:
            raise SettlementError("open position missing a fill session")
        days.append(parse_day(raw))
    if not days:
        return None
    return min(days)


def last_marked(book):
    found = None
    for event in book.get("events") or []:
        if not isinstance(event, dict) or event.get("type") != "mark" or not event.get("session"):
            continue
        day = parse_day(event["session"])
        if found is None or day > found:
            found = day
    return found


def sessions_due(book, now):
    """Completed sessions that still need a mark.

    A working order or an open position starts the clock at its first
    eligible session or its fill session. After that order is no longer
    working and the position is gone, the flat book still gets a mark for
    each later completed session. A session that already has a mark is not
    due again, so a catch-up does not double a mark or reopen an order.
    """
    through = last_closed_session(now)
    if through is None:
        return []
    marked = last_marked(book)
    start = earliest_activity(book)
    if start is None:
        if marked is None:
            return []
        start = next_nyse_session(marked)
    else:
        start = on_or_after_session(start)
        if start is not None and marked is not None:
            nxt = next_nyse_session(marked)
            if nxt is None:
                return []
            if nxt > start:
                start = nxt
    if start is None or start > through:
        return []
    return session_dates(start, through)


def already_marked(book, day):
    """True only when the book-wide session mark exists.

    A mixed run does not write that mark, so the session stays due and
    unsettled records are replayed. Per-record settlement is tracked in
    settledRecordSessions so a good order or position is not applied twice.
    """
    token = day.isoformat()
    for event in book.get("events") or []:
        if isinstance(event, dict) and event.get("type") == "mark" and event.get("session") == token:
            return True
    return False


def normalize_bar(raw, symbol, day):
    label = symbol + " on " + day.isoformat()
    if not isinstance(raw, dict):
        raise SettlementError("no usable bar for " + label)
    try:
        opened = to_cents(raw["open"])
        high = to_cents(raw["high"])
        low = to_cents(raw["low"])
        close = to_cents(raw["close"])
    except (KeyError, SettlementError) as error:
        raise SettlementError("no usable bar for " + label) from error
    if min(opened, high, low, close) <= 0 or high < max(opened, close, low) or low > min(opened, close):
        raise SettlementError("no usable bar for " + label)
    return {"open": opened, "high": high, "low": low, "close": close}


def require_bar(bars, symbol, day):
    found = bars.get(symbol) if isinstance(bars, dict) else None
    raw = found.get(day.isoformat()) if isinstance(found, dict) else None
    if raw is None:
        raise SettlementError("no usable bar for " + symbol + " on " + day.isoformat())
    return normalize_bar(raw, symbol, day)


def cash_on_hand(book):
    balances = book.get("balances") if isinstance(book.get("balances"), dict) else {}
    if "cash" in balances:
        return to_cents(balances["cash"])
    account = book.get("account") if isinstance(book.get("account"), dict) else {}
    return to_cents(account.get("startingCash", 1000))


def goal_cents(book):
    account = book.get("account") if isinstance(book.get("account"), dict) else {}
    return to_cents(account.get("goalEquity", 1000000))


def start_cents(book):
    account = book.get("account") if isinstance(book.get("account"), dict) else {}
    return to_cents(account.get("startingCash", 1000))


def append_event(book, event):
    book.setdefault("events", []).append(event)


def share_count(record):
    count = shares_of(record)
    if count == count.to_integral_value():
        return int(count)
    return float(count)


def exit_fill(bar, stop, target, from_above):
    """Stop wins when both prices are touched. See the module rules."""
    return swing_fill_price.exit_fill(bar, stop, target, from_above)


def position_from_fill(order, price, day, stamp, hold_days):
    position = {
        "id": order["id"],
        "symbol": order["symbol"],
        "name": order.get("name") or order["symbol"],
        "side": "long",
        "shares": share_count(order),
        "entryAt": stamp,
        "entryPrice": from_cents(price),
        "filledOn": day.isoformat(),
        "stop": order["stop"],
        "target": order["target"],
        "timeStopTradingDaysAfterFill": hold_days,
        "mark": from_cents(price),
        "markedAt": stamp,
        "unrealizedPnlUsd": 0,
        "unrealizedPnlPct": 0,
    }
    if order.get("riskPctAtLimit") is not None:
        position["riskPctAtLimit"] = order["riskPctAtLimit"]
    if order.get("riskUsdAtLimit") is not None:
        position["riskUsdAtLimit"] = order["riskUsdAtLimit"]
    return position


def apply_fill(book, order, bar, day, stamp, price, rate=Decimal(0), cost_info=None):
    record = copy.deepcopy(order)
    record["status"] = "filled"
    record["at"] = stamp
    record["filledAt"] = stamp
    record["filledOn"] = day.isoformat()
    record["fillPrice"] = from_cents(price)
    record["note"] = (
        "Filled on " + day.isoformat() + " at " + fmt_price(price)
        + ". Paper fill. The earlier working record stays on the log."
    )
    book.setdefault("workingOrders", []).append(record)
    hold_days = rule_int(order, book, "timeStopTradingDaysAfterFill", "timeStopTradingDays", 8)
    position = position_from_fill(order, price, day, stamp, hold_days)
    shares = share_count(order)
    entry_cost = leg_cost_cents(cash_for(shares_of(order), price), rate)
    notional = cash_for(shares_of(order), price)
    if rate:
        position["costPerSidePct"] = float(rate * 100)
        position["entryCostUsd"] = from_cents(entry_cost)
        record["entryCostUsd"] = from_cents(entry_cost)
        stamp_cost_fields(position, cost_info, notional)
        stamp_cost_fields(record, cost_info, notional)
    book.setdefault("openPositions", []).append(position)
    position = merge_open_fill(book, position)
    if is_next_open_order(order):
        fill_detail = (
            "Filled next-open buy "
            + str(shares)
            + " shares of "
            + order["symbol"]
            + " at "
            + fmt_price(price)
            + ". Session open "
            + fmt_price(bar["open"])
            + ", high "
            + fmt_price(bar["high"])
            + ", low "
            + fmt_price(bar["low"])
            + ", close "
            + fmt_price(bar["close"])
            + ". The fill is the session open plus the per-side cost, paid in cash."
            + (" Entry cost " + fmt_money(entry_cost) + " (" + f"{float(rate * 100):g}" + "% per side), paid in cash." if rate else "")
            + " Paper fill only."
        )
    else:
        fill_detail = (
            "Filled buy limit "
            + str(shares)
            + " shares of "
            + order["symbol"]
            + " at "
            + fmt_price(price)
            + ". Session open "
            + fmt_price(bar["open"])
            + ", high "
            + fmt_price(bar["high"])
            + ", low "
            + fmt_price(bar["low"])
            + ", close "
            + fmt_price(bar["close"])
            + ". The low was at or below the "
            + fmt_price(to_cents(order["limitPrice"]))
            + " limit, so the fill is the lesser of the open and the limit."
            + (" Entry cost " + fmt_money(entry_cost) + " (" + f"{float(rate * 100):g}" + "% per side), paid in cash." if rate else "")
            + " Paper fill only."
        )
    event = {
        "at": stamp,
        "session": day.isoformat(),
        "type": "fill",
        "symbol": order["symbol"],
        "orderId": order["id"],
        "price": from_cents(price),
        "shares": shares,
        "detail": fill_detail,
    }
    if rate:
        stamp_cost_fields(event, cost_info, notional)
        if cost_info and cost_info.get("stressCostUsdA") is None:
            event["stressCostUsdA"] = from_cents(leg_cost_cents(notional, Decimal(str(cost_info.get("stressCostSideA") or 0))))
            event["stressCostUsdB"] = from_cents(leg_cost_cents(notional, Decimal(str(cost_info.get("stressCostSideB") or 0))))
    append_event(book, event)
    publish_fill(order, price, stamp, shares)
    merge_open_fill(book, position)
    return cash_for(shares_of(order), price), position


def merge_open_fill(book, position):
    """Add a later fill of the same order into the open position, if it is still open."""
    positions = book.get("openPositions") or []
    prior = None
    for item in positions:
        if item is not position and item.get("id") == position.get("id"):
            prior = item
            break
    if prior is None:
        return position
    old_shares = shares_of(prior)
    add_shares = shares_of(position)
    total = old_shares + add_shares
    old_notional = cash_for(old_shares, to_cents(prior["entryPrice"]))
    add_notional = cash_for(add_shares, to_cents(position["entryPrice"]))
    prior["shares"] = share_count({"shares": total})
    prior["entryPrice"] = from_cents(int((Decimal(old_notional + add_notional) / Decimal(str(total))).quantize(PENNY, rounding=ROUND_HALF_UP)))
    if position.get("entryCostUsd") is not None or prior.get("entryCostUsd") is not None:
        prior["entryCostUsd"] = round(float(prior.get("entryCostUsd") or 0) + float(position.get("entryCostUsd") or 0), 2)
    book["openPositions"] = [item for item in positions if item is not position]
    return prior


def apply_partial_fill(book, order, bar, day, stamp, price, rate, filled, remaining, cost_info=None):
    """Fill `filled` shares and leave `remaining` working on a later record."""
    slice_order = dict(order, shares=filled, filledQty=filled + int(order.get("filledQty") or 0), remainingQty=remaining)
    if order.get("shares") is not None:
        slice_order["costTrimmedFromShares"] = share_count(order)
    spent, position = apply_fill(book, slice_order, bar, day, stamp, price, rate, cost_info)
    filled_record = book["workingOrders"][-1]
    filled_record["status"] = "partial"
    filled_record["filledQty"] = slice_order["filledQty"]
    filled_record["remainingQty"] = remaining
    filled_record["note"] = (
        "Partial fill on " + day.isoformat() + " at " + fmt_price(price)
        + ". " + str(remaining) + " shares stay working. The earlier record stays on the log."
    )
    remainder = copy.deepcopy(order)
    remainder["status"] = "working"
    remainder["shares"] = remaining
    remainder["filledQty"] = slice_order["filledQty"]
    remainder["remainingQty"] = remaining
    original_shares = int(order.get("originalShares") or order.get("shares") or 0)
    original_reserved = order.get("originalReservedCash", order.get("reservedCash"))
    remainder["originalShares"] = original_shares
    if original_reserved is not None:
        remainder["originalReservedCash"] = original_reserved
    reserved = cash_for(remaining, order_reference_cents(order, price))
    if original_reserved is not None:
        reserved = min(reserved, to_cents(original_reserved))
    remainder["reservedCash"] = from_cents(reserved)
    distance = order_reference_cents(order, price) - to_cents(order["stop"])
    remainder["riskUsdAtLimit"] = from_cents(cash_for(remaining, max(0, distance)))
    remainder["at"] = stamp
    remainder["note"] = (
        str(remaining) + " shares remain working after a partial fill on " + day.isoformat() + "."
    )
    for key in ("fillPrice", "filledAt", "filledOn", "filled", "entryCostUsd"):
        remainder.pop(key, None)
    book["workingOrders"].append(remainder)
    return spent, position


def publish_fill(order, price, stamp, shares):
    """A confirmed swing entry. Expiry never reaches this."""
    import buys_feed
    buys_feed.record_buy(
        "swing",
        order["symbol"],
        "long",
        shares,
        from_cents(price),
        order["stop"],
        order.get("target"),
        stamp,
        status="filled",
    )


def settle_latest(book, order_id):
    for order in latest_orders(book):
        if order.get("id") == order_id:
            return order
    raise SettlementError("missing order " + str(order_id))


def cancel_remainder_after_exit(book, position, day, stamp):
    """Cancel a still-working remainder when its filled slice exits."""
    latest = None
    for order in latest_orders(book):
        if order.get("id") == position.get("id"):
            latest = order
            break
    if latest is None or not is_working(latest):
        return
    if not latest.get("remainingQty") and not latest.get("filledQty"):
        return
    record = copy.deepcopy(latest)
    record["status"] = "canceled"
    record["at"] = stamp
    record["canceledAt"] = stamp
    record["cancelReason"] = "partial slice exited"
    record["cancelSession"] = day.isoformat()
    record["note"] = "Canceled on " + day.isoformat() + ". Partial slice exited. Not a fill."
    book.setdefault("workingOrders", []).append(record)
    append_event(book, {
        "at": stamp,
        "session": day.isoformat(),
        "type": "cancel",
        "symbol": record.get("symbol"),
        "orderId": record.get("id"),
        "detail": "Canceled remainder after the partial slice exited. Not a fill.",
    })


def apply_expiry(book, order, day, stamp, window):
    record = copy.deepcopy(order)
    record["status"] = "expired"
    record["at"] = stamp
    record["expiredOn"] = day.isoformat()
    record["note"] = "Expired unfilled on " + day.isoformat() + ". Not a fill."
    record["reason"] = "Expired unfilled. Not a fill."
    book.setdefault("workingOrders", []).append(record)
    shares = share_count(order)
    if is_next_open_order(order):
        detail = (
            "Expired unfilled next-open buy "
            + str(shares)
            + " shares of "
            + order["symbol"]
            + ". The "
            + str(window)
            + "-session fill window ended "
            + day.isoformat()
            + ". Not a fill."
        )
    else:
        detail = (
            "Expired unfilled buy limit "
            + str(shares)
            + " shares of "
            + order["symbol"]
            + " at "
            + fmt_price(to_cents(order["limitPrice"]))
            + ". The "
            + str(window)
            + "-session fill window ended "
            + day.isoformat()
            + ". Not a fill."
        )
    append_event(book, {
        "at": stamp,
        "session": day.isoformat(),
        "type": "expiry",
        "symbol": order["symbol"],
        "orderId": order["id"],
        "shares": shares,
        "detail": detail,
    })


class CancelError(SettlementError):
    """The order cannot be canceled. The ledger stays as it was."""


OPEN_MINUTES = 9 * 60 + 30


def cancel_session_for(moment):
    """Trading session a cancel applies to.

    A weekend or holiday maps to the next trading session. On a trading day,
    a cancel at or after the 09:30 ET open maps to the next session, because
    a daily bar cannot say whether the limit was touched before the cancel.
    A pre-open cancel applies that same session. Early-close days still open
    at 09:30, so a cancel after that open rolls the same way.
    """
    moment = as_eastern(moment)
    day = moment.date()
    minutes = moment.hour * 60 + moment.minute
    if is_nyse_session(day) and minutes < OPEN_MINUTES:
        return day
    nxt = next_nyse_session(day)
    if nxt is None:
        raise CancelError("no trading session for cancel")
    return nxt


def require_settled_for_cancel(book, now):
    """Cancel only after the last completed session before now is marked."""
    closed = last_closed_session(now)
    if closed is None:
        return
    marked = last_marked(book)
    if marked is None or marked < closed:
        raise CancelError("settle first")


def working_record_for(book, order_id):
    found = None
    for order in book.get("workingOrders") or []:
        if isinstance(order, dict) and order.get("id") == order_id and is_working(order):
            found = order
    return found


def orders_for_session(book, day):
    """Orders settlement may fill or expire on this session.

    A cancel is honored only on cancelSession and later. An earlier session
    that has not settled yet still sees the working record.
    """
    found = []
    marked = last_marked(book)
    for latest in latest_orders(book):
        if is_working(latest):
            found.append(latest)
            continue
        if not is_effectively_working(latest, marked):
            continue
        if day >= parse_day(latest["cancelSession"]):
            continue
        working = working_record_for(book, latest.get("id"))
        if working is not None:
            found.append(working)
    return found


def cancel_working_order(book, order_id, reason, now=None, require_settled=True):
    """Append a canceled copy of the latest working record.

    Refuses when the id is unknown or the latest record is not working.
    Also refuses with settle first unless the ledger is settled through the
    last completed trading session before now. The earlier record stays.
    Reserved cash and open risk are recomputed from the latest records.
    This does not create an order.
    """
    reason = str(reason or "").strip()
    if not reason:
        raise CancelError("cancel reason is required")
    order_id = str(order_id or "").strip()
    if not order_id:
        raise CancelError("unknown order id")
    latest = None
    for order in latest_orders(book):
        if order.get("id") == order_id:
            latest = order
            break
    if latest is None:
        raise CancelError("unknown order id " + order_id)
    if not is_working(latest):
        status = str(latest.get("status") or "working")
        raise CancelError("order " + order_id + " is not working (" + status + ")")
    moment = as_eastern(now) if now is not None else eastern_now()
    if require_settled:
        require_settled_for_cancel(book, moment)
    stamp = moment.isoformat(timespec="seconds")
    session = cancel_session_for(moment).isoformat()
    record = copy.deepcopy(latest)
    record["status"] = "canceled"
    record["at"] = stamp
    record["canceledAt"] = stamp
    record["cancelReason"] = reason
    record["cancelSession"] = session
    record["note"] = "Canceled on " + session + ". Not a fill."
    book.setdefault("workingOrders", []).append(record)
    cash = cash_on_hand(book)
    reserved = reserved_cents(book)
    balances = book.setdefault("balances", {})
    balances["cashReserved"] = from_cents(reserved)
    balances["cashAvailable"] = from_cents(cash - reserved)
    balances["openRiskUsd"] = from_cents(risk_cents(book))
    append_event(book, {
        "at": stamp,
        "session": session,
        "type": "cancel",
        "symbol": record.get("symbol"),
        "orderId": order_id,
        "detail": (
            "Canceled buy limit "
            + str(record.get("symbol") or order_id)
            + ". "
            + reason
            + " Not a fill. Reserved cash stays held until cancelSession settles."
        ),
    })
    return record


SCORE_FLOOR = Decimal("36")
SCORE_CEILING = Decimal("100")


def _pct_decimal(value, default):
    if isinstance(value, bool) or value is None:
        return default
    try:
        number = Decimal(str(value))
    except (ArithmeticError, ValueError):
        return default
    if number <= 0:
        return default
    return number


def _stored_rules():
    """Rules object on the swing ledger. The risk percent is read from here."""
    try:
        book = json.loads(DEFAULT_LEDGER.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    rules = book.get("rules")
    return rules if isinstance(rules, dict) else {}


def _session_day(session):
    if session is None:
        return None
    if isinstance(session, datetime):
        return session.date()
    if isinstance(session, date):
        return session
    return date.fromisoformat(str(session)[:10])


def _before_sizing(rules, session):
    """True when this session still uses the prior risk fields."""
    day = _session_day(session)
    if day is None or not isinstance(rules, dict):
        return False
    raw = rules.get("sizingEffectiveFrom")
    if not raw:
        return False
    try:
        return day < date.fromisoformat(str(raw)[:10])
    except ValueError:
        return False


def paper_risk_band(rules=None, session=None):
    """Minimum and maximum risk percent for a new paper order.

    The percent is read from the ledger rules. From sizingEffectiveFrom, that
    is minRiskPerTradePct / maxRiskPerTradePct (or riskPerTradePct when the
    minimum is absent). An earlier session reads the prior fields. A missing
    percent is 0, so the order sizes to no shares instead of a hardcoded band.
    """
    if not isinstance(rules, dict):
        rules = _stored_rules()
    if _before_sizing(rules, session):
        minimum = _pct_decimal(rules.get("priorMinRiskPerTradePct"), None)
        if minimum is None:
            minimum = _pct_decimal(rules.get("priorRiskPerTradePct"), None)
        maximum = _pct_decimal(rules.get("priorMaxRiskPerTradePct"), None)
    else:
        minimum = _pct_decimal(rules.get("minRiskPerTradePct"), None)
        if minimum is None:
            minimum = _pct_decimal(rules.get("riskPerTradePct"), None)
        maximum = _pct_decimal(rules.get("maxRiskPerTradePct"), None)
    if minimum is None:
        minimum = Decimal(0)
    if maximum is None:
        maximum = minimum
    if maximum < minimum:
        maximum = minimum
    if minimum > 100:
        minimum = Decimal(100)
    if maximum > 100:
        maximum = Decimal(100)
    return minimum, maximum


def swing_strength(score):
    """0 at the existing swing-score floor of 36, 1 at 100. A missing score is 0."""
    if score is None or isinstance(score, bool):
        return Decimal(0)
    try:
        value = Decimal(str(score))
    except (ArithmeticError, ValueError):
        return Decimal(0)
    if value <= SCORE_FLOOR:
        return Decimal(0)
    if value >= SCORE_CEILING:
        return Decimal(1)
    return (value - SCORE_FLOOR) / (SCORE_CEILING - SCORE_FLOOR)


def size_paper_order(equity, cash_available, entry, stop, strength=0, min_pct=None, max_pct=None, rules=None, session=None, adv_dollar=None, require_adv=False):
    """Share count for a new paper order. Does not write the ledger.

    Risk dollars are equity times the percent on the ledger rules. When the
    minimum and maximum are equal, strength does not change the size. Shares
    are floor(risk dollars / (entry - stop)). Available cash and 100% of
    equity then cap the count. Cash above equity cannot lever the book.
    Pass session to use the prior percent on dates before sizingEffectiveFrom.
    When require_adv is set, a missing, zero, or non-finite ADV blocks the
    order, and a usable ADV caps shares at 1% of ADV divided by the entry
    price. Large-cap sizing leaves require_adv unset, so a missing ADV does
    not change that path.
    """
    stored_min, stored_max = paper_risk_band(rules, session)
    minimum = stored_min if min_pct is None else _pct_decimal(min_pct, stored_min)
    maximum = stored_max if max_pct is None else _pct_decimal(max_pct, stored_max)
    if maximum < minimum:
        maximum = minimum
    if minimum > 100:
        minimum = Decimal(100)
    if maximum > 100:
        maximum = Decimal(100)
    try:
        weight = Decimal(str(0 if isinstance(strength, bool) else strength))
    except (ArithmeticError, ValueError, TypeError):
        weight = Decimal(0)
    if weight < 0:
        weight = Decimal(0)
    if weight > 1:
        weight = Decimal(1)
    target = (minimum + (maximum - minimum) * weight).quantize(CENT, rounding=ROUND_HALF_UP)
    entry_cents = to_cents(entry)
    stop_cents = to_cents(stop)
    equity_cents = to_cents(equity)
    cash_cents = to_cents(0 if cash_available is None else cash_available)
    distance = entry_cents - stop_cents
    empty = {
        "shares": 0,
        "riskTargetPct": json_number(target),
        "riskPct": 0,
        "riskUsd": 0,
        "bookPct": 0,
        "notional": 0,
        "cappedByCash": False,
        "cappedByBook": False,
        "cappedByAdv": False,
        "blockedByAdv": False,
    }
    if entry_cents <= 0 or distance <= 0 or equity_cents <= 0:
        empty["reason"] = "No shares. The entry has to be above the stop, and the book has to have equity."
        return empty
    risk_budget = int((Decimal(equity_cents) * target / Decimal(100)).quantize(PENNY, rounding=ROUND_HALF_UP))
    raw_shares = risk_budget // distance if distance else 0
    cash_shares = cash_cents // entry_cents if cash_cents > 0 else 0
    book_shares = equity_cents // entry_cents
    shares = raw_shares
    capped_cash = shares > cash_shares
    if capped_cash:
        shares = cash_shares
    capped_book = shares >= book_shares and raw_shares >= book_shares and book_shares > 0
    if shares > book_shares:
        shares = book_shares
    capped_adv = False
    blocked_adv = False
    if require_adv:
        if not spread_cost.adv_is_usable(adv_dollar):
            shares = 0
            blocked_adv = True
        else:
            adv_cap = spread_cost.adv_share_cap(adv_dollar, entry)
            if adv_cap is None:
                shares = 0
                blocked_adv = True
            elif shares > adv_cap:
                shares = adv_cap
                capped_adv = True
    if shares < 0:
        shares = 0
    risk_cents = shares * distance
    notional = shares * entry_cents
    result = {
        "shares": shares,
        "riskTargetPct": json_number(target),
        "riskPct": book_percent(risk_cents, equity_cents) if shares else 0,
        "riskUsd": from_cents(risk_cents),
        "bookPct": book_percent(notional, equity_cents) if shares else 0,
        "notional": from_cents(notional),
        "cappedByCash": capped_cash,
        "cappedByBook": capped_book,
        "cappedByAdv": capped_adv,
        "blockedByAdv": blocked_adv,
    }
    result["reason"] = size_reason(result)
    return result


def size_reason(sized):
    """One line for a newly sized paper order."""
    if not sized.get("shares"):
        if sized.get("blockedByAdv"):
            return "No shares. The 20-day median dollar volume is missing, so the order is blocked."
        if sized.get("cappedByCash"):
            return "No shares. One share would cost more than the available cash. Cash only, no leverage."
        return "No shares. The risk budget does not buy one share at this stop distance."
    text = (
        "Paper size. Target risk "
        + _plain_pct(sized.get("riskTargetPct"))
        + " of equity, "
        + str(sized["shares"])
        + " shares, "
        + _plain_pct(sized.get("riskPct"))
        + " actually at risk, "
        + _plain_pct(sized.get("bookPct"))
        + " of the book."
    )
    if sized.get("cappedByBook"):
        text += " Capped at 100% of the book. No margin."
    elif sized.get("cappedByCash"):
        text += " Capped by available cash."
    elif sized.get("cappedByAdv"):
        text += " Capped at 1% of 20-day median dollar volume."
    return text


def _plain_pct(value):
    try:
        number = Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
    except (ArithmeticError, ValueError, TypeError):
        return "0.00%"
    return f"{number:.2f}%"


def book_percent(notional_cents, equity_cents):
    """Fill notional as a percent of equity, half-up to a hundredth of a percent."""
    percent, _text = fmt_pct(notional_cents, equity_cents)
    return percent


def exit_reason_line(reason, from_above):
    """One line for the public log. The longer bar note stays on the event."""
    if reason == "stop":
        return "Stop. The session low was at or below the stop."
    if reason == "target" and from_above:
        return "Target. The close reached the target after the limit filled below the open."
    if reason == "target":
        return "Target. The session high reached the target."
    if reason == "time":
        return "Time stop. Still open when the time stop came due, so the exit is the close."
    return "Closed."


def record_exit(book, position, day, stamp, reason, price, bar, from_above, cash, exit_rate=None, cost_info=None):
    entry = to_cents(position["entryPrice"])
    shares = shares_of(position)
    gross_proceeds = cash_for(shares, price)
    # Costs: the rate stamped at fill pays again on the way out. No stamp, no cost.
    # A small-cap exit may pass a rate recomputed at that day's prior close.
    if exit_rate is not None:
        rate = Decimal(str(exit_rate))
    else:
        try:
            rate = Decimal(str(position.get("costPerSidePct") or 0)) / Decimal(100)
        except (ArithmeticError, ValueError):
            rate = Decimal(0)
    exit_cost = leg_cost_cents(gross_proceeds, rate)
    entry_cost = to_cents(position.get("entryCostUsd") or 0)
    proceeds = gross_proceeds - exit_cost
    gross = gross_proceeds - cash_for(shares, entry)
    realized = gross - entry_cost - exit_cost
    percent, _percent_text = fmt_pct(realized, cash_for(shares, entry) + entry_cost)
    book["openPositions"] = [item for item in book.get("openPositions") or [] if item is not position]
    cash += proceeds
    equity = cash + market_cents(book)
    if reason == "stop":
        why = "Stop exit"
        how = "the low was at or below the stop, so the exit is the lesser of the open and the stop"
    elif reason == "target":
        why = "Target exit"
        if from_above:
            how = "the limit filled below the open and the close reached the target, so the exit is the target"
        else:
            how = "the high reached the target, so the exit is the greater of the open and the target"
    else:
        why = "Time stop"
        how = "the position was still open after its time stop, so the exit is the session close, not a stop and not a target"
    trade = {
        "id": position["id"],
        "symbol": position["symbol"],
        "side": "long",
        "shares": share_count(position),
        "entryAt": position.get("entryAt"),
        "entryPrice": position["entryPrice"],
        "stop": position.get("stop"),
        "target": position.get("target"),
        "exitAt": stamp,
        "exitPrice": from_cents(price),
        "exitReason": reason,
        "realizedPnlUsd": from_cents(realized),
        "realizedPnlPct": percent,
        "cashAfter": from_cents(cash),
        "equityAfter": from_cents(equity),
        "reason": exit_reason_line(reason, from_above),
    }
    if rate:
        trade["grossPnlUsd"] = from_cents(gross)
        trade["costUsd"] = from_cents(entry_cost + exit_cost)
        trade["costPerSidePct"] = float(rate * 100)
        stamp_cost_fields(trade, cost_info, gross_proceeds)
        if position.get("cost_side") is not None:
            trade["entryCostSide"] = position.get("cost_side")
        if position.get("h") is not None:
            trade["entryH"] = position.get("h")
    if position.get("bookPctAtEntry") is not None:
        trade["bookPctAtEntry"] = position["bookPctAtEntry"]
    if position.get("riskPctAtLimit") is not None:
        trade["riskPctAtLimit"] = position["riskPctAtLimit"]
    if position.get("riskUsdAtLimit") is not None:
        trade["riskUsdAtLimit"] = position["riskUsdAtLimit"]
    book.setdefault("closedTrades", []).append(trade)
    append_event(book, {
        "at": stamp,
        "session": day.isoformat(),
        "type": "exit",
        "symbol": trade["symbol"],
        "orderId": trade["id"],
        "exitReason": reason,
        "price": trade["exitPrice"],
        "shares": trade["shares"],
        "detail": (
            why
            + " for "
            + str(trade["shares"])
            + " shares of "
            + trade["symbol"]
            + " at "
            + fmt_price(price)
            + ". Session open "
            + fmt_price(bar["open"])
            + ", high "
            + fmt_price(bar["high"])
            + ", low "
            + fmt_price(bar["low"])
            + ", close "
            + fmt_price(bar["close"])
            + "; "
            + how
            + "."
            + (" Exit cost " + fmt_money(exit_cost) + " (" + f"{float(rate * 100):g}" + "% per side), taken from proceeds." if rate else "")
            + " Paper exit only."
        ),
    })
    if rate:
        stamp_cost_fields(book["events"][-1], cost_info, gross_proceeds)
    return cash


def mark_position(position, close, stamp):
    entry = to_cents(position["entryPrice"])
    shares = shares_of(position)
    entry_cost = to_cents(position.get("entryCostUsd") or 0)
    change = cash_for(shares, close) - cash_for(shares, entry) - entry_cost
    percent, _text = fmt_pct(change, cash_for(shares, entry) + entry_cost)
    position["mark"] = from_cents(close)
    position["markedAt"] = stamp
    position["unrealizedPnlUsd"] = from_cents(change)
    position["unrealizedPnlPct"] = percent


def reserved_cents(book, marked=None):
    total = 0
    for order in working_orders(book, marked):
        if order.get("reservedCash") is not None:
            total += to_cents(order["reservedCash"])
        else:
            total += cash_for(shares_of(order), order_reference_cents(order))
    return total


def risk_cents(book, marked=None):
    total = 0
    for order in working_orders(book, marked):
        if order.get("riskUsdAtLimit") is not None:
            total += to_cents(order["riskUsdAtLimit"])
        else:
            distance = order_reference_cents(order) - to_cents(order["stop"])
            total += cash_for(shares_of(order), max(0, distance))
    for position in book.get("openPositions") or []:
        distance = to_cents(position["entryPrice"]) - to_cents(position["stop"])
        total += cash_for(shares_of(position), max(0, distance))
    return total


def market_cents(book):
    total = 0
    for position in book.get("openPositions") or []:
        total += cash_for(shares_of(position), to_cents(position["mark"]))
    return total


def write_balances(book, cash, stamp, day, write_mark=True):
    balances = book.setdefault("balances", {})
    # The mark for this session is written below. Count it as settled so a
    # cancel whose cancelSession is today releases on this mark.
    marked = day if write_mark else last_marked(book)
    reserved = reserved_cents(book, marked)
    market = market_cents(book)
    equity = cash + market
    start = start_cents(book)
    goal = goal_cents(book)
    progress, progress_text = fmt_pct(equity, goal)
    balances["cash"] = from_cents(cash)
    balances["cashReserved"] = from_cents(reserved)
    balances["cashAvailable"] = from_cents(cash - reserved)
    balances["marketValue"] = from_cents(market)
    balances["equity"] = from_cents(equity)
    balances["openRiskUsd"] = from_cents(risk_cents(book, marked))
    balances["versusStartUsd"] = from_cents(equity - start)
    balances["goalProgressPct"] = progress
    if not write_mark:
        return
    balances["asOf"] = stamp
    balances["markSource"] = "Yahoo Finance public daily chart, regular session"
    marks = []
    for position in book.get("openPositions") or []:
        marks.append(position["symbol"] + " " + fmt_price(to_cents(position["mark"])))
    detail = (
        "Marked "
        + day.isoformat()
        + ". Equity "
        + fmt_money(equity)
        + ", cash "
        + fmt_money(cash)
        + ", reserved "
        + fmt_money(reserved)
        + ", available "
        + fmt_money(cash - reserved)
        + ", market value "
        + fmt_money(market)
        + ", open risk "
        + fmt_money(risk_cents(book, marked))
        + ". Versus start "
        + fmt_money(equity - start)
        + ". Goal progress "
        + progress_text
        + "."
    )
    if marks:
        detail += " Marks " + ", ".join(marks) + "."
    append_event(book, {
        "at": stamp,
        "session": day.isoformat(),
        "type": "mark",
        "detail": detail,
    })


def hold_days_for(position, book):
    found = positive_int(position, "timeStopTradingDaysAfterFill")
    if found is not None:
        return found
    return rule_int(position, book, "timeStopTradingDaysAfterFill", "timeStopTradingDays", 8)


def open_position_for(book, order_id):
    for position in book.get("openPositions") or []:
        if isinstance(position, dict) and position.get("id") == order_id:
            return position
    return None


def position_exits_on_bar(position, book, bar, day):
    """True when an already-held slice exits on this bar.

    Shares already held do not use the fill-bar close-only target rule.
    """
    reason, _price = exit_fill(
        bar, to_cents(position["stop"]), to_cents(position["target"]), False
    )
    if reason:
        return True
    filled_on = parse_day(position.get("filledOn") or position.get("entryAt"))
    return session_count(filled_on, day) >= hold_days_for(position, book)


def apply_session(book, day, bars):
    if already_marked(book, day):
        return
    stamp = session_stamp(day)
    cash = cash_on_hand(book)
    session_start_cash = cash
    filled_from_above = {}
    for order in list(orders_for_session(book, day)):
        require_working_buy(order)
        if day < parse_day(order["firstEligibleSession"]):
            continue
        symbol = order["symbol"]
        order_key = order_record_key(order)
        if record_settled_session(book, order_key, day):
            continue
        if symbol not in (bars or {}):
            continue  # hold: this symbol has no valid settlement bar
        bar = require_bar(bars, symbol, day)
        window = rule_int(order, book, "fillWindowTradingDays", "fillWindowTradingDays", 5)
        if is_next_open_order(order):
            limit = None
            price = bar["open"]
        else:
            limit = to_cents(order["limitPrice"])
            price = swing_fill_price.limit_fill_price(bar, limit)
        if price is not None:
            rate, cost_info = cost_for_record(book, order, day, bars, price, shares_of(order))
            if rate is None:
                # Missing entry inputs, or unknown S&P membership. Hold the entry.
                # The fill window still expires on its last session.
                if session_count(parse_day(order["firstEligibleSession"]), day) >= window:
                    apply_expiry(book, order, day, stamp, window)
                mark_record_settled_session(book, order_key, day)
                continue
            fill_order = order
            fits = fit_shares_to_cash(shares_of(order), price, rate, cash)
            if fits < 1:
                # Touch with no fill. Still run the expiry check for this
                # session, the same way an untouched limit does. An order
                # past its fill window expires; otherwise it stays working.
                # Mark the record settled either way so a later session is
                # not blocked, matching #408's per-record settlement.
                if session_count(parse_day(order["firstEligibleSession"]), day) >= window:
                    apply_expiry(book, order, day, stamp, window)
                mark_record_settled_session(book, order_key, day)
                continue
            whole = shares_of(order) == shares_of(order).to_integral_value()
            if fits != share_count(order):
                fill_order = dict(order, shares=fits, costTrimmedFromShares=share_count(order))
            equity_before = cash + market_cents(book)
            remaining = shares_of(order) - Decimal(str(fits))
            held = open_position_for(book, order.get("id"))
            held_before = held is not None
            if held_before and position_exits_on_bar(held, book, bar, day):
                # The open slice leaves on this bar. Do not fill the remainder
                # first; the exit cancels it in the same step.
                mark_record_settled_session(book, order_key, day)
                continue
            prior_fills = sum(
                1 for event in book.get("events") or []
                if isinstance(event, dict) and event.get("type") == "fill"
            )
            if whole and remaining > 0:
                spent, position = apply_partial_fill(
                    book, order, bar, day, stamp, price, rate, int(fits), int(remaining), cost_info
                )
                if session_count(parse_day(order["firstEligibleSession"]), day) >= window:
                    apply_expiry(book, settle_latest(book, order["id"]), day, stamp, window)
            else:
                spent, position = apply_fill(book, fill_order, bar, day, stamp, price, rate, cost_info)
            cash -= spent + leg_cost_cents(spent, rate)
            require_fill_cash(cash, session_start_cash)
            if prior_fills == 0:
                maybe_start_stretch(book, day, stamp, equity_before)
            if equity_before > 0:
                position["bookPctAtEntry"] = book_percent(spent, equity_before)
                filled = book["workingOrders"][-1]
                if filled.get("id") == order.get("id"):
                    filled["bookPctAtEntry"] = position["bookPctAtEntry"]
            filled_from_above[position["id"]] = (
                (not held_before) and limit is not None and bar["open"] > limit
            )
            mark_record_settled_session(book, order_key, day)
        elif session_count(parse_day(order["firstEligibleSession"]), day) >= window:
            apply_expiry(book, order, day, stamp, window)
            mark_record_settled_session(book, order_key, day)
        else:
            mark_record_settled_session(book, order_key, day)
    for position in list(book.get("openPositions") or []):
        require_long(position)
        symbol = position["symbol"]
        position_key = position_record_key(position)
        if record_settled_session(book, position_key, day):
            continue
        if symbol not in (bars or {}):
            continue  # hold: never exit on a missing or bad price
        bar = require_bar(bars, symbol, day)
        from_above = filled_from_above.get(position["id"], False)
        reason, price = exit_fill(bar, to_cents(position["stop"]), to_cents(position["target"]), from_above)
        filled_on = parse_day(position.get("filledOn") or position.get("entryAt"))
        if reason is None and session_count(filled_on, day) >= hold_days_for(position, book):
            reason, price = "time", bar["close"]
        if reason is None:
            mark_position(position, bar["close"], stamp)
            mark_record_settled_session(book, position_key, day)
            continue
        exit_rate = None
        exit_info = None
        members = _SP500_MEMBERS if _SETTLE_PATH_ACTIVE else None
        status = spread_cost.membership_status(position, book, members)
        large_cap_exit = (
            position.get("costPath") == "large-cap"
            or status == "member"
            or (status == "unknown" and position.get("costPath") != "small-cap")
        )
        if large_cap_exit:
            if position.get("costPerSidePct"):
                stamped = Decimal(str(position.get("costPerSidePct"))) / Decimal(100)
                stress_a, stress_b = spread_cost.stress_figures(float(stamped))
                exit_info = {
                    "costSide": float(stamped),
                    "h": position.get("h"),
                    "costPath": "large-cap",
                    "stressCostSideA": stress_a,
                    "stressCostSideB": stress_b,
                }
        else:
            exit_rate, exit_info, estimated, estimate_reason = conservative_exit_cost(
                book, position, day, bars, price, shares_of(position)
            )
            if estimated:
                exit_info["costEstimated"] = True
                exit_info["costEstimateReason"] = estimate_reason
        cash = record_exit(
            book, position, day, stamp, reason, price, bar, from_above, cash,
            exit_rate=exit_rate, cost_info=exit_info,
        )
        if exit_info and exit_info.get("costEstimated"):
            book["events"][-1]["costEstimated"] = True
            book["events"][-1]["costEstimateReason"] = exit_info.get("costEstimateReason")
            if book.get("closedTrades"):
                book["closedTrades"][-1]["costEstimated"] = True
                book["closedTrades"][-1]["costEstimateReason"] = exit_info.get("costEstimateReason")
        cancel_remainder_after_exit(book, position, day, stamp)
        mark_record_settled_session(book, position_key, day)
    complete = session_records_complete(book, day)
    write_balances(book, cash, stamp, day, write_mark=complete)


def settle_book(book, bars, now):
    """Return a new book and the session dates applied. The input is not mutated."""
    book = copy.deepcopy(book)
    applied = []
    due = sessions_due(book, now)
    for day in due:
        if already_marked(book, day):
            continue
        apply_session(book, day, bars)
        applied.append(day.isoformat())
        if not already_marked(book, day):
            break
    if due:
        prune_settled_record_sessions(book, due[-1])
    return book, applied


def dumps(book):
    return json.dumps(book, indent=2, ensure_ascii=False) + "\n"


def atomic_write(path, text):
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def read_chart(opener, url):
    last = "quote source failed"
    current = url
    for attempt in range(4):
        try:
            request = urllib.request.Request(
                current,
                headers={"User-Agent": UA, "Accept": "application/json"},
            )
            with opener.open(request, timeout=30) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            last = "HTTP " + str(error.code)
            if error.code in (429, 500, 502, 503, 504) and attempt + 1 < 4:
                if error.code == 429 and "query1" in current:
                    current = current.replace("query1", "query2", 1)
                time.sleep(min(8, 0.4 * (2 ** attempt)))
                continue
            break
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last = str(error).splitlines()[0][:160]
            if attempt + 1 < 4:
                time.sleep(min(8, 0.4 * (2 ** attempt)))
                continue
            break
    raise SettlementError("quote source failed (" + last + ")")


def settlement_bars_ready(bars, symbol, now, due=None):
    """True when every due session has usable OHLC and the series is not stale."""
    if not isinstance(bars, dict) or not bars:
        return False
    try:
        for day_key, raw in bars.items():
            day = parse_day(day_key)
            normalize_bar(raw, symbol, day)
        import data_freshness

        expected = data_freshness.expected_stock_session(now)
        newest = max(parse_day(day_key) for day_key in bars)
        if newest < expected:
            return False
        needed = list(due or [])
        if expected not in needed:
            needed.append(expected)
        for day in needed:
            require_bar({symbol: bars}, symbol, day if isinstance(day, date) else parse_day(day))
    except (SettlementError, ValueError, TypeError):
        return False
    return True


def yahoo_daily_bars(opener, symbol):
    """Parse the Yahoo daily chart. Raises SettlementError when Yahoo cannot supply bars."""
    url = CHART.format(symbol=urllib.parse.quote(symbol, safe=""))
    try:
        payload = json.loads(read_chart(opener, url))
    except json.JSONDecodeError as error:
        raise SettlementError("quote source failed (bad JSON for " + symbol + ")") from error
    result = ((payload.get("chart") or {}).get("result") or [None])[0]
    if not isinstance(result, dict):
        raise SettlementError("quote source failed (empty chart for " + symbol + ")")
    meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
    if meta.get("currency") not in (None, "USD"):
        raise SettlementError("quote source failed (not USD for " + symbol + ")")
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    if not isinstance(quote, dict):
        raise SettlementError("quote source failed (empty chart for " + symbol + ")")
    bars = {}
    for index, moment in enumerate(timestamps):
        try:
            raw = {
                "open": quote["open"][index],
                "high": quote["high"][index],
                "low": quote["low"][index],
                "close": quote["close"][index],
            }
        except (TypeError, IndexError, KeyError):
            continue
        if any(value is None for value in raw.values()):
            continue
        day = chart_session_date(moment)
        try:
            normalize_bar(raw, symbol, day)
        except SettlementError:
            continue
        stored = {
            "open": from_cents(to_cents(raw["open"])),
            "high": from_cents(to_cents(raw["high"])),
            "low": from_cents(to_cents(raw["low"])),
            "close": from_cents(to_cents(raw["close"])),
        }
        volumes = quote.get("volume") or []
        if index < len(volumes) and volumes[index] is not None:
            try:
                stored["volume"] = float(volumes[index])
            except (TypeError, ValueError):
                pass
        bars[day.isoformat()] = stored
    if not bars:
        raise SettlementError("quote source failed (no daily bars for " + symbol + ")")
    return bars


def sip_rows_to_settlement_bars(rows, symbol):
    bars = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        moment = row.get("time", row.get("t"))
        day = None
        if isinstance(moment, (int, float)) and not isinstance(moment, bool):
            day = datetime.fromtimestamp(int(moment), EASTERN).date()
        elif row.get("barDate") or row.get("date"):
            day = parse_day(row.get("barDate") or row.get("date"))
        if day is None:
            continue
        raw = {
            "open": row.get("open", row.get("o")),
            "high": row.get("high", row.get("h")),
            "low": row.get("low", row.get("l")),
            "close": row.get("close", row.get("c")),
        }
        try:
            normalize_bar(raw, symbol, day)
        except SettlementError:
            continue
        stored = {
            "open": from_cents(to_cents(raw["open"])),
            "high": from_cents(to_cents(raw["high"])),
            "low": from_cents(to_cents(raw["low"])),
            "close": from_cents(to_cents(raw["close"])),
        }
        volume = row.get("volume", row.get("v"))
        if volume is not None:
            try:
                stored["volume"] = float(volume)
            except (TypeError, ValueError):
                pass
        bars[day.isoformat()] = stored
    return bars


def fetch_alpaca_sip_symbol(symbol, now, opener=None, pause=None, rng=None):
    """Completed Alpaca SIP daily bars keyed by session date. Market data only."""
    import alpaca_data

    if not alpaca_data.configured():
        raise SettlementError("quote source failed (Alpaca SIP keys not set for " + symbol + ")")
    moment = as_eastern(now)
    end = moment.astimezone(timezone.utc) + timedelta(days=1)
    start = end - timedelta(days=SIP_LOOKBACK_DAYS)
    try:
        rows = alpaca_data.sip_daily_bars(
            symbol, start, end, opener=opener, pause=pause, rng=rng
        )
    except Exception as error:
        message = alpaca_data.redact(str(error)).splitlines()[0][:160]
        raise SettlementError(
            "quote source failed (Alpaca SIP " + message + " for " + symbol + ")"
        ) from None
    bars = sip_rows_to_settlement_bars(rows, symbol)
    if not bars:
        raise SettlementError("quote source failed (no Alpaca SIP daily bars for " + symbol + ")")
    return bars


def _sip_filled_symbol(symbol):
    import daily_bar_fill

    return any(
        item.get("symbol") == symbol and item.get("source") == "alpaca-sip"
        for item in daily_bar_fill.fill_records()
    )


def fetch_symbol(opener, symbol, now=None, due=None, alpaca_opener=None, pause=None, rng=None):
    """Yahoo-first daily bars, with Alpaca SIP when Yahoo cannot settle the symbol.

    Returns (bars, source) where source is yahoo or alpaca_sip_fallback.
    """
    moment = now or _SETTLE_NOW or eastern_now()
    needed = due if due is not None else _SETTLE_DUE
    yahoo_error = None
    yahoo_bars = None
    try:
        yahoo_bars = yahoo_daily_bars(opener, symbol)
    except SettlementError as error:
        yahoo_error = error
    if yahoo_bars:
        import daily_bar_fill

        filled = daily_bar_fill.fill_settlement_bars(symbol, yahoo_bars, moment)
        if settlement_bars_ready(filled, symbol, moment, needed):
            source = SOURCE_ALPACA_SIP if _sip_filled_symbol(symbol) else SOURCE_YAHOO
            return filled, source
        yahoo_error = SettlementError(
            "quote source failed (Yahoo bars missing, stale, or invalid for " + symbol + ")"
        )
    try:
        alpaca_bars = fetch_alpaca_sip_symbol(
            symbol, moment, opener=alpaca_opener, pause=pause, rng=rng
        )
    except SettlementError as error:
        if yahoo_error is not None:
            raise SettlementError(str(yahoo_error).splitlines()[0][:160]) from error
        raise
    if settlement_bars_ready(alpaca_bars, symbol, moment, needed):
        return alpaca_bars, SOURCE_ALPACA_SIP
    raise SettlementError(
        "quote source failed (Alpaca SIP bars missing, stale, or invalid for " + symbol + ")"
    )


def fetch_yahoo(symbols, now=None, due=None, opener=None, alpaca_opener=None, pause=None, rng=None):
    global LAST_SOURCES
    LAST_SOURCES = {}
    import daily_bar_fill

    daily_bar_fill.reset_fill_state()
    opener = opener or urllib.request.build_opener()
    found = {}
    for symbol in symbols:
        try:
            bars, source = fetch_symbol(
                opener,
                symbol,
                now=now,
                due=due,
                alpaca_opener=alpaca_opener if alpaca_opener is not None else opener,
                pause=pause,
                rng=rng,
            )
        except SettlementError as error:
            print(
                "settlement source " + symbol + " failed (" + str(error).splitlines()[0][:160] + ")",
                flush=True,
            )
            continue
        found[symbol] = bars
        LAST_SOURCES[symbol] = source
        print("settlement source " + symbol + " " + source, flush=True)
    fetch_yahoo.last_sources = dict(LAST_SOURCES)
    return found


fetch_yahoo.last_sources = {}


def _log_settlement_decisions(before, after, bars, applied, now):
    """Append HOLD / BUY / SELL / NO_TRADE for the swing paper book. Does not change the ledger."""
    try:
        import paper_guardrails as guard
    except ImportError:
        return
    day = applied[-1] if applied else session_day(now) if "session_day" in globals() else None
    stamp = now.isoformat(timespec="seconds") if hasattr(now, "isoformat") else str(now)
    before_open = {p.get("id"): p for p in (before.get("openPositions") or []) if isinstance(p, dict)}
    after_open = {p.get("id"): p for p in (after.get("openPositions") or []) if isinstance(p, dict)}
    before_working = {o.get("id"): o for o in working_orders(before)}
    after_latest = {o.get("id"): o for o in latest_orders(after)}
    session = applied[-1] if applied else (now.date().isoformat() if hasattr(now, "date") else str(now)[:10])
    for order_id, order in before_working.items():
        latest = after_latest.get(order_id) or order
        status = str(latest.get("status") or "").lower()
        symbol = order.get("symbol")
        series = (bars or {}).get(symbol)
        data_ok = True
        data_why = ""
        if series is not None:
            ok, why = guard.check_daily_data(symbol, bars=_bars_as_list(series), now=now)
            data_ok, data_why = ok, why or ""
        if not data_ok:
            guard.log_decision(
                decision="NO_TRADE", ticker=symbol, rationale=data_why, data_checks_passed=False,
                entry_type="LIMIT", timestamp=stamp, day=session,
            )
            continue
        if status == "filled":
            guard.log_decision(
                decision="BUY", ticker=symbol, shares=int(latest.get("shares") or order.get("shares") or 0),
                entry_type="LIMIT", stop_loss=float(order.get("stop") or 0),
                take_profit=float(order.get("target") or 0),
                risk_dollars=float(order.get("riskUsdAtLimit") or 0),
                rationale="working swing limit filled",
                data_checks_passed=True, timestamp=stamp, day=session,
                thesis="Swing limit fill of an existing working order",
                invalidation_price=float(order.get("stop") or 0),
                bear_case=guard.bear_case_for("swing limit", "long", order.get("stop")),
            )
        elif status == "expired":
            guard.log_decision(
                decision="NO_TRADE", ticker=symbol, rationale="working limit expired unfilled",
                data_checks_passed=True, entry_type="LIMIT", timestamp=stamp, day=session,
            )
        else:
            guard.log_decision(
                decision="HOLD", ticker=symbol, rationale="working limit still unfilled",
                data_checks_passed=True, entry_type="LIMIT", timestamp=stamp, day=session,
            )
    for pos_id, position in before_open.items():
        symbol = position.get("symbol")
        if pos_id not in after_open:
            closed = next((t for t in (after.get("closedTrades") or []) if t.get("id") == pos_id), {})
            guard.log_decision(
                decision="SELL", ticker=symbol, shares=int(position.get("shares") or 0),
                entry_type="MARKET", stop_loss=float(position.get("stop") or 0),
                take_profit=float(position.get("target") or 0),
                rationale="swing position closed: " + str(closed.get("reason") or closed.get("exitReason") or "exit"),
                data_checks_passed=True, timestamp=stamp, day=session,
            )
        else:
            guard.log_decision(
                decision="HOLD", ticker=symbol, shares=int(position.get("shares") or 0),
                entry_type="LIMIT", stop_loss=float(position.get("stop") or 0),
                take_profit=float(position.get("target") or 0),
                rationale="open swing position held",
                data_checks_passed=True, timestamp=stamp, day=session,
            )
    if not before_working and not before_open:
        guard.log_decision(
            decision="HOLD", ticker="", rationale="flat swing paper book; settlement marked cash only",
            data_checks_passed=True, entry_type="LIMIT", timestamp=stamp, day=session,
        )


def _bars_as_list(series):
    if isinstance(series, list):
        return series
    if isinstance(series, dict):
        rows = []
        for day, bar in sorted(series.items()):
            if isinstance(bar, dict):
                rows.append(dict(bar, date=day, barDate=day))
        return rows
    return []


def settle_path(path, now, fetch=None):
    global _SETTLE_NOW, _SETTLE_DUE, LAST_SOURCES, _SETTLE_PATH_ACTIVE
    if fetch is None:
        fetch = fetch_yahoo
    path = Path(path)
    original = path.read_text(encoding="utf-8")
    book = json.loads(original)
    due = sessions_due(book, now)
    if not due:
        print("No completed NYSE session to settle.")
        return 0
    _SETTLE_PATH_ACTIVE = True
    try:
        return _settle_path_due(path, now, fetch, original, book, due)
    finally:
        _SETTLE_PATH_ACTIVE = False
        set_sp500_members(None)


def _settle_path_due(path, now, fetch, original, book, due):
    global _SETTLE_NOW, _SETTLE_DUE, LAST_SOURCES
    symbols = symbols_in_play(book)
    # A flat book has nothing to quote. The mark is the cash snapshot.
    _SETTLE_NOW = now
    _SETTLE_DUE = due
    LAST_SOURCES = {}
    bars = fetch(symbols) if symbols else {}
    if symbols:
        set_sp500_members(spread_cost.load_sp500_symbols())
    else:
        set_sp500_members(None)
    failed = []
    good = []
    if symbols:
        import data_freshness

        cleaned = {}
        for symbol in symbols:
            series = (bars or {}).get(symbol)
            if series:
                cleaned[symbol] = series
                good.append(symbol)
            else:
                failed.append(symbol)
        bars = cleaned
        if not good:
            raise SettlementError("settlement bars are empty")
        probe = {
            "openPositions": [
                position for position in book.get("openPositions") or []
                if isinstance(position, dict) and position.get("symbol") in good
            ],
            "workingOrders": [
                order for order in latest_orders(book) + [
                    row for row in book.get("workingOrders") or []
                    if isinstance(row, dict) and not row.get("id")
                ]
                if isinstance(order, dict) and order.get("symbol") in good
            ],
        }
        try:
            data_freshness.gate_ledger_marks(probe, bars, now)
        except data_freshness.FreshnessError as error:
            raise SettlementError(str(error)) from error
    updated, applied = settle_book(book, bars, now)
    if failed:
        mark_symbols_stale(updated, failed, "quote source failed for " + ", ".join(failed))
        updated["stale"] = True
        updated["staleReason"] = ("quote source failed for " + ", ".join(failed))[:240]
        updated["staleAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    clear_settled_stale(updated, good)
    sources = dict(LAST_SOURCES or getattr(fetch, "last_sources", {}) or {})
    if sources:
        values = set(sources.values())
        if values == {SOURCE_YAHOO}:
            updated.setdefault("balances", {})["markSource"] = (
                "Yahoo Finance public daily chart, regular session"
            )
        elif values == {SOURCE_ALPACA_SIP}:
            updated.setdefault("balances", {})["markSource"] = (
                "Alpaca SIP daily bars (fallback), regular session"
            )
        else:
            updated.setdefault("balances", {})["markSource"] = (
                "Yahoo Finance daily chart with Alpaca SIP fallback, regular session"
            )
    _log_settlement_decisions(book, updated, bars, applied, now)
    if not applied:
        text = dumps(updated)
        if text != original:
            atomic_write(path, text)
        else:
            print("Sessions already settled.")
        if failed:
            print("Held stale symbols: " + ", ".join(failed) + ".")
            return 1
        return 0
    text = dumps(updated)
    if text == original:
        print("Ledger unchanged.")
        return 1 if failed else 0
    atomic_write(path, text)
    print("Settled " + ", ".join(applied) + ".")
    if failed:
        print("Held stale symbols: " + ", ".join(failed) + ".")
    if sources:
        print(
            "Sources "
            + ", ".join(symbol + "=" + sources[symbol] for symbol in symbols if symbol in sources)
            + ".",
            flush=True,
        )
    balances = updated.get("balances") or {}
    print(
        "Equity "
        + str(balances.get("equity"))
        + ", cash "
        + str(balances.get("cash"))
        + ", reserved "
        + str(balances.get("cashReserved"))
        + "."
    )
    base_cost = 0.0
    stress_a = 0.0
    stress_b = 0.0
    saw_cost = False
    for trade in updated.get("closedTrades") or []:
        if trade.get("costUsd") is None:
            continue
        saw_cost = True
        base_cost += float(trade.get("costUsd") or 0)
        entry_cost = float(trade.get("entryCostUsd") or 0)
        # Closed-trade stressCostUsdA/B are the exit-side figures. Entry-side
        # stress is 1.5x / 2.0x the recorded entry cost. Equity stays on base.
        stress_a += 1.5 * entry_cost + float(trade.get("stressCostUsdA") or 0)
        stress_b += 2.0 * entry_cost + float(trade.get("stressCostUsdB") or 0)
    if saw_cost:
        print(
            "Cost stress (equity uses base cost only): base $"
            + f"{base_cost:.2f}"
            + ", stress A $"
            + f"{stress_a:.2f}"
            + ", stress B $"
            + f"{stress_b:.2f}"
            + "."
        )
    return 1 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Settle the paper swing book from regular-session OHLC.")
    parser.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    parser.add_argument("--now", default="", help="ISO datetime with a timezone. Defaults to America/New_York now.")
    args = parser.parse_args(argv)
    now = parse_now(args.now) if args.now else eastern_now()
    try:
        code = settle_path(Path(args.ledger), now)
    except (OSError, json.JSONDecodeError, SettlementError) as error:
        reason = str(error).splitlines()[0][:200]
        print("Settlement failed (" + reason + "). Ledger not written.")
        import data_freshness

        data_freshness.mark_stale(Path(args.ledger), reason, dumps=dumps)
        try:
            marked = json.loads(Path(args.ledger).read_text(encoding="utf-8"))
            mark_symbols_stale(marked, symbols_in_play(marked), reason)
            Path(args.ledger).write_text(dumps(marked), encoding="utf-8")
        except (OSError, json.JSONDecodeError, SettlementError):
            pass
        code = 1
    try:
        import config_drift

        config_drift.report_drift()
    except Exception as drift_error:
        print("CONFIG_DRIFT check failed (" + str(drift_error).splitlines()[0][:120] + "). Gates were not changed.")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
