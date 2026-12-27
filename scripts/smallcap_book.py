#!/usr/bin/env python3
"""Shared helpers for the inactive small-cap paper book.

Paper / simulated trading only. This module does not place live orders, does
not write the swing ledger, and does not change swing gates.

Halt and delist detection uses free daily bars only:
    Yahoo Finance public daily chart (OHLC + volume), and
    Alpaca SIP daily bars from https://data.alpaca.markets when keys are set.
A zero-volume session is a suspected halt. A missing bar on an NYSE session,
while the name is not confirmed delisted, is also a suspected halt: the stock
may still trade on another venue or print later. Confirmed delist is a Yahoo
chart error whose description says the symbol may be delisted, or an explicit
fixture flag. The brokerage / paper-trading host is never called.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import paper_settlement as settle
import spread_cost

ROOT = Path(__file__).resolve().parents[1]
SMALLCAP_DIR = ROOT / "stocks" / "paper" / "smallcap"
DEFAULT_LEDGER = SMALLCAP_DIR / "ledger.json"
DEFAULT_RULES = SMALLCAP_DIR / "rules.json"
DEFAULT_SIGNALS = SMALLCAP_DIR / "signals.json"
SWING_LEDGER = ROOT / "stocks" / "paper" / "ledger.json"

# Named constant: a held symbol with no usable bars for this many NYSE
# sessions is treated as a long gap and exited. Gap 7.
MISSING_BARS_GAP_SESSIONS = 5
DEFAULT_MIN_PRIOR_CLOSE = 5.0
DEFAULT_MIN_MEDIAN_DOLLAR_VOLUME = 5_000_000.0
HOLD_SESSIONS_MIN = 1
HOLD_SESSIONS_MAX = 10
DELIST_FALLBACK_COST = spread_cost.EXIT_FALLBACK_COST  # 1.00% per side


def dumps(payload):
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def read_json(path, default=None):
    path = Path(path)
    if not path.exists():
        if default is not None:
            return default
        raise FileNotFoundError(str(path))
    return json.loads(path.read_text(encoding="utf-8"))


def flag_is_active(payload):
    """True only when the payload explicitly sets active to true."""
    if not isinstance(payload, dict):
        return False
    value = payload.get("active")
    if value is True:
        return True
    if isinstance(value, str) and value.strip().lower() in {"1", "true", "yes"}:
        return True
    return False


def book_is_active(rules=None, ledger=None):
    """Writer and settlement both honor the inactive flag.

    The book is active only when rules.json and the ledger both say active
    true. A missing flag is inactive. Either file can keep the book off.
    """
    if rules is None:
        rules = read_json(DEFAULT_RULES, {"active": False})
    if ledger is None:
        ledger = read_json(DEFAULT_LEDGER, {"active": False})
    return flag_is_active(rules) and flag_is_active(ledger)


def load_rules(path=None):
    payload = read_json(path or DEFAULT_RULES, {"active": False, "rules": [], "defaults": {}})
    if not isinstance(payload, dict):
        return {"active": False, "rules": [], "defaults": {}}
    payload.setdefault("rules", [])
    payload.setdefault("defaults", {})
    return payload


def load_signals(path=None):
    payload = read_json(path or DEFAULT_SIGNALS, {"signals": []})
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        rows = payload.get("signals")
        return rows if isinstance(rows, list) else []
    return []


def rule_by_id(rules_doc, rule_id):
    wanted = str(rule_id or "")
    for rule in (rules_doc or {}).get("rules") or []:
        if isinstance(rule, dict) and str(rule.get("id") or "") == wanted:
            return rule
    return None


def liquidity_floors(rule, rules_doc, ledger=None):
    defaults = (rules_doc or {}).get("defaults") if isinstance((rules_doc or {}).get("defaults"), dict) else {}
    book_rules = (ledger or {}).get("rules") if isinstance((ledger or {}).get("rules"), dict) else {}
    min_close = _positive_number(
        (rule or {}).get("minPriorClose"),
        defaults.get("minPriorClose"),
        book_rules.get("minPriorClose"),
        DEFAULT_MIN_PRIOR_CLOSE,
    )
    min_adv = _positive_number(
        (rule or {}).get("minMedianDollarVolume20"),
        defaults.get("minMedianDollarVolume20"),
        book_rules.get("minMedianDollarVolume20"),
        DEFAULT_MIN_MEDIAN_DOLLAR_VOLUME,
    )
    return min_close, min_adv


def hold_sessions_for(rule, rules_doc, ledger=None):
    raw = None
    if isinstance(rule, dict) and rule.get("holdSessions") is not None:
        raw = rule.get("holdSessions")
    elif isinstance((rules_doc or {}).get("defaults"), dict):
        raw = (rules_doc.get("defaults") or {}).get("holdSessions")
    if raw is None and isinstance((ledger or {}).get("rules"), dict):
        raw = ledger["rules"].get("timeStopTradingDays")
    try:
        hold = int(raw)
    except (TypeError, ValueError):
        return None
    if hold < HOLD_SESSIONS_MIN or hold > HOLD_SESSIONS_MAX:
        return None
    return hold


def _positive_number(*candidates):
    for value in candidates:
        if isinstance(value, bool) or value is None:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if number > 0:
            return number
    return None


def bar_volume(bar):
    if not isinstance(bar, dict) or bar.get("volume") is None:
        return None
    try:
        volume = float(bar["volume"])
    except (TypeError, ValueError):
        return None
    return volume


def session_bar(series, day):
    if not isinstance(series, dict):
        return None
    token = day.isoformat() if isinstance(day, date) else str(day)[:10]
    bar = series.get(token)
    return bar if isinstance(bar, dict) else None


def usable_ohlc(bar, symbol, day):
    if not isinstance(bar, dict):
        return None
    try:
        settle.normalize_bar(bar, symbol, day if isinstance(day, date) else settle.parse_day(day))
    except settle.SettlementError:
        return None
    return bar


def is_zero_volume(bar):
    volume = bar_volume(bar)
    return volume is not None and volume == 0


def suspected_halt(bar, *, confirmed_delisted=False):
    """Zero-volume session, or a missing bar while the name is not delisted.

    A missing bar is a suspected halt because free daily data cannot prove
    the name was unlisted that session. Confirmed delist is handled separately
    and is not a halt.
    """
    if confirmed_delisted:
        return False
    if bar is None:
        return True
    if is_zero_volume(bar):
        return True
    return False


def merge_source_bars(yahoo_bars, alpaca_bars):
    """Prefer a positive-volume bar from either free source.

    If Yahoo prints zero volume and Alpaca SIP has volume, the name traded
    elsewhere and the SIP bar is used. If both are missing or zero, the
    session stays a suspected halt.
    """
    yahoo_bars = yahoo_bars or {}
    alpaca_bars = alpaca_bars or {}
    merged = {}
    for day in sorted(set(yahoo_bars) | set(alpaca_bars)):
        yahoo = yahoo_bars.get(day) if isinstance(yahoo_bars.get(day), dict) else None
        alpaca = alpaca_bars.get(day) if isinstance(alpaca_bars.get(day), dict) else None
        chosen = None
        for candidate in (yahoo, alpaca):
            volume = bar_volume(candidate)
            if candidate is not None and volume is not None and volume > 0:
                chosen = candidate
                break
        if chosen is None:
            chosen = yahoo or alpaca
        if chosen is not None:
            merged[day] = dict(chosen)
    return merged


def last_valid_bar(series, before_day=None):
    """Most recent usable bar with positive or unknown volume, optionally before a day."""
    if not isinstance(series, dict):
        return None, None
    found_day = None
    found_bar = None
    cutoff = None
    if before_day is not None:
        cutoff = before_day if isinstance(before_day, date) else settle.parse_day(before_day)
    for key, bar in series.items():
        try:
            day = settle.parse_day(key)
        except settle.SettlementError:
            continue
        if cutoff is not None and day >= cutoff:
            continue
        if usable_ohlc(bar, "X", day) is None:
            continue
        if is_zero_volume(bar):
            continue
        if found_day is None or day > found_day:
            found_day = day
            found_bar = bar
    return found_day, found_bar


def prior_close_and_adv(series, day):
    """Prior close and 20-day median dollar volume from bars ending before `day`."""
    rows = spread_cost.prior_session_rows(series, day if isinstance(day, date) else settle.parse_day(day))
    closes = [row[1].get("close") for row in rows]
    volumes = [row[1].get("volume") for row in rows]
    prior_close = None
    for close in reversed(closes):
        try:
            number = float(close)
        except (TypeError, ValueError):
            continue
        if number > 0:
            prior_close = number
            break
    adv = None
    if volumes and all(volume is not None for volume in volumes[-spread_cost.WINDOW:]):
        adv = spread_cost.median_dollar_volume(closes, volumes)
    return prior_close, adv


def delist_exit_rate(position):
    """2x last valid cost_side, else 1.00% per side. Always estimated."""
    last = None
    if isinstance(position, dict):
        last = position.get("cost_side")
        if last is None:
            last = position.get("costSide")
        if last is None and position.get("costPerSidePct") is not None:
            try:
                last = float(position["costPerSidePct"]) / 100.0
            except (TypeError, ValueError):
                last = None
    try:
        last = float(last)
    except (TypeError, ValueError):
        last = None
    if last is not None and last > 0:
        rate = last * float(spread_cost.STRESS_B)
        reason = "delist or long gap; last valid cost_side x 2"
    else:
        rate = float(DELIST_FALLBACK_COST)
        reason = "delist or long gap; fallback 1.00% per side"
    return rate, reason


def gap_sessions_limit(book):
    rules = book.get("rules") if isinstance(book, dict) and isinstance(book.get("rules"), dict) else {}
    raw = rules.get("missingBarsGapSessions", MISSING_BARS_GAP_SESSIONS)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = MISSING_BARS_GAP_SESSIONS
    return value if value > 0 else MISSING_BARS_GAP_SESSIONS
