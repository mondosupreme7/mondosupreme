#!/usr/bin/env python3
"""Settle the small-cap paper ledger. Reuses paper_settlement fill and cost logic.

Paper / simulated book only. Own invocation:

    python3 scripts/smallcap_settlement.py

Never reads or writes stocks/paper/ledger.json. While rules.json or the
ledger has active: false, this script writes nothing.

Halt and delist (gap 7)
    A zero-volume session, or a missing bar while the name is not confirmed
    delisted, is a suspected halt. Free sources are the Yahoo daily chart and
    Alpaca SIP daily bars. A fill, stop, target, or time stop is never assumed
    inside a halt. After MISSING_BARS_GAP_SESSIONS (5) with no usable bars, or
    on a confirmed delist, the position exits at the last valid price at the
    2x-stress cost (or 1.00%/side if there is no valid cost). The trade is
    flagged costEstimated and delistExit. The time stop still fires on the
    first tradable session after a halt.
    New entries stay held when S&P membership or small-cap cost inputs are
    missing. Exits are never held for a missing cost.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import urllib.parse
from decimal import Decimal
from pathlib import Path

import paper_settlement as settle
import smallcap_book as booklib
import spread_cost
import swing_fill_price

MISSING_BARS_GAP_SESSIONS = booklib.MISSING_BARS_GAP_SESSIONS


def _publish_fill_noop(*_args, **_kwargs):
    """Small-cap fills stay off the swing buy feed."""
    return None


def session_status(symbol, day, bars, meta=None):
    """Return halt / delist / tradable for one symbol on one session."""
    meta = meta or {}
    info = meta.get(symbol) if isinstance(meta.get(symbol), dict) else {}
    confirmed = bool(info.get("delisted") or info.get("confirmedDelisted"))
    series = (bars or {}).get(symbol) if isinstance(bars, dict) else None
    raw = booklib.session_bar(series, day)
    usable = booklib.usable_ohlc(raw, symbol, day) if raw is not None else None
    if confirmed:
        return {
            "confirmedDelisted": True,
            "halted": False,
            "tradable": False,
            "bar": None,
            "reason": "confirmed delisted",
        }
    if usable is None or booklib.is_zero_volume(usable):
        why = "zero-volume session" if usable is not None else "missing bar"
        return {
            "confirmedDelisted": False,
            "halted": True,
            "tradable": False,
            "bar": None,
            "reason": why,
        }
    return {
        "confirmedDelisted": False,
        "halted": False,
        "tradable": True,
        "bar": usable,
        "reason": "",
    }


def _mark_halt(record, day, reason):
    record["halted"] = True
    record["haltReason"] = reason
    record["haltSession"] = day.isoformat()
    record["suspectedHalt"] = True


def _clear_halt(record):
    record.pop("halted", None)
    record.pop("haltReason", None)
    record.pop("haltSession", None)
    record.pop("suspectedHalt", None)


def _gap_count(record):
    try:
        return int(record.get("missingBarSessions") or 0)
    except (TypeError, ValueError):
        return 0


def _last_valid_price_cents(position, bars, day):
    series = (bars or {}).get(position.get("symbol")) or {}
    _found_day, bar = booklib.last_valid_bar(series, before_day=day)
    if bar is not None:
        return settle.to_cents(bar["close"])
    for key in ("lastValidPrice", "mark", "entryPrice"):
        if position.get(key) not in (None, ""):
            return settle.to_cents(position[key])
    raise settle.SettlementError("no last valid price for " + str(position.get("symbol")))


def record_delist_exit(book, position, day, stamp, price, cash, rate, reason, gap_sessions):
    """Exit at the last valid price. Never uses a halt bar as a fill."""
    entry = settle.to_cents(position["entryPrice"])
    shares = settle.shares_of(position)
    gross_proceeds = settle.cash_for(shares, price)
    exit_cost = settle.leg_cost_cents(gross_proceeds, Decimal(str(rate)))
    entry_cost = settle.to_cents(position.get("entryCostUsd") or 0)
    proceeds = gross_proceeds - exit_cost
    gross = gross_proceeds - settle.cash_for(shares, entry)
    realized = gross - entry_cost - exit_cost
    percent, _text = settle.fmt_pct(realized, settle.cash_for(shares, entry) + entry_cost)
    book["openPositions"] = [item for item in book.get("openPositions") or [] if item is not position]
    cash += proceeds
    equity = cash + settle.market_cents(book)
    trade = {
        "id": position["id"],
        "symbol": position["symbol"],
        "side": "long",
        "shares": settle.share_count(position),
        "entryAt": position.get("entryAt"),
        "entryPrice": position["entryPrice"],
        "stop": position.get("stop"),
        "target": position.get("target"),
        "exitAt": stamp,
        "exitPrice": settle.from_cents(price),
        "exitReason": "delist",
        "realizedPnlUsd": settle.from_cents(realized),
        "realizedPnlPct": percent,
        "cashAfter": settle.from_cents(cash),
        "equityAfter": settle.from_cents(equity),
        "reason": "Delist or long gap. Exit at the last valid price. Not a halt fill.",
        "costEstimated": True,
        "costEstimateReason": reason,
        "delistExit": True,
        "grossPnlUsd": settle.from_cents(gross),
        "costUsd": settle.from_cents(entry_cost + exit_cost),
        "costPerSidePct": float(Decimal(str(rate)) * 100),
    }
    if position.get("ruleId"):
        trade["ruleId"] = position["ruleId"]
    if position.get("bookPctAtEntry") is not None:
        trade["bookPctAtEntry"] = position["bookPctAtEntry"]
    book.setdefault("closedTrades", []).append(trade)
    settle.append_event(book, {
        "at": stamp,
        "session": day.isoformat(),
        "type": "exit",
        "symbol": trade["symbol"],
        "orderId": trade["id"],
        "ruleId": position.get("ruleId"),
        "exitReason": "delist",
        "price": trade["exitPrice"],
        "shares": trade["shares"],
        "costEstimated": True,
        "costEstimateReason": reason,
        "delistExit": True,
        "missingBarSessions": gap_sessions,
        "detail": (
            "Delist or long-gap exit for "
            + str(trade["shares"])
            + " shares of "
            + trade["symbol"]
            + " at last valid price "
            + settle.fmt_price(price)
            + ". Cost "
            + settle.fmt_money(exit_cost)
            + " ("
            + f"{float(Decimal(str(rate)) * 100):g}"
            + "% per side, 2x stress or 1.00% fallback). "
            + reason
            + ". Paper exit only. No fill was assumed inside a halt."
        ),
    })
    print(
        "smallcap delistExit "
        + trade["symbol"]
        + " "
        + day.isoformat()
        + " lastValid="
        + settle.fmt_price(price)
        + " costEstimated=true",
        flush=True,
    )
    return cash


def _normalized_bar(bar, symbol, day):
    return settle.normalize_bar(bar, symbol, day)


def apply_smallcap_session(book, day, bars, meta=None):
    if settle.already_marked(book, day):
        return
    stamp = settle.session_stamp(day)
    cash = settle.cash_on_hand(book)
    session_start_cash = cash
    filled_from_above = {}
    gap_limit = booklib.gap_sessions_limit(book)
    meta = meta or (bars or {}).get("_meta") or {}

    for order in list(settle.orders_for_session(book, day)):
        settle.require_working_buy(order)
        if day < settle.parse_day(order["firstEligibleSession"]):
            continue
        symbol = order["symbol"]
        order_key = settle.order_record_key(order)
        if settle.record_settled_session(book, order_key, day):
            continue
        status = session_status(symbol, day, bars, meta)
        if status["halted"] or status["confirmedDelisted"]:
            # Never assume a fill inside a halt or after a delist.
            latest = settle.working_record_for(book, order.get("id")) or order
            _mark_halt(latest, day, status["reason"] or "suspected halt")
            window = settle.rule_int(order, book, "fillWindowTradingDays", "fillWindowTradingDays", 5)
            if settle.session_count(settle.parse_day(order["firstEligibleSession"]), day) >= window:
                settle.apply_expiry(book, order, day, stamp, window)
            settle.mark_record_settled_session(book, order_key, day)
            continue
        bar = _normalized_bar(status["bar"], symbol, day)
        window = settle.rule_int(order, book, "fillWindowTradingDays", "fillWindowTradingDays", 5)
        if settle.is_next_open_order(order):
            limit = None
            price = bar["open"]
        else:
            limit = settle.to_cents(order["limitPrice"])
            price = swing_fill_price.limit_fill_price(bar, limit)
        if price is not None:
            rate, cost_info = settle.cost_for_record(book, order, day, bars, price, settle.shares_of(order))
            if rate is None:
                if settle.session_count(settle.parse_day(order["firstEligibleSession"]), day) >= window:
                    settle.apply_expiry(book, order, day, stamp, window)
                settle.mark_record_settled_session(book, order_key, day)
                continue
            fill_order = order
            fits = settle.fit_shares_to_cash(settle.shares_of(order), price, rate, cash)
            if fits < 1:
                if settle.session_count(settle.parse_day(order["firstEligibleSession"]), day) >= window:
                    settle.apply_expiry(book, order, day, stamp, window)
                settle.mark_record_settled_session(book, order_key, day)
                continue
            whole = settle.shares_of(order) == settle.shares_of(order).to_integral_value()
            if fits != settle.share_count(order):
                fill_order = dict(order, shares=fits, costTrimmedFromShares=settle.share_count(order))
            equity_before = cash + settle.market_cents(book)
            remaining = settle.shares_of(order) - Decimal(str(fits))
            held = settle.open_position_for(book, order.get("id"))
            held_before = held is not None
            if held_before and settle.position_exits_on_bar(held, book, bar, day):
                settle.mark_record_settled_session(book, order_key, day)
                continue
            if whole and remaining > 0:
                spent, position = settle.apply_partial_fill(
                    book, order, bar, day, stamp, price, rate, int(fits), int(remaining), cost_info
                )
                if settle.session_count(settle.parse_day(order["firstEligibleSession"]), day) >= window:
                    settle.apply_expiry(book, settle.settle_latest(book, order["id"]), day, stamp, window)
            else:
                spent, position = settle.apply_fill(book, fill_order, bar, day, stamp, price, rate, cost_info)
            if order.get("ruleId"):
                position["ruleId"] = order["ruleId"]
                filled = book["workingOrders"][-1]
                if filled.get("id") == order.get("id"):
                    filled["ruleId"] = order["ruleId"]
            position["lastValidPrice"] = settle.from_cents(price)
            position["missingBarSessions"] = 0
            _clear_halt(position)
            cash -= spent + settle.leg_cost_cents(spent, rate)
            settle.require_fill_cash(cash, session_start_cash)
            if equity_before > 0:
                position["bookPctAtEntry"] = settle.book_percent(spent, equity_before)
            filled_from_above[position["id"]] = (
                (not held_before) and limit is not None and bar["open"] > limit
            )
            settle.mark_record_settled_session(book, order_key, day)
        elif settle.session_count(settle.parse_day(order["firstEligibleSession"]), day) >= window:
            settle.apply_expiry(book, order, day, stamp, window)
            settle.mark_record_settled_session(book, order_key, day)
        else:
            settle.mark_record_settled_session(book, order_key, day)

    for position in list(book.get("openPositions") or []):
        settle.require_long(position)
        symbol = position["symbol"]
        position_key = settle.position_record_key(position)
        if settle.record_settled_session(book, position_key, day):
            continue
        status = session_status(symbol, day, bars, meta)
        gap = _gap_count(position)
        if status["confirmedDelisted"] or status["halted"]:
            gap += 1
            position["missingBarSessions"] = gap
            _mark_halt(position, day, status["reason"] or "suspected halt")
            settle.append_event(book, {
                "at": stamp,
                "session": day.isoformat(),
                "type": "halt",
                "symbol": symbol,
                "orderId": position.get("id"),
                "ruleId": position.get("ruleId"),
                "halted": True,
                "suspectedHalt": not status["confirmedDelisted"],
                "confirmedDelisted": status["confirmedDelisted"],
                "detail": (
                    "Suspected halt or delist on "
                    + day.isoformat()
                    + " for "
                    + symbol
                    + " ("
                    + (status["reason"] or "halt")
                    + "). No fill assumed. missingBarSessions="
                    + str(gap)
                    + "."
                ),
            })
            if status["confirmedDelisted"] or gap >= gap_limit:
                price = _last_valid_price_cents(position, bars, day)
                rate, reason = booklib.delist_exit_rate(position)
                cash = record_delist_exit(
                    book, position, day, stamp, price, cash, rate, reason, gap
                )
                settle.cancel_remainder_after_exit(book, position, day, stamp)
            settle.mark_record_settled_session(book, position_key, day)
            continue
        bar = _normalized_bar(status["bar"], symbol, day)
        _clear_halt(position)
        position["missingBarSessions"] = 0
        position["lastValidPrice"] = settle.from_cents(bar["close"])
        from_above = filled_from_above.get(position["id"], False)
        reason, price = settle.exit_fill(
            bar, settle.to_cents(position["stop"]), settle.to_cents(position["target"]), from_above
        )
        filled_on = settle.parse_day(position.get("filledOn") or position.get("entryAt"))
        # Time stop counts NYSE sessions, including halt days, and fires on
        # the first tradable session on or after the due date.
        if reason is None and settle.session_count(filled_on, day) >= settle.hold_days_for(position, book):
            reason, price = "time", bar["close"]
        if reason is None:
            settle.mark_position(position, bar["close"], stamp)
            settle.mark_record_settled_session(book, position_key, day)
            continue
        exit_rate = None
        exit_info = None
        members = settle._SP500_MEMBERS if settle._SETTLE_PATH_ACTIVE else None
        membership = spread_cost.membership_status(position, book, members)
        large_cap_exit = (
            position.get("costPath") == "large-cap"
            or membership == "member"
            or (membership == "unknown" and position.get("costPath") != "small-cap")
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
            exit_rate, exit_info, estimated, estimate_reason = settle.conservative_exit_cost(
                book, position, day, bars, price, settle.shares_of(position)
            )
            if estimated:
                exit_info["costEstimated"] = True
                exit_info["costEstimateReason"] = estimate_reason
        cash = settle.record_exit(
            book, position, day, stamp, reason, price, bar, from_above, cash,
            exit_rate=exit_rate, cost_info=exit_info,
        )
        if exit_info and exit_info.get("costEstimated"):
            book["events"][-1]["costEstimated"] = True
            book["events"][-1]["costEstimateReason"] = exit_info.get("costEstimateReason")
            if book.get("closedTrades"):
                book["closedTrades"][-1]["costEstimated"] = True
                book["closedTrades"][-1]["costEstimateReason"] = exit_info.get("costEstimateReason")
        if book.get("closedTrades") and position.get("ruleId"):
            book["closedTrades"][-1]["ruleId"] = position["ruleId"]
        settle.cancel_remainder_after_exit(book, position, day, stamp)
        settle.mark_record_settled_session(book, position_key, day)

    complete = settle.session_records_complete(book, day)
    settle.write_balances(book, cash, stamp, day, write_mark=complete)


def settle_smallcap_book(book, bars, now, meta=None):
    """Return a new book and the session dates applied. The input is not mutated."""
    book = copy.deepcopy(book)
    applied = []
    due = settle.sessions_due(book, now)
    original_publish = settle.publish_fill
    settle.publish_fill = _publish_fill_noop
    settle._SETTLE_PATH_ACTIVE = True
    try:
        for day in due:
            if settle.already_marked(book, day):
                continue
            apply_smallcap_session(book, day, bars, meta=meta)
            applied.append(day.isoformat())
            if not settle.already_marked(book, day):
                break
        if due:
            settle.prune_settled_record_sessions(book, due[-1])
    finally:
        settle.publish_fill = original_publish
        settle._SETTLE_PATH_ACTIVE = False
    return book, applied


def yahoo_delist_probe(opener, symbol):
    """Read the Yahoo chart. Returns (bars, confirmed_delisted)."""
    url = settle.CHART.format(symbol=urllib.parse.quote(symbol, safe=""))
    try:
        payload = json.loads(settle.read_chart(opener, url))
    except (settle.SettlementError, json.JSONDecodeError, TypeError, ValueError):
        return None, False
    error = ((payload.get("chart") or {}).get("error") or {}) if isinstance(payload, dict) else {}
    description = str(error.get("description") or error.get("code") or "").lower()
    if "delist" in description or "no data found" in description:
        return {}, True
    try:
        return settle.yahoo_daily_bars(opener, symbol), False
    except settle.SettlementError:
        return None, False


def fetch_smallcap_bars(symbols, now, fetch=None):
    """Yahoo-first bars merged with Alpaca SIP. Records delist flags in meta."""
    import urllib.request

    meta = {}
    found = {}
    if fetch is not None:
        fetched = fetch(symbols) or {}
        meta = fetched.pop("_meta", {}) if isinstance(fetched, dict) else {}
        return fetched, meta
    opener = urllib.request.build_opener()
    for symbol in symbols:
        yahoo_bars, delisted = yahoo_delist_probe(opener, symbol)
        alpaca_bars = None
        try:
            alpaca_bars = settle.fetch_alpaca_sip_symbol(symbol, now)
        except settle.SettlementError:
            alpaca_bars = None
        merged = booklib.merge_source_bars(yahoo_bars or {}, alpaca_bars or {})
        if merged:
            found[symbol] = merged
        meta[symbol] = {
            "delisted": bool(delisted),
            "yahoo": bool(yahoo_bars),
            "alpacaSip": bool(alpaca_bars),
        }
        source = "yahoo+alpaca_sip" if yahoo_bars and alpaca_bars else (
            "alpaca_sip" if alpaca_bars else ("yahoo" if yahoo_bars else "none")
        )
        print("smallcap source " + symbol + " " + source, flush=True)
    return found, meta


def settle_path(path, now, fetch=None, rules_path=None):
    path = Path(path)
    if path.resolve() == booklib.SWING_LEDGER.resolve():
        raise settle.SettlementError("small-cap settlement refuses the swing ledger")
    rules = booklib.load_rules(rules_path)
    original = path.read_text(encoding="utf-8")
    book = json.loads(original)
    if not booklib.book_is_active(rules, book):
        print("Small-cap book is inactive. Settled nothing. Ledger not written.")
        return 0
    due = settle.sessions_due(book, now)
    if not due:
        print("No completed NYSE session to settle.")
        return 0
    symbols = settle.symbols_in_play(book)
    bars, meta = fetch_smallcap_bars(symbols, now, fetch=fetch) if symbols else ({}, {})
    members = None
    try:
        members = spread_cost.load_sp500_symbols()
    except Exception:
        members = None
    settle.set_sp500_members(members)
    try:
        updated, applied = settle_smallcap_book(book, bars, now, meta=meta)
    finally:
        settle.set_sp500_members(None)
    text = settle.dumps(updated)
    if text == original:
        print("Small-cap ledger unchanged.")
        return 0
    settle.atomic_write(path, text)
    if applied:
        print("Settled small-cap " + ", ".join(applied) + ".")
    balances = updated.get("balances") or {}
    print(
        "Small-cap equity "
        + str(balances.get("equity"))
        + ", cash "
        + str(balances.get("cash"))
        + "."
    )
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Settle the small-cap paper book. Inactive by default.")
    parser.add_argument("--ledger", default=str(booklib.DEFAULT_LEDGER))
    parser.add_argument("--rules", default=str(booklib.DEFAULT_RULES))
    parser.add_argument("--now", default="", help="ISO datetime with a timezone.")
    args = parser.parse_args(argv)
    now = settle.parse_now(args.now) if args.now else settle.eastern_now()
    try:
        return settle_path(Path(args.ledger), now, rules_path=args.rules)
    except (OSError, json.JSONDecodeError, settle.SettlementError) as error:
        print("Small-cap settlement failed (" + str(error).splitlines()[0][:200] + "). Ledger not written.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
