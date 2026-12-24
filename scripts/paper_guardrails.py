#!/usr/bin/env python3
"""Additional paper-trading guardrails and the JSON decision log.

Paper only. These checks sit on top of the existing day-trade and swing
gates. They never loosen a gate, never place a live order, and never read a
broker key. When an existing setting is already stricter than a constant
below, the stricter value stays in force.
"""

from __future__ import annotations

import json
import math
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = Path(os.environ.get("PAPER_DECISION_LOG_DIR") or (ROOT / "paper-trading" / "logs" / "decisions"))

# Configurable ceilings. Existing books may already be tighter.
MAX_RISK_PER_TRADE_PCT = 0.01
MAX_OPEN_POSITIONS = 3
DAILY_LOSS_CIRCUIT_PCT = -0.02
MAX_NOTIONAL_PCT = 0.25
GAP_ATR_MULTIPLE = 1.0
WEEKLY_MA_WEEKS = 10
DAILY_MA_DAYS = 20
CORR_LOOKBACK = 20
HIGH_SPY_CORR = 0.80
AVG_LOSS_TO_WIN = 2.0

DECISION_KEYS = (
    "decision",
    "ticker",
    "shares",
    "entry_type",
    "stop_loss",
    "take_profit",
    "risk_dollars",
    "rationale",
    "data_checks_passed",
)
DECISIONS = {"BUY", "SELL", "HOLD", "NO_TRADE"}
ENTRY_TYPES = {"LIMIT", "STOP_LIMIT", "MARKET"}

# Day-trade 1-minute bars: a last completed bar older than this is stale.
INTRADAY_STALE_SECONDS = 15 * 60


class GuardrailReject(ValueError):
    """A new paper order broke an additional guardrail."""


def _num(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def stricter_risk_pct(existing):
    """Keep the existing risk fraction when it is already at or under 1%."""
    current = _num(existing)
    if current is None or current <= 0:
        return MAX_RISK_PER_TRADE_PCT
    return min(current, MAX_RISK_PER_TRADE_PCT)


def stricter_max_open(existing):
    current = _num(existing)
    if current is None or current <= 0:
        return MAX_OPEN_POSITIONS
    return int(min(current, MAX_OPEN_POSITIONS))


def stricter_daily_loss_pct(existing):
    """Daily halt fraction. More negative is looser; keep the halt that fires first."""
    current = _num(existing)
    if current is None:
        return DAILY_LOSS_CIRCUIT_PCT
    return max(current, DAILY_LOSS_CIRCUIT_PCT) if current < 0 else DAILY_LOSS_CIRCUIT_PCT


def session_day(when=None):
    if when is None:
        moment = datetime.now(EASTERN)
    elif isinstance(when, datetime):
        moment = when if when.tzinfo else when.replace(tzinfo=EASTERN)
        moment = moment.astimezone(EASTERN)
    else:
        return str(when)[:10]
    return moment.date().isoformat()


def log_path(day=None):
    folder = Path(os.environ.get("PAPER_DECISION_LOG_DIR") or LOG_DIR)
    return folder / (session_day(day) + ".jsonl")


def decision_record(
    decision,
    ticker,
    shares=0,
    entry_type="LIMIT",
    stop_loss=0.0,
    take_profit=0.0,
    risk_dollars=0.0,
    rationale="",
    data_checks_passed=True,
    timestamp=None,
    thesis=None,
    invalidation_price=None,
    bear_case=None,
):
    """Exact original keys, plus optional thesis / invalidation / bear_case / timestamp."""
    label = str(decision or "").strip().upper()
    if label not in DECISIONS:
        raise GuardrailReject("decision must be BUY, SELL, HOLD, or NO_TRADE")
    kind = str(entry_type or "LIMIT").strip().upper()
    if kind not in ENTRY_TYPES:
        kind = "LIMIT"
    record = {
        "decision": label,
        "ticker": str(ticker or ""),
        "shares": int(shares or 0),
        "entry_type": kind,
        "stop_loss": float(stop_loss or 0.0),
        "take_profit": float(take_profit or 0.0),
        "risk_dollars": float(risk_dollars or 0.0),
        "rationale": str(rationale or ""),
        "data_checks_passed": bool(data_checks_passed),
    }
    if timestamp:
        record["timestamp"] = str(timestamp)
    if thesis is not None:
        record["thesis"] = str(thesis)
    if invalidation_price is not None:
        record["invalidation_price"] = float(invalidation_price)
    if bear_case is not None:
        record["bear_case"] = str(bear_case)
    return record


def append_decision(record, day=None, path=None):
    """Append one JSON object as a line. Creates the session file when needed."""
    if os.environ.get("PAPER_DECISION_LOG_DISABLE") == "1":
        return None
    dest = Path(path) if path else log_path(day)
    dest.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, separators=(",", ":"), ensure_ascii=True)
    with dest.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
    return dest


