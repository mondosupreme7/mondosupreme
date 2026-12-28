#!/usr/bin/env python3
"""Forward shadow tracker for near-miss Strategy Scout ideas.

Zero money. Not traded. Not a Strategy Tester pass. Informational only.
Writes only under stocks/paper/shadow/. Does not read or write the swing
ledger, the day-trade book, crypto files, or any gate.

Signals are logged at the session close. Simulated entries and exits fill
at the next open. Costs import scripts/spread_cost.py. Missing bars hold;
they are never invented. Five sessions with no bars close at the last
price with the 2x-stress cost and a flag.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import alpaca_data
import paper_settlement as settle
import spread_cost

SHADOW_DIR = ROOT / "stocks" / "paper" / "shadow"
RULES_PATH = SHADOW_DIR / "rules.json"
TRADES_PATH = SHADOW_DIR / "trades.json"
SUMMARY_PATH = SHADOW_DIR / "summary.json"
SIGNALS_DIR = SHADOW_DIR / "signals"
UNIVERSE_PATH = SCRIPTS / "universe.json"
PLUGIN_DIR = SCRIPTS / "shadow_rules"
NOMINAL_NOTIONAL = 1000.0
MISSING_SESSIONS = 5
DEFAULT_MIN_PRICE = 5.0
DEFAULT_MIN_ADV = 5_000_000.0
LOOKBACK_DAYS = 180
BOOK_PATHS = (
    ROOT / "stocks" / "paper" / "ledger.json",
    ROOT / "stocks" / "day-trade" / "book.json",
    ROOT / "stocks" / "crypto.json",
    ROOT / "scripts" / "swing-params.json",
)

DISCLAIMER = {
    "kind": "shadow-tracker",
    "notTraded": True,
    "notTesterPass": True,
    "zeroMoney": True,
    "informationalOnly": True,
}


class ShadowError(RuntimeError):
    """A shadow-log problem. Other books are left untouched."""


def dumps(payload):
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def read_json(path, fallback):
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, TypeError, UnicodeDecodeError):
        return fallback
    return payload if isinstance(payload, dict) else fallback


def write_json(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    settle.atomic_write(path, dumps(payload))


def load_exclude(raw=None):
    """Comma-separated tickers from SHADOW_EXCLUDE. None when missing or empty.

    The value is never logged. Callers fail closed when this returns None.
    """
    text = os.environ.get("SHADOW_EXCLUDE") if raw is None else raw
    if text is None:
        return None
    found = set()
    for item in str(text).split(","):
        symbol = item.strip().upper()
        if symbol:
            found.add(symbol)
    return found or None


def load_universe(path=UNIVERSE_PATH, exclude=None):
    payload = read_json(path, {})
    blocked = set(exclude or ())
    blocked.update(str(item).strip().upper() for item in (payload.get("excluded") or []) if item)
    names = []
    seen = set()
    for item in payload.get("symbols") or []:
        symbol = str(item or "").strip().upper()
        if not symbol or symbol in seen or symbol in blocked:
            continue
        seen.add(symbol)
        names.append(symbol)
    return names


def load_rules(path=RULES_PATH):
    payload = read_json(path, {"rules": []})
    rules = []
    for raw in payload.get("rules") or []:
        if not isinstance(raw, dict):
            continue
        rule_id = str(raw.get("id") or "").strip()
        if not rule_id:
            continue
        hold = int(raw.get("hold_days") or 1)
        if hold < 1:
            raise ShadowError("hold_days must be at least 1 for " + rule_id)
        filt = raw.get("universe") if isinstance(raw.get("universe"), dict) else {}
        rules.append(
            {
                "id": rule_id,
                "name": str(raw.get("name") or rule_id),
                "source": raw.get("source") if isinstance(raw.get("source"), dict) else {"id": raw.get("source")},
                "added": str(raw.get("added") or "")[:10],
                "hold_days": hold,
                "max_positions": max(1, int(raw.get("max_positions") or 5)),
                "retired": bool(raw.get("retired")),
                "min_price": float(filt.get("min_price") or DEFAULT_MIN_PRICE),
                "min_adv": float(filt.get("min_adv") or DEFAULT_MIN_ADV),
            }
        )
    return payload, rules


def load_plugin(rule_id, plugin_dir=PLUGIN_DIR):
    path = Path(plugin_dir) / (rule_id + ".py")
    if not path.is_file():
        raise ShadowError("missing plugin for " + rule_id)
    spec = importlib.util.spec_from_file_location("shadow_rule_" + rule_id, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fn = getattr(module, "signals", None)
    if not callable(fn):
        raise ShadowError("plugin " + rule_id + " has no signals(asof, data)")
    return fn


def empty_trades():
    return {
        **DISCLAIMER,
        "note": "Simulated shadow trades. Zero money. Not a Strategy Tester pass. Not the paper swing ledger.",
        "open": [],
        "pending": [],
        "closed": [],
    }


def load_trades(path=TRADES_PATH):
    payload = read_json(path, empty_trades())
    payload.setdefault("open", [])
    payload.setdefault("pending", [])
    payload.setdefault("closed", [])
    return payload


def bar_on(series, day):
    if not isinstance(series, dict):
        return None
    bar = series.get(day.isoformat() if isinstance(day, date) else str(day)[:10])
    if not isinstance(bar, dict):
        return None
    try:
        opened = float(bar["open"])
        close = float(bar["close"])
    except (KeyError, TypeError, ValueError):
        return None
    if opened <= 0 or close <= 0:
        return None
    return bar


def last_price(series, before=None):
    if not isinstance(series, dict):
        return None, None
    found_day = None
    found_px = None
    for key, bar in series.items():
        try:
            day = date.fromisoformat(str(key)[:10])
        except ValueError:
            continue
        if before is not None and day >= before:
            continue
        if not isinstance(bar, dict):
            continue
        try:
            close = float(bar.get("close"))
        except (TypeError, ValueError):
            continue
        if close <= 0:
            continue
        if found_day is None or day > found_day:
            found_day = day
            found_px = close
    return found_day, found_px


def liquid(series, day, min_price, min_adv):
    rows = spread_cost.prior_session_rows(series, day)
    if not rows:
        return False
    close = rows[-1][1].get("close")
    try:
        price = float(close)
    except (TypeError, ValueError):
        return False
    if price < min_price:
        return False
    closes = [row[1].get("close") for row in rows]
    volumes = [row[1].get("volume") for row in rows]
    adv = spread_cost.median_dollar_volume(closes, volumes)
    return adv is not None and adv >= min_adv


def cost_on(series, day):
    estimate = spread_cost.estimate_from_prior_bars(series, day, NOMINAL_NOTIONAL)
    rate = estimate.get("cost_side")
    if rate is None:
        return None
    stress_a, stress_b = spread_cost.stress_figures(rate)
    return {"cost_side": rate, "stressA": stress_a, "stressB": stress_b, "estimate": estimate}


def net_lines(entry, exit_px, entry_cost, exit_cost):
    if entry is None or exit_px is None or entry <= 0:
        return None
    gross = (float(exit_px) / float(entry)) - 1.0
    base = float(entry_cost) + float(exit_cost)
    return {
        "gross": gross,
        "net1x": gross - base,
        "net15x": gross - spread_cost.STRESS_A * base,
        "net2x": gross - spread_cost.STRESS_B * base,
        "cost1x": base,
        "cost15x": spread_cost.STRESS_A * base,
        "cost2x": spread_cost.STRESS_B * base,
    }


def sessions_after(start, end):
    nxt = settle.next_nyse_session(start)
    if nxt is None or nxt > end:
        return []
    return settle.session_dates(nxt, end)


def fetch_bars(symbols, now, fetch=None):
    if fetch is not None:
        return fetch(symbols, now) or {}
    if not symbols:
        return {}
    found = {}
    if alpaca_data.configured():
        end = settle.as_eastern(now).astimezone(timezone.utc) + timedelta(days=1)
        start = end - timedelta(days=LOOKBACK_DAYS)
        raw = alpaca_data.sip_daily_bars_multi(symbols, start, end)
        for symbol, rows in (raw or {}).items():
            bars = settle.sip_rows_to_settlement_bars(rows, symbol)
            if bars:
                found[symbol] = bars
    missing = [symbol for symbol in symbols if symbol not in found]
    if missing:
        opener = None
        for symbol in missing:
            try:
                bars, _source = settle.fetch_symbol(opener, symbol, now=now)
            except settle.SettlementError:
                continue
            if bars:
                found[symbol] = bars
    return found


def needed_symbols(trades, universe, rules, plugin_dir):
    names = set()
    for row in (trades.get("open") or []) + (trades.get("pending") or []):
        symbol = str(row.get("symbol") or "").upper()
        if symbol:
            names.add(symbol)
    active = [rule for rule in rules if not rule["retired"]]
    if not active:
        return sorted(names)
    # Liquidity and signals need the filtered universe, not names already blocked.
    names.update(universe)
    return sorted(names)


def bump_missing(row, day, series):
    if bar_on(series, day) is not None:
        row["missingSessions"] = 0
        px_day, px = last_price(series, before=settle.next_nyse_session(day) or day)
        if px is not None:
            row["lastPrice"] = px
            row["lastPriceDate"] = px_day.isoformat()
        return False
    row["missingSessions"] = int(row.get("missingSessions") or 0) + 1
    return row["missingSessions"] >= MISSING_SESSIONS


def close_missing(row, day, trades):
    last = row.get("lastPrice")
    if last is None:
        return False
    entry_cost = float(row.get("entryCost") or spread_cost.EXIT_FALLBACK_COST)
    exit_cost = spread_cost.STRESS_B * float(row.get("exitCostHint") or entry_cost or spread_cost.EXIT_FALLBACK_COST)
    nets = net_lines(row.get("entryPrice"), last, entry_cost, exit_cost)
    closed = dict(row)
    closed.update(
        {
            "status": "closed",
            "exitDate": day.isoformat(),
            "exitPrice": last,
            "exitCost": exit_cost,
            "reason": "missing-bars",
            "flag": "no bars for 5 sessions; closed at last price with 2x-stress cost",
            "nets": nets,
        }
    )
    trades["closed"].append(closed)
    return True


def process_session(day, rules, trades, bars, universe, exclude, plugin_dir, plugins):
    still_pending = []
    for row in trades.get("pending") or []:
        series = bars.get(row["symbol"]) or {}
        if bump_missing(row, day, series):
            if row.get("entryPrice") or row.get("lastPrice"):
                close_missing(row, day, trades)
            continue
        bar = bar_on(series, day)
        if row.get("kind") == "entry":
            if bar is None:
                still_pending.append(row)
                continue
            costs = cost_on(series, day)
            if costs is None:
                still_pending.append(row)
                continue
            opened = {
                **row,
                "kind": "open",
                "status": "open",
                "entryDate": day.isoformat(),
                "entryPrice": float(bar["open"]),
                "entryCost": costs["cost_side"],
                "entryStressA": costs["stressA"],
                "entryStressB": costs["stressB"],
                "sessionsHeld": 0,
                "missingSessions": 0,
                "lastPrice": float(bar["close"]),
                "lastPriceDate": day.isoformat(),
            }
            trades["open"].append(opened)
            continue
        if row.get("kind") == "exit":
            if bar is None:
                still_pending.append(row)
                continue
            costs = cost_on(series, day)
            if costs is None:
                still_pending.append(row)
                continue
            nets = net_lines(row.get("entryPrice"), float(bar["open"]), row.get("entryCost"), costs["cost_side"])
            trades["closed"].append(
                {
                    **row,
                    "status": "closed",
                    "exitDate": day.isoformat(),
                    "exitPrice": float(bar["open"]),
                    "exitCost": costs["cost_side"],
                    "exitStressA": costs["stressA"],
                    "exitStressB": costs["stressB"],
                    "reason": "hold",
                    "nets": nets,
                }
            )
            continue
        still_pending.append(row)
    trades["pending"] = still_pending

    still_open = []
    for row in trades.get("open") or []:
        series = bars.get(row["symbol"]) or {}
        if bump_missing(row, day, series):
            close_missing(row, day, trades)
            continue
        bar = bar_on(series, day)
        if bar is not None:
            row["sessionsHeld"] = int(row.get("sessionsHeld") or 0) + 1
            row["lastPrice"] = float(bar["close"])
            row["lastPriceDate"] = day.isoformat()
            costs = cost_on(series, settle.next_nyse_session(day) or day)
            if costs is not None:
                row["exitCostHint"] = costs["cost_side"]
        hold = int(row.get("hold_days") or 1)
        if int(row.get("sessionsHeld") or 0) >= hold:
            trades["pending"].append({**row, "kind": "exit", "status": "pending-exit"})
            continue
        still_open.append(row)
    trades["open"] = still_open

    day_signals = []
    data_base = {"bars": bars, "universe": universe, "exclude": sorted(exclude)}
    for rule in rules:
        if rule["retired"]:
            continue
        added = rule.get("added") or ""
        if added and day.isoformat() < added:
            continue
        fn = plugins.get(rule["id"])
        if fn is None:
            fn = load_plugin(rule["id"], plugin_dir)
            plugins[rule["id"]] = fn
        held = {
            row["symbol"]
            for row in (trades.get("open") or []) + (trades.get("pending") or [])
            if row.get("ruleId") == rule["id"]
        }
        slots = rule["max_positions"] - len(held)
        picked = []
        try:
            raw = fn(day, {**data_base, "rule": rule}) or []
        except Exception as error:
            raise ShadowError("plugin " + rule["id"] + " failed: " + str(error).splitlines()[0][:120]) from error
        for item in raw:
            if slots <= 0:
                break
            symbol = str((item or {}).get("symbol") if isinstance(item, dict) else item or "").strip().upper()
            if not symbol or symbol in exclude or symbol in held or symbol not in set(universe):
                continue
            series = bars.get(symbol) or {}
            if bar_on(series, day) is None:
                continue
            if not liquid(series, settle.next_nyse_session(day) or day, rule["min_price"], rule["min_adv"]):
                continue
            signal = {
                "ruleId": rule["id"],
                "symbol": symbol,
                "signalDate": day.isoformat(),
                "hold_days": rule["hold_days"],
            }
            picked.append(signal)
            held.add(symbol)
            slots -= 1
            trades["pending"].append(
                {
                    **signal,
                    "kind": "entry",
                    "status": "pending-entry",
                    "name": rule["name"],
                    "missingSessions": 0,
                    "nominalNotionalUsd": NOMINAL_NOTIONAL,
                    "nominalNotionalNote": "Impact-term input only. Not money.",
                }
            )
        day_signals.extend(picked)
    return day_signals


def summarize(rules, trades, asof):
    by_rule = []
    for rule in rules:
        closed = [row for row in trades.get("closed") or [] if row.get("ruleId") == rule["id"] and row.get("nets")]
        def mean(key):
            values = [row["nets"][key] for row in closed if row.get("nets") and row["nets"].get(key) is not None]
            if not values:
                return None
            return sum(values) / len(values)

        by_rule.append(
            {
                "id": rule["id"],
                "name": rule["name"],
                "retired": rule["retired"],
                "hold_days": rule["hold_days"],
                "open": sum(1 for row in trades.get("open") or [] if row.get("ruleId") == rule["id"]),
                "pending": sum(1 for row in trades.get("pending") or [] if row.get("ruleId") == rule["id"]),
                "closed": len(closed),
                "meanNet1x": mean("net1x"),
                "meanNet15x": mean("net15x"),
                "meanNet2x": mean("net2x"),
            }
        )
    return {
        **DISCLAIMER,
        "note": "Near-miss ideas tracked with zero money. Not Strategy Tester passes. Informational only.",
        "empty": not rules,
        "asOf": asof.isoformat() if asof else None,
        "nominalNotionalUsd": NOMINAL_NOTIONAL,
        "nominalNotionalNote": "Used only as the order_$ input to the frozen impact term. Not money.",
        "rules": by_rule,
        "openCount": len(trades.get("open") or []),
        "pendingCount": len(trades.get("pending") or []),
        "closedCount": len(trades.get("closed") or []),
        "open": [
            {"ruleId": row.get("ruleId"), "symbol": row.get("symbol"), "entryDate": row.get("entryDate")}
            for row in trades.get("open") or []
        ],
        "closed": [
            {
                "ruleId": row.get("ruleId"),
                "symbol": row.get("symbol"),
                "entryDate": row.get("entryDate"),
                "exitDate": row.get("exitDate"),
                "reason": row.get("reason"),
                "flag": row.get("flag"),
                "nets": row.get("nets"),
            }
            for row in trades.get("closed") or []
        ],
    }


def due_sessions(summary, now, rules):
    through = settle.last_closed_session(now)
    if through is None:
        return []
    last = summary.get("asOf")
    if last:
        start = settle.next_nyse_session(settle.parse_day(last))
    else:
        added = [rule["added"] for rule in rules if rule.get("added")]
        start = settle.parse_day(min(added)) if added else through
        start = settle.on_or_after_session(start)
    if start is None or start > through:
        return []
    return settle.session_dates(start, through)


def run(now=None, fetch=None, shadow_dir=None, plugin_dir=None, universe_path=None):
    shadow_dir = Path(shadow_dir or SHADOW_DIR)
    plugin_dir = Path(plugin_dir or PLUGIN_DIR)
    rules_path = shadow_dir / "rules.json"
    trades_path = shadow_dir / "trades.json"
    summary_path = shadow_dir / "summary.json"
    signals_dir = shadow_dir / "signals"
    exclude = load_exclude()
    if exclude is None:
        print("Shadow exclusion list is not configured. Shadow tracking skipped.")
        return 0
    _payload, rules = load_rules(rules_path)
    trades = load_trades(trades_path)
    summary = read_json(summary_path, {})
    moment = now or settle.eastern_now()
    active = [rule for rule in rules if not rule["retired"]]
    if not rules:
        empty = summarize([], empty_trades(), settle.last_closed_session(moment))
        empty["empty"] = True
        write_json(trades_path, empty_trades())
        write_json(summary_path, empty)
        print("Shadow registry is empty. No signals logged.")
        return 0
    universe = load_universe(universe_path or UNIVERSE_PATH, exclude)
    days = due_sessions(summary, moment, rules)
    if not days:
        print("No completed NYSE session to shadow-track.")
        return 0
    symbols = needed_symbols(trades, universe, rules, plugin_dir)
    bars = fetch_bars(symbols, moment, fetch=fetch) if (active or trades.get("open") or trades.get("pending")) else {}
    plugins = {}
    signals_dir.mkdir(parents=True, exist_ok=True)
    for day in days:
        day_signals = process_session(day, rules, trades, bars, universe, exclude, plugin_dir, plugins)
        write_json(
            signals_dir / (day.isoformat() + ".json"),
            {
                **DISCLAIMER,
                "session": day.isoformat(),
                "note": "Daily shadow signals. Zero money. Not traded.",
                "signals": day_signals,
            },
        )
    trades.update(DISCLAIMER)
    write_json(trades_path, trades)
    write_json(summary_path, summarize(rules, trades, days[-1]))
    print("Shadow-tracked " + ", ".join(day.isoformat() for day in days) + ".")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Update the zero-money shadow tracker.")
    parser.add_argument("--now", default="", help="ISO datetime with a timezone.")
    args = parser.parse_args(argv)
    now = settle.parse_now(args.now) if args.now else settle.eastern_now()
    try:
        return run(now=now)
    except (OSError, json.JSONDecodeError, ShadowError, settle.SettlementError) as error:
        print("Shadow tracker failed (" + str(error).splitlines()[0][:200] + "). Other books were not changed.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
