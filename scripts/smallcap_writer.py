#!/usr/bin/env python3
"""Turn passing small-cap rule signals into working paper orders.

Paper / simulated book only. Writes stocks/paper/smallcap/ledger.json.
Never writes the swing ledger, never calls record_picks, and never places a
live order.

While rules.json or the ledger has active: false, this script writes nothing.
Rules come from stocks/paper/smallcap/rules.json and are empty by default.

Each new entry:
    - uses the #472 cost model and ADV cap, with spread cost on non-S&P names
    - requires prior close >= $5 and 20-day median dollar volume >= $5M
      unless the rule overrides those floors
    - is a next-open or limit order
    - carries a per-rule hold of 1-10 sessions as the time stop
    - is sized in whole shares within cash, using size_paper_order
    - is held when S&P membership or cost inputs are missing
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import paper_settlement as settle
import smallcap_book as booklib
import spread_cost

SWING_LEDGER = booklib.SWING_LEDGER
_MEMBERS_UNSET = object()


def _entry_type(signal, rule, rules_doc):
    raw = (
        (signal or {}).get("entryType")
        or (signal or {}).get("orderType")
        or (rule or {}).get("entryType")
        or ((rules_doc or {}).get("defaults") or {}).get("entryType")
        or "next-open"
    )
    text = str(raw).strip().lower()
    if text in settle.NEXT_OPEN_TYPES or text in {"next-open", "next_open"}:
        return "next-open"
    if text in {"limit", "buy-limit", "buy_limit"}:
        return "limit"
    return None


def _signal_day(signal, now):
    raw = (signal or {}).get("signalDate") or (signal or {}).get("date")
    if raw:
        return settle.parse_day(raw)
    return settle.last_closed_session(now) or now.date()


def _already_working(book, symbol, rule_id):
    for order in settle.working_orders(book):
        if order.get("symbol") == symbol and order.get("ruleId") == rule_id:
            return True
    for position in book.get("openPositions") or []:
        if isinstance(position, dict) and position.get("symbol") == symbol:
            return True
    return False


def evaluate_signal(signal, rule, rules_doc, book, bars, members, now):
    """Return (order or None, hold_reason). Does not write."""
    symbol = str((signal or {}).get("symbol") or "").strip().upper()
    if not symbol:
        return None, "signal missing symbol"
    if rule is None:
        return None, "unknown rule"
    hold = booklib.hold_sessions_for(rule, rules_doc, book)
    if hold is None:
        return None, "rule holdSessions must be 1-10"
    entry_type = _entry_type(signal, rule, rules_doc)
    if entry_type is None:
        return None, "entry type must be next-open or limit"
    stop = (signal or {}).get("stop")
    target = (signal or {}).get("target")
    if stop in (None, "") or target in (None, ""):
        return None, "signal missing stop or target"
    signal_day = _signal_day(signal, now)
    first = settle.next_nyse_session(signal_day)
    if first is None:
        return None, "no next session"
    series = (bars or {}).get(symbol) or (signal or {}).get("bars") or {}
    prior_close, adv = booklib.prior_close_and_adv(series, first)
    if (signal or {}).get("priorClose") is not None:
        prior_close = float(signal["priorClose"])
    if (signal or {}).get("medianDollarVolume20") is not None:
        adv = float(signal["medianDollarVolume20"])
    min_close, min_adv = booklib.liquidity_floors(rule, rules_doc, book)
    if prior_close is None or prior_close < min_close:
        return None, "prior close below liquidity floor"
    if adv is None or adv < min_adv:
        return None, "20-day median dollar volume below liquidity floor"
    status = spread_cost.membership_status({"symbol": symbol}, book, members)
    if status == "unknown":
        return None, "S&P membership missing; entry held"
    if entry_type == "limit":
        limit = (signal or {}).get("limitPrice")
        if limit in (None, ""):
            return None, "limit order missing limitPrice"
        entry = float(limit)
    else:
        entry = float((signal or {}).get("referencePrice") or prior_close)
    try:
        stop_n = float(stop)
        target_n = float(target)
    except (TypeError, ValueError):
        return None, "bad stop or target"
    if entry <= stop_n:
        return None, "entry must be above the stop"
    equity = ((book.get("balances") or {}).get("equity")) or 0
    cash = ((book.get("balances") or {}).get("cashAvailable"))
    if cash is None:
        cash = ((book.get("balances") or {}).get("cash")) or 0
    require_adv = status != "member"
    sized = settle.size_paper_order(
        equity, cash, entry, stop_n,
        rules=book.get("rules"),
        adv_dollar=adv,
        require_adv=require_adv,
    )
    shares = int(sized.get("shares") or 0)
    if shares < 1:
        return None, sized.get("reason") or "no shares"
    order_usd = shares * entry
    if status == "nonmember":
        estimate = spread_cost.estimate_from_prior_bars(series, first, order_usd)
        if estimate.get("cost_side") is None:
            return None, "small-cap cost inputs missing; entry held"
    reserved = shares * entry
    order_id = "smallcap-" + signal_day.isoformat() + "-" + str(rule.get("id")) + "-" + symbol
    stamp = now.isoformat(timespec="seconds") if hasattr(now, "isoformat") else str(now)
    order = {
        "id": order_id,
        "ruleId": str(rule.get("id")),
        "status": "working",
        "side": "buy",
        "symbol": symbol,
        "name": (signal or {}).get("name") or symbol,
        "orderType": entry_type,
        "shares": shares,
        "stop": stop_n,
        "target": target_n,
        "signalDate": signal_day.isoformat(),
        "signalClose": prior_close,
        "firstEligibleSession": first.isoformat(),
        "fillWindowTradingDays": int(
            (rule or {}).get("fillWindowTradingDays")
            or ((rules_doc or {}).get("defaults") or {}).get("fillWindowTradingDays")
            or 5
        ),
        "timeStopTradingDaysAfterFill": hold,
        "reservedCash": round(reserved, 2),
        "riskUsdAtLimit": sized.get("riskUsd"),
        "riskPctAtLimit": sized.get("riskPct"),
        "placedAt": stamp,
        "medianDollarVolume20": adv,
        "note": "Paper small-cap working order. Not a fill. ruleId " + str(rule.get("id")) + ".",
    }
    if entry_type == "limit":
        order["limitPrice"] = entry
    else:
        order["referencePrice"] = entry
    if status == "member":
        order["costPath"] = "large-cap"
    else:
        order["costPath"] = "small-cap"
    return order, None


def write_orders(ledger_path, rules_path, signals_path, now, bars=None, members=_MEMBERS_UNSET, fetch=None):
    ledger_path = Path(ledger_path)
    if ledger_path.resolve() == SWING_LEDGER.resolve():
        raise settle.SettlementError("small-cap writer refuses the swing ledger")
    rules_doc = booklib.load_rules(rules_path)
    original = ledger_path.read_text(encoding="utf-8")
    book = json.loads(original)
    if not booklib.book_is_active(rules_doc, book):
        print("Small-cap book is inactive. Wrote nothing.")
        return 0, []
    rules = [rule for rule in (rules_doc.get("rules") or []) if isinstance(rule, dict) and rule.get("id")]
    if not rules:
        print("No small-cap rules. Wrote nothing.")
        return 0, []
    signals = booklib.load_signals(signals_path)
    if not signals:
        print("No small-cap signals. Wrote nothing.")
        return 0, []
    if members is _MEMBERS_UNSET:
        try:
            members = spread_cost.load_sp500_symbols()
        except Exception:
            members = None
    symbols = []
    for signal in signals:
        symbol = str((signal or {}).get("symbol") or "").strip().upper()
        if symbol and symbol not in symbols:
            symbols.append(symbol)
    if bars is None:
        if fetch is not None:
            bars = fetch(symbols) or {}
        else:
            import smallcap_settlement as small_settle
            bars, _meta = small_settle.fetch_smallcap_bars(symbols, now)
    written = []
    held = []
    cash_available = ((book.get("balances") or {}).get("cashAvailable"))
    if cash_available is None:
        cash_available = ((book.get("balances") or {}).get("cash")) or 0
    for signal in signals:
        if not isinstance(signal, dict):
            continue
        rule = booklib.rule_by_id(rules_doc, signal.get("ruleId"))
        symbol = str(signal.get("symbol") or "").strip().upper()
        if rule and _already_working(book, symbol, str(rule.get("id"))):
            held.append((symbol, "already working or open"))
            continue
        # Size against remaining available cash as orders are appended.
        book.setdefault("balances", {})["cashAvailable"] = cash_available
        order, reason = evaluate_signal(signal, rule, rules_doc, book, bars, members, now)
        if order is None:
            held.append((symbol, reason))
            continue
        book.setdefault("workingOrders", []).append(order)
        settle.append_event(book, {
            "at": order["placedAt"],
            "type": "order_placed",
            "symbol": order["symbol"],
            "orderId": order["id"],
            "ruleId": order["ruleId"],
            "detail": (
                "Working "
                + order["orderType"]
                + " buy "
                + str(order["shares"])
                + " shares of "
                + order["symbol"]
                + " for rule "
                + order["ruleId"]
                + ". First eligible session "
                + order["firstEligibleSession"]
                + ". Not a fill."
            ),
        })
        cash_available = float(cash_available) - float(order["reservedCash"])
        written.append(order)
    reserved = settle.reserved_cents(book)
    cash = settle.cash_on_hand(book)
    balances = book.setdefault("balances", {})
    balances["cashReserved"] = settle.from_cents(reserved)
    balances["cashAvailable"] = settle.from_cents(cash - reserved)
    balances["openRiskUsd"] = settle.from_cents(settle.risk_cents(book))
    if not written:
        print("Small-cap writer held every signal. Wrote nothing.")
        for symbol, reason in held:
            print("held " + str(symbol) + ": " + str(reason))
        return 0, []
    text = settle.dumps(book)
    if text == original:
        print("Small-cap writer wrote nothing.")
        return 0, []
    settle.atomic_write(ledger_path, text)
    print("Wrote " + str(len(written)) + " small-cap working order(s).")
    for symbol, reason in held:
        print("held " + str(symbol) + ": " + str(reason))
    return 0, written


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write small-cap paper working orders. Inactive by default.")
    parser.add_argument("--ledger", default=str(booklib.DEFAULT_LEDGER))
    parser.add_argument("--rules", default=str(booklib.DEFAULT_RULES))
    parser.add_argument("--signals", default=str(booklib.DEFAULT_SIGNALS))
    parser.add_argument("--now", default="", help="ISO datetime with a timezone.")
    args = parser.parse_args(argv)
    now = settle.parse_now(args.now) if args.now else settle.eastern_now()
    try:
        code, _written = write_orders(args.ledger, args.rules, args.signals, now)
    except (OSError, json.JSONDecodeError, settle.SettlementError) as error:
        print("Small-cap writer failed (" + str(error).splitlines()[0][:200] + "). Ledger not written.")
        return 1
    return code


if __name__ == "__main__":
    raise SystemExit(main())