def log_decision(**kwargs):
    day = kwargs.pop("day", None)
    path = kwargs.pop("path", None)
    record = decision_record(**kwargs)
    append_decision(record, day=day, path=path)
    return record


def _meta_halted(meta):
    if not isinstance(meta, dict):
        return False
    for key in ("halted", "tradingHalted", "isHalted"):
        if meta.get(key) is True:
            return True
    state = str(meta.get("marketState") or meta.get("tradingStatus") or meta.get("status") or "").upper()
    return state in {"HALT", "HALTED", "H", "SUSPENDED"}


def _bar_time(bar):
    if not isinstance(bar, dict):
        return None
    stamp = bar.get("dt")
    if isinstance(stamp, datetime):
        return stamp if stamp.tzinfo else stamp.replace(tzinfo=EASTERN)
    moment = bar.get("t", bar.get("time"))
    if isinstance(moment, (int, float)) and not isinstance(moment, bool):
        return datetime.fromtimestamp(moment, EASTERN)
    return None


def _bar_close(bar):
    if not isinstance(bar, dict):
        return None
    return _num(bar.get("c", bar.get("close")))


def _bar_high(bar):
    if not isinstance(bar, dict):
        return None
    return _num(bar.get("h", bar.get("high")))


def _bar_low(bar):
    if not isinstance(bar, dict):
        return None
    return _num(bar.get("l", bar.get("low")))


def check_intraday_data(symbol, bars, meta=None, now=None, halted=False):
    """Missing, stale, or halted 1-minute data fails closed."""
    if halted or _meta_halted(meta):
        return False, (symbol or "ticker") + " is halted"
    if not bars:
        return False, (symbol or "ticker") + " market data is missing"
    last = bars[-1] if isinstance(bars, list) else None
    if not isinstance(last, dict):
        return False, (symbol or "ticker") + " market data is missing"
    close = _bar_close(last)
    if close is None or close <= 0:
        return False, (symbol or "ticker") + " market data is missing"
    moment = now or datetime.now(EASTERN)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=EASTERN)
    last_at = _bar_time(last)
    if last_at is None:
        return False, (symbol or "ticker") + " market data is missing a timestamp"
    age = (moment.astimezone(EASTERN) - last_at.astimezone(EASTERN)).total_seconds()
    if age > INTRADAY_STALE_SECONDS:
        return False, (symbol or "ticker") + " market data is stale"
    return True, None


def check_daily_data(symbol, bars=None, row=None, now=None, halted=False):
    """Use the existing daily freshness gate. Missing, stale, or halted fails closed."""
    if halted or (isinstance(row, dict) and (row.get("halted") is True or _meta_halted(row))):
        return False, (symbol or "ticker") + " is halted"
    if isinstance(row, dict) and row.get("stale") is True:
        return False, (symbol or "ticker") + " market data is stale"
    try:
        import data_freshness
    except ImportError:
        data_freshness = None
    if bars is not None:
        if not bars:
            return False, (symbol or "ticker") + " market data is missing"
        if data_freshness is not None:
            try:
                data_freshness.gate_daily_bars(bars, now, label=symbol or "bars")
            except data_freshness.FreshnessError as error:
                return False, str(error)
        return True, None
    if isinstance(row, dict):
        price = _num(row.get("price"))
        if price is None or price <= 0:
            return False, (symbol or "ticker") + " market data is missing"
        if data_freshness is not None:
            try:
                expected = data_freshness.expected_stock_session(now)
                if row.get("barDate"):
                    data_freshness.gate_row_bar_date(row, expected, label=symbol)
                if row.get("series"):
                    data_freshness.gate_row_price_series(row, label=symbol)
            except data_freshness.FreshnessError as error:
                return False, str(error)
        return True, None
    return False, (symbol or "ticker") + " market data is missing"


def require_stop(entry, stop, side="long"):
    entry_n = _num(entry)
    stop_n = _num(stop)
    if entry_n is None or entry_n <= 0 or stop_n is None or stop_n <= 0:
        return False, "entry rejected: stop is missing"
    side = str(side or "long").lower()
    if side in {"short", "sell"}:
        if stop_n <= entry_n:
            return False, "entry rejected: short stop must be above entry"
    elif stop_n >= entry_n:
        return False, "entry rejected: long stop must be below entry"
    return True, None


def stop_distance(entry, stop):
    entry_n = _num(entry)
    stop_n = _num(stop)
    if entry_n is None or stop_n is None:
        return None
    distance = abs(entry_n - stop_n)
    return distance if distance > 0 else None


def stop_was_tightened(entry, structural_stop, proposed_stop, side="long"):
    """True when the proposed stop is closer to entry than the structural stop."""
    entry_n = _num(entry)
    given = _num(structural_stop)
    proposed = _num(proposed_stop)
    if None in (entry_n, given, proposed):
        return True
    side = str(side or "long").lower()
    if side in {"short", "sell"}:
        return proposed < given - 1e-12
    return proposed > given + 1e-12


def shares_from_stop(equity, risk_pct, entry, stop):
    """Share count from the stop as given. Does not move the stop."""
    equity_n = _num(equity)
    risk = _num(risk_pct)
    distance = stop_distance(entry, stop)
    if equity_n is None or equity_n <= 0 or risk is None or risk <= 0 or distance is None:
        return 0
    return int(math.floor(equity_n * risk / distance))


def assert_sized_from_structural_stop(equity, risk_pct, entry, structural_stop, proposed_stop, shares, side="long"):
    """Reject a size that only works because the stop was moved closer to entry."""
    if stop_was_tightened(entry, structural_stop, proposed_stop, side):
        raise GuardrailReject("stop tightening rejected: size must use the structural stop as given")
    expected = shares_from_stop(equity, risk_pct, entry, structural_stop)
    tighter = shares_from_stop(equity, risk_pct, entry, proposed_stop)
    if tighter > expected and int(shares or 0) > expected:
        raise GuardrailReject("stop tightening rejected: share count rose after the stop moved closer to entry")
    return expected


def risk_dollars_of(shares, entry, stop):
    distance = stop_distance(entry, stop)
    count = int(shares or 0)
    if distance is None or count <= 0:
        return 0.0
    return round(count * distance, 4)


def check_risk_per_trade(equity, shares, entry, stop, existing_risk_pct=None):
    """Reject risk above 1% of equity. Existing tighter sizing is left unchanged."""
    equity_n = _num(equity)
    risk = risk_dollars_of(shares, entry, stop)
    if existing_risk_pct is not None:
        stricter_risk_pct(existing_risk_pct)
    if equity_n is None or equity_n <= 0:
        return False, "entry rejected: account equity is missing", risk
    if risk > equity_n * MAX_RISK_PER_TRADE_PCT + 1e-6:
        return False, "entry rejected: risk exceeds 1.0% of account equity", risk
    return True, None, risk


def open_slot_count(open_positions=0, working_orders=0):
    return int(open_positions or 0) + int(working_orders or 0)


def check_max_positions(open_count, existing_max=None):
    limit = stricter_max_open(existing_max if existing_max is not None else MAX_OPEN_POSITIONS)
    if int(open_count or 0) >= limit:
        return False, "entry rejected: max open positions is " + str(limit)
    return True, None


def daily_loss_halted(start_equity, current_equity, existing_limit=None):
    start = _num(start_equity)
    current = _num(current_equity)
    if start is None or start <= 0 or current is None:
        return False, None
    change = (current - start) / start
    if change <= DAILY_LOSS_CIRCUIT_PCT + 1e-12:
        return True, "daily loss circuit breaker: equity is " + format(change * 100, ".2f") + "% vs start of day (limit -2.0%)"
    if existing_limit is not None:
        existing = _num(existing_limit)
        if existing is not None and change <= existing + 1e-12:
            return True, "daily loss stop: equity is " + format(change * 100, ".2f") + "% vs start of day"
    return False, None


def check_notional(equity, shares, entry):
    equity_n = _num(equity)
    price = _num(entry)
    count = int(shares or 0)
    if equity_n is None or equity_n <= 0 or price is None or price <= 0 or count <= 0:
        return False, "entry rejected: notional cannot be checked"
    notional = count * price
    if notional > equity_n * MAX_NOTIONAL_PCT + 1e-6:
        return False, "entry rejected: notional exceeds 25% of account equity"
    return True, None


def closes_of(bars):
    out = []
    for bar in bars or []:
        close = _bar_close(bar) if isinstance(bar, dict) else _num(bar)
        if close is None:
            return []
        out.append(close)
    return out


def sma(values, length):
    if not values or length <= 0 or len(values) < length:
        return None
    window = values[-length:]
    if any(_num(v) is None for v in window):
        return None
    return sum(float(v) for v in window) / float(length)


def wilder_rsi(closes, length=14):
    if not closes or len(closes) < length + 1:
        return None
    gains = 0.0
    losses = 0.0
    for index in range(1, length + 1):
        change = closes[index] - closes[index - 1]
        if change >= 0:
            gains += change
        else:
            losses -= change
    avg_gain = gains / length
    avg_loss = losses / length
    for index in range(length + 1, len(closes)):
        change = closes[index] - closes[index - 1]
        gain = change if change > 0 else 0.0
        loss = -change if change < 0 else 0.0
        avg_gain = (avg_gain * (length - 1) + gain) / length
        avg_loss = (avg_loss * (length - 1) + loss) / length
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def wilder_atr(bars, length=14):
    if not bars or len(bars) < length + 1:
        return None
    ranges = []
    prev_close = _bar_close(bars[0])
    if prev_close is None:
        return None
    for bar in bars[1:]:
        high = _bar_high(bar)
        low = _bar_low(bar)
        close = _bar_close(bar)
        if None in (high, low, close, prev_close):
            return None
        ranges.append(max(high - low, abs(high - prev_close), abs(low - prev_close)))
        prev_close = close
    if len(ranges) < length:
        return None
    atr = sum(ranges[:length]) / length
    for value in ranges[length:]:
        atr = (atr * (length - 1) + value) / length
    return atr


def _bar_session_date(bar):
    stamp = _bar_time(bar)
    if stamp is not None:
        return stamp.astimezone(EASTERN).date()
    if isinstance(bar, dict):
        raw = bar.get("barDate") or bar.get("date")
        if raw:
            try:
                return datetime.fromisoformat(str(raw)[:10]).date()
            except ValueError:
                return None
    return None


def session_close_reached(day, now=None):
    """True when that NYSE session's cash close has already printed."""
    moment = now or datetime.now(EASTERN)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=EASTERN)
    moment = moment.astimezone(EASTERN)
    if moment.date() > day:
        return True
    if moment.date() < day:
        return False
    close_minutes = 16 * 60
    try:
        import paper_settlement as settle

        if day in settle.nyse_early_closes(day.year):
            close_minutes = 13 * 60
    except Exception:
        pass
    return (moment.hour * 60 + moment.minute) >= close_minutes


def completed_daily_bars(bars, now=None):
    """Drop a bar dated the current session until that session has closed.

    Daily and weekly trend, ATR, and earnings returns must not read today's
    partial bar.
    """
    moment = now or datetime.now(EASTERN)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=EASTERN)
    moment = moment.astimezone(EASTERN)
    kept = []
    for bar in bars or []:
        day = _bar_session_date(bar)
        if day is None:
            kept.append(bar)
            continue
        if day > moment.date():
            continue
        if day == moment.date() and not session_close_reached(day, moment):
            continue
        kept.append(bar)
    return kept


def weekly_closes(bars):
    """Last daily close of each ISO week, oldest first. Needs dated bars."""
    weeks = []
    current = None
    last_close = None
    for bar in bars or []:
        close = _bar_close(bar)
        stamp = _bar_time(bar)
        if close is None:
            return []
        if stamp is None:
            continue
        key = stamp.isocalendar()[:2]
        if current is None:
            current = key
        if key != current:
            if last_close is not None:
                weeks.append(last_close)
            current = key
        last_close = close
    if last_close is not None:
        weeks.append(last_close)
    return weeks


def period_return(closes, sessions):
    if not closes or sessions <= 0 or len(closes) <= sessions:
        return None
    start = closes[-(sessions + 1)]
    end = closes[-1]
    if start is None or start == 0 or end is None:
        return None
    return end / start - 1.0


def indicators_from_bars(bars):
    """RSI, ATR, and moving averages computed only from the supplied bars."""
    closes = closes_of(bars)
    weekly = weekly_closes(bars)
    return {
        "rsi": wilder_rsi(closes) if closes else None,
        "atr": wilder_atr(bars) if bars else None,
        "sma20": sma(closes, DAILY_MA_DAYS),
        "sma10w": sma(weekly, WEEKLY_MA_WEEKS) if weekly else None,
        "last": closes[-1] if closes else None,
        "weekly_last": weekly[-1] if weekly else None,
        "ret21": period_return(closes, 21),
        "ret63": period_return(closes, 63),
        "closes": closes,
    }


def indicators_from_row(row):
    """Recompute RSI and averages from the row's close series. ATR stays missing without OHLC."""
    series = row.get("series") if isinstance(row, dict) else None
    closes = series.get("c") if isinstance(series, dict) else None
    if not isinstance(closes, list) or not closes:
        return {
            "rsi": None, "atr": None, "sma20": None, "sma10w": None,
            "last": _num(row.get("price")) if isinstance(row, dict) else None,
            "weekly_last": None, "ret21": None, "ret63": None, "closes": [],
        }
    clean = [_num(v) for v in closes]
    if any(v is None for v in clean):
        clean = []
    return {
        "rsi": wilder_rsi(clean) if clean else None,
        "atr": None,
        "sma20": sma(clean, DAILY_MA_DAYS) if clean else None,
        "sma10w": None,
        "last": clean[-1] if clean else None,
        "weekly_last": None,
        "ret21": period_return(clean, 21) if clean else None,
        "ret63": period_return(clean, 63) if clean else None,
        "closes": clean,
    }


def missing_indicator_reason(indicators, need_atr=True, need_weekly=True):
    if not isinstance(indicators, dict):
        return "indicator missing: no computed bar data"
    needed = [("rsi", "RSI"), ("sma20", "20-day average"), ("last", "last close")]
    if need_atr:
        needed.append(("atr", "ATR(14)"))
    if need_weekly:
        needed.extend([("sma10w", "10-week average"), ("weekly_last", "weekly close")])
    missing = [label for key, label in needed if _num(indicators.get(key)) is None]
    if missing:
        return "indicator missing: " + ", ".join(missing) + " could not be computed from bars"
    return None


def trends_disagree(indicators):
    """Weekly trend is last weekly close vs 10-week MA. Daily trend is last close vs 20-day MA.

    Disagree when one is above its average and the other is below. A missing
    average is handled by the indicator check, not here.
    """
    last = _num(indicators.get("last"))
    sma20 = _num(indicators.get("sma20"))
    weekly_last = _num(indicators.get("weekly_last"))
    sma10w = _num(indicators.get("sma10w"))
    if None in (last, sma20, weekly_last, sma10w):
        return False
    daily_up = last > sma20
    weekly_up = weekly_last > sma10w
    return daily_up != weekly_up


def trail_spy(stock_ind, spy_ind):
    """True when the stock's 21-session and 63-session returns both trail SPY."""
    s1 = _num((stock_ind or {}).get("ret21"))
    s3 = _num((stock_ind or {}).get("ret63"))
    p1 = _num((spy_ind or {}).get("ret21"))
    p3 = _num((spy_ind or {}).get("ret63"))
    if None in (s1, s3, p1, p3):
        return None
    return s1 < p1 and s3 < p3


def parse_earn_day(value):
    if not value:
        return None
    text = str(value).strip()[:10]
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        return None


def _prior_session(session_day):
    """Previous NYSE session, or the previous weekday if the calendar is unavailable."""
    try:
        import paper_settlement as settle

        prior = settle.previous_nyse_session(session_day)
        if prior is not None:
            return prior
    except Exception:
        pass
    prior = session_day - timedelta(days=1)
    while prior.weekday() >= 5:
        prior -= timedelta(days=1)
    return prior


def _earnings_after_close(timing):
    if timing is None:
        return None
    text = str(timing).strip().lower()
    if not text:
        return None
    if text in {"amc", "after close", "after-close", "after_close", "post", "postmarket", "after market close"}:
        return True
    if "after" in text and "close" in text:
        return True
    if text in {"bmo", "before open", "before-open", "before_open", "pre", "premarket"}:
        return False
    return None


def earnings_in_hold_window(earnings_date, session, hold_sessions, timing=None, prior_session=None):
    """True when earnings fall in the hold window, including the prior session's reaction day.

    A report after the close on the prior session makes `session` the reaction day.
    If the earnings data has no timing field, a report dated the prior session still blocks.
    """
    day = parse_earn_day(earnings_date)
    start = parse_earn_day(session)
    if day is None or start is None:
        return False
    end = start + timedelta(days=max(1, int(hold_sessions or 1)) * 2)
    if start <= day <= end:
        return True
    prior = parse_earn_day(prior_session) if prior_session else _prior_session(start)
    if prior is None or day != prior:
        return False
    after_close = _earnings_after_close(timing)
    if after_close is False:
        return False
    # After-close, or no timing field: treat the prior session as blocking.
    return True


def earnings_date_from_row(row):
    """Point-in-time earnings date already on the row, if the scan stored one."""
    if not isinstance(row, dict):
        return None
    for key in ("earningsSoon", "earningsDate", "nextEarnings"):
        found = parse_earn_day(row.get(key))
        if found:
            return found.isoformat()
    facts = row.get("facts") if isinstance(row.get("facts"), dict) else {}
    found = parse_earn_day(facts.get("earningsSoon"))
    if found:
        return found.isoformat()
    flags = row.get("flags") or []
    if any("earnings" in str(flag).lower() for flag in flags):
        return "flagged"
    if row.get("earningsRecent") is True:
        return "recent"
    return None


def shrink_for_gap(shares, entry, stop, atr, equity, side="long"):
    """Shrink shares so a 1x ATR(14) gap past the stop stays inside the 1% cap."""
    qty = int(shares or 0)
    distance = stop_distance(entry, stop)
    atr_n = _num(atr)
    equity_n = _num(equity)
    if qty < 1 or distance is None or atr_n is None or atr_n < 0 or equity_n is None or equity_n <= 0:
        return 0, "indicator missing: ATR(14) could not be computed from bars"
    loss_per_share = distance + GAP_ATR_MULTIPLE * atr_n
    if loss_per_share <= 0:
        return 0, "entry rejected: gap-through-stop distance is not positive"
    cap = equity_n * MAX_RISK_PER_TRADE_PCT
    fitted = int(math.floor(cap / loss_per_share))
    if fitted < 1:
        return 0, "entry rejected: gap-through-stop loss exceeds 1.0% even at 1 share"
    if fitted < qty:
        return fitted, "shares shrunk so a 1x ATR gap past the stop stays inside the 1% risk cap"
    return qty, None


def invalidation_on_losing_side(entry, invalidation, side="long"):
    entry_n = _num(entry)
    inv = _num(invalidation)
    if entry_n is None or inv is None or inv <= 0:
        return False
    side = str(side or "long").lower()
    if side in {"short", "sell"}:
        return inv > entry_n
    return inv < entry_n


def thesis_and_invalidation(setup, side, structural_level, entry):
    """One-line thesis and the setup's structural invalidation. Never a fixed percent."""
    level = _num(structural_level)
    side_l = str(side or "long").lower()
    name = str(setup or "setup")
    if side_l in {"short", "sell"}:
        thesis = name + " short: structure fails if price reclaims " + (format(level, ".4f") if level else "the setup high")
    else:
        thesis = name + " long: structure holds while price stays above " + (format(level, ".4f") if level else "the setup low")
    return thesis, level


def bear_case_for(setup, side, invalidation):
    level = _num(invalidation)
    shown = format(level, ".2f") if level else "the structural level"
    if str(side or "long").lower() in {"short", "sell"}:
        return "Most likely loss: a squeeze back through " + shown + " stops the short out within the week."
    return "Most likely loss: price loses " + shown + " and the stop is hit within the week."


def validate_pre_order(
    *,
    ticker,
    side,
    shares,
    allowed_tickers=None,
    long_only=False,
    max_shares=None,
    open_count=0,
    existing_max_open=None,
):
    """Hard reject before a paper order is simulated."""
    symbol = str(ticker or "").strip().upper()
    if not symbol:
        return False, "order rejected: ticker is missing"
    if allowed_tickers is not None:
        allowed = {str(item).strip().upper() for item in allowed_tickers}
        if symbol not in allowed:
            return False, "order rejected: ticker is not on the allowed list"
    side_l = str(side or "").lower()
    if side_l not in {"long", "buy", "short", "sell"}:
        return False, "order rejected: direction is missing"
    if long_only and side_l in {"short", "sell"}:
        return False, "order rejected: short is not allowed in this long-only book"
    qty = int(shares or 0)
    if qty < 1:
        return False, "order rejected: size is missing or rounds to 0 shares"
    if max_shares is not None and qty > int(max_shares):
        return False, "order rejected: size exceeds the allowed share count"
    ok, why = check_max_positions(open_count, existing_max_open)
    if not ok:
        return False, why.replace("entry rejected", "order rejected")
    return True, None


def check_averaging_and_reentry(
    *,
    ticker,
    side,
    last_price,
    open_positions=None,
    closed_symbols_today=None,
):
    symbol = str(ticker or "").strip().upper()
    closed = {str(item).strip().upper() for item in (closed_symbols_today or [])}
    if symbol in closed:
        return False, "order rejected: no re-entry in a symbol closed earlier this session"
    last = _num(last_price)
    for position in open_positions or []:
        if not isinstance(position, dict):
            continue
        if str(position.get("symbol") or "").strip().upper() != symbol:
            continue
        entry = _num(position.get("entry", position.get("entryPrice")))
        pos_side = str(position.get("side") or "long").lower()
        if entry is None or last is None:
            return False, "order rejected: cannot tell whether the open position is in profit"
        in_profit = last > entry if pos_side in {"long", "buy"} else last < entry
        if not in_profit:
            return False, "order rejected: no averaging down; adds only when the open position is in profit"
        if str(side or "").lower() != pos_side and not (
            str(side or "").lower() in {"buy", "long"} and pos_side in {"buy", "long"}
        ):
            return False, "order rejected: add direction does not match the open position"
    return True, None


def evaluate_new_entry(
    *,
    ticker,
    side="long",
    entry=None,
    stop=None,
    proposed_stop=None,
    target=None,
    shares=0,
    equity=None,
    start_equity=None,
    current_equity=None,
    open_count=0,
    existing_max_open=None,
    existing_risk_pct=None,
    existing_daily_loss_pct=None,
    data_ok=True,
    data_reason=None,
    entry_type="LIMIT",
    existing_block=None,
    timestamp=None,
    day=None,
    log=True,
    thesis=None,
    invalidation_price=None,
    bear_case=None,
    setup=None,
    allowed_tickers=None,
    long_only=False,
    max_shares=None,
    last_price=None,
    open_positions=None,
    closed_symbols_today=None,
    indicators=None,
    spy_indicators=None,
    earnings_date=None,
    hold_sessions=1,
    session=None,
    require_indicators=False,
):
    """Apply additional guardrails after existing gates. Logs every evaluation.

    existing_block is the reason an existing gate already refused the entry.
    That reason wins, so this layer cannot reopen a closed gate.
    """
    side_l = str(side or "long").lower()
    decision_side = "SELL" if side_l in {"short", "sell"} else "BUY"
    rationale = ""
    data_passed = bool(data_ok)
    allowed = False
    risk = 0.0
    qty = int(shares or 0)
    stop_px = _num(stop) or 0.0
    target_px = _num(target) or 0.0
    thesis_text = thesis
    inv = invalidation_price if invalidation_price is not None else stop
    bear = bear_case

    def finish(decision, why, passed=None, keep_qty=0):
        record = decision_record(
            decision=decision,
            ticker=ticker,
            shares=keep_qty,
            entry_type=entry_type,
            stop_loss=stop_px,
            take_profit=target_px,
            risk_dollars=risk if decision in {"BUY", "SELL"} else 0.0,
            rationale=why,
            data_checks_passed=data_passed if passed is None else passed,
            timestamp=timestamp,
            thesis=thesis_text,
            invalidation_price=inv if inv is not None else 0.0,
            bear_case=bear,
        )
        if log:
            append_decision(record, day=day)
        record["_allowed"] = decision in {"BUY", "SELL"} and keep_qty > 0
        record["_shares"] = keep_qty
        return record

    if not data_ok:
        return finish("NO_TRADE", data_reason or "market data failed checks", passed=False)
    if existing_block:
        return finish("NO_TRADE", str(existing_block))

    ok, why = require_stop(entry, stop, side_l)
    if not ok:
        return finish("NO_TRADE", why)
    if proposed_stop is not None and stop_was_tightened(entry, stop, proposed_stop, side_l):
        return finish("NO_TRADE", "stop tightening rejected: size must use the structural stop as given")

    if thesis_text is None or not str(thesis_text).strip() or inv is None:
        built_thesis, built_inv = thesis_and_invalidation(setup or "setup", side_l, stop, entry)
        if thesis_text is None or not str(thesis_text).strip():
            thesis_text = built_thesis
        if inv is None:
            inv = built_inv
    if not str(thesis_text or "").strip():
        return finish("NO_TRADE", "order rejected: BUY thesis is missing")
    if not invalidation_on_losing_side(entry, inv, side_l):
        return finish("NO_TRADE", "order rejected: invalidation_price is missing or not on the losing side of entry")
    if not bear:
        bear = bear_case_for(setup or "setup", side_l, inv)

    ok, why = validate_pre_order(
        ticker=ticker,
        side=side_l,
        shares=qty,
        allowed_tickers=allowed_tickers,
        long_only=long_only,
        max_shares=max_shares,
        open_count=open_count,
        existing_max_open=existing_max_open,
    )
    if not ok:
        return finish("NO_TRADE", why)

    ok, why = check_averaging_and_reentry(
        ticker=ticker,
        side=side_l,
        last_price=last_price if last_price is not None else entry,
        open_positions=open_positions,
        closed_symbols_today=closed_symbols_today,
    )
    if not ok:
        return finish("NO_TRADE", why)

    if require_indicators or indicators is not None:
        missing = missing_indicator_reason(indicators or {}, need_atr=True, need_weekly=True)
        if missing:
            return finish("NO_TRADE", missing, passed=False)
        if trends_disagree(indicators):
            return finish("NO_TRADE", "weekly and daily trends disagree: close vs 10-week average and vs 20-day average")

    earn = earnings_date
    earn_timing = None
    if isinstance(earnings_date, dict):
        earn_timing = earnings_date.get("timing") or earnings_date.get("time")
        earn = earnings_date.get("date") or earnings_date.get("earningsDate")
    if earn in {"flagged", "recent"} or earnings_in_hold_window(earn, session or day, hold_sessions, timing=earn_timing):
        trails = trail_spy(indicators, spy_indicators)
        extra = ""
        if trails is True:
            extra = "; stock trails SPY over both 1 and 3 months"
        # Default is NO_TRADE until after the report. The repo has no stored
        # historical earnings-day move series to size against.
        return finish("NO_TRADE", "earnings in the expected hold window: NO_TRADE until after the report" + extra)

    halted, halt_why = daily_loss_halted(
        start_equity if start_equity is not None else equity,
        current_equity if current_equity is not None else equity,
        existing_daily_loss_pct,
    )
    if halted:
        return finish("NO_TRADE", halt_why)

    atr = None if not isinstance(indicators, dict) else indicators.get("atr")
    if atr is not None:
        qty, shrink_why = shrink_for_gap(qty, entry, stop, atr, equity, side_l)
        if qty < 1:
            return finish("NO_TRADE", shrink_why or "entry rejected: gap-through-stop size rounds to 0 shares")
        if shrink_why:
            rationale = shrink_why

    ok, why, risk = check_risk_per_trade(equity, qty, entry, stop, existing_risk_pct)
    if not ok:
        return finish("NO_TRADE", why)
    ok, why = check_notional(equity, qty, entry)
    if not ok:
        return finish("NO_TRADE", why)
    if qty < 1:
        return finish("NO_TRADE", "entry rejected: size rounds to 0 shares")

    allowed = True
    risk = risk_dollars_of(qty, entry, stop)
    why = rationale or "guardrails passed"
    if bear:
        why = why + " | bear_case: " + bear
    record = finish(decision_side, why, keep_qty=qty)
    record["_allowed"] = allowed
    record["_shares"] = qty
    return record


def pearson(xs, ys):
    if not xs or not ys or len(xs) != len(ys) or len(xs) < 3:
        return None
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if dx == 0 or dy == 0:
        return None
    return num / (dx * dy)


def concentration_check(positions, spy_closes=None, closes_by_symbol=None):
    """Name the single biggest concentration risk among open positions."""
    rows = [p for p in (positions or []) if isinstance(p, dict) and p.get("symbol")]
    if not rows:
        return {"biggestRisk": None, "detail": "No open positions."}
    sectors = {}
    for position in rows:
        sector = str(position.get("sector") or "Unknown")
        sectors.setdefault(sector, []).append(position["symbol"])
    crowded = max(sectors.items(), key=lambda item: (len(item[1]), item[0]))
    spy_rets = None
    if spy_closes and len(spy_closes) > CORR_LOOKBACK:
        spy_rets = [
            spy_closes[i] / spy_closes[i - 1] - 1.0
            for i in range(len(spy_closes) - CORR_LOOKBACK, len(spy_closes))
            if spy_closes[i - 1]
        ]
    high_corr = []
    if spy_rets and closes_by_symbol:
        for position in rows:
            closes = closes_by_symbol.get(position["symbol"]) or []
            if len(closes) <= CORR_LOOKBACK:
                continue
            rets = [
                closes[i] / closes[i - 1] - 1.0
                for i in range(len(closes) - CORR_LOOKBACK, len(closes))
                if closes[i - 1]
            ]
            corr = pearson(rets, spy_rets) if len(rets) == len(spy_rets) else None
            if corr is not None and corr >= HIGH_SPY_CORR:
                high_corr.append((position["symbol"], round(corr, 3)))
    if len(crowded[1]) >= 2:
        detail = (
            "Biggest risk: "
            + str(len(crowded[1]))
            + " positions share sector "
            + crowded[0]
            + " ("
            + ", ".join(crowded[1])
            + ")."
        )
        return {"biggestRisk": "sector:" + crowded[0], "detail": detail, "highSpyCorr": high_corr}
    if high_corr:
        names = ", ".join(symbol + " (" + str(corr) + ")" for symbol, corr in high_corr)
        return {
            "biggestRisk": "spy-correlation",
            "detail": "Biggest risk: positions highly correlated with SPY: " + names + ".",
            "highSpyCorr": high_corr,
        }
    return {
        "biggestRisk": "single-name",
        "detail": "Biggest risk: " + rows[0]["symbol"] + " is the open concentration; no shared sector and no high SPY correlation computed.",
        "highSpyCorr": high_corr,
    }


def average_loss_flag(trades):
    """Flag when average loss is more than 2x average win. Uses absolute P&L."""
    wins = []
    losses = []
    for trade in trades or []:
        if not isinstance(trade, dict):
            continue
        pnl = _num(trade.get("pnl", trade.get("realizedPnlUsd", trade.get("realizedPnl"))))
        if pnl is None:
            continue
        if pnl > 0:
            wins.append(pnl)
        elif pnl < 0:
            losses.append(abs(pnl))
    if not wins or not losses:
        return {"flag": False, "avgWin": None if not wins else round(sum(wins) / len(wins), 4),
                "avgLoss": None if not losses else round(sum(losses) / len(losses), 4),
                "detail": "Average loss vs average win is not flagged: need at least one win and one loss."}
    avg_win = sum(wins) / len(wins)
    avg_loss = sum(losses) / len(losses)
    flagged = avg_loss > AVG_LOSS_TO_WIN * avg_win
    detail = (
        "Average loss "
        + format(avg_loss, ".2f")
        + " vs average win "
        + format(avg_win, ".2f")
        + ("; FLAG: average loss > 2x average win." if flagged else ".")
    )
    return {
        "flag": flagged,
        "avgWin": round(avg_win, 4),
        "avgLoss": round(avg_loss, 4),
        "detail": detail,
    }
