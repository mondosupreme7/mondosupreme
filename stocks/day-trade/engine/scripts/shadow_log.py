#!/usr/bin/env python3
"""Paper-only shadow log for the day-trade book.

After the end-of-day review, record signals the live rules blocked and two
measurements that are not live rules: a no-cap exit of each taken trade, and
a 5-minute VWAP-reclaim signal. Prices come from 5-minute bars. Slippage is
the live book's per-side rate. This file does not place orders, does not
change a live threshold, and does not promote a variant.
"""
import json, math, os, sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
if os.path.join(ROOT, "scripts") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "scripts"))

import dtlib as D
import paper_measure as M

R = D.R
SHADOW = os.environ.get("DT_SHADOW") or os.path.join(os.path.dirname(D.PUBLIC_BOOK), "shadow.json")
VARIANTS = (
    "gap_rvol", "risk_cap", "max_positions", "regime", "or_width", "blackout",
    "day_stop", "no_cap", "vwap_reclaim",
)


def _slip_entry(side, base):
    return base * (1 + R["slippage"] if side == "long" else 1 - R["slippage"])


def _slip_exit(side, base):
    return base * (1 - R["slippage"] if side == "long" else 1 + R["slippage"])


def _entry_price(side, trigger, bar):
    base = max(trigger, bar["o"]) if side == "long" else min(trigger, bar["o"])
    return _slip_entry(side, base)


def _stop_price(side, stop, bar):
    base = min(bar["o"], stop) if side == "long" else max(bar["o"], stop)
    return _slip_exit(side, base)


def _r(side, entry, stop, exit_px):
    risk = (entry - stop) if side == "long" else (stop - entry)
    if risk <= 0 or entry <= 0:
        return None
    sign = 1 if side == "long" else -1
    return round(sign * (exit_px - entry) / risk, 4)


def _walk(side, entry, stop, bars, start):
    """Stop first, otherwise the session close. No profit target."""
    if not bars or start < 0 or start >= len(bars):
        return None, None
    for bar in bars[start:]:
        hit = bar["l"] <= stop if side == "long" else bar["h"] >= stop
        if hit:
            return round(_stop_price(side, stop, bar), 4), "stop"
    return round(_slip_exit(side, bars[-1]["c"]), 4), "close"


def _row(day, symbol, side, variant, reason, entry, stop, exit_px, exit_reason):
    if D.public_blocked(symbol) or D.public_blocked(reason or ""):
        return None
    multiple = _r(side, entry, stop, exit_px)
    if multiple is None:
        return None
    return {
        "date": day,
        "symbol": symbol,
        "side": side,
        "variant": variant,
        "reason": reason or "",
        "entry": round(entry, 4),
        "stop": round(stop, 4),
        "exit": round(exit_px, 4),
        "exitReason": exit_reason,
        "r": multiple,
    }


def _orb(bars):
    """First 5-minute opening-range break, using the live width and clock gates."""
    if len(bars) < 2:
        return None
    opening = bars[0]
    high, low = opening["h"], opening["l"]
    mid = (high + low) / 2
    if mid <= 0:
        return None
    width = (high - low) / mid
    long_trig = round(high + 0.01, 2)
    short_trig = round(low - 0.01, 2)
    long_stop = round(low - 0.01, 2)
    short_stop = round(high + 0.01, 2)
    width_ok = R["or_min_width"] <= width <= R["or_max_width"]
    for index, bar in enumerate(bars[1:], start=1):
        if bar["dt"].timetz().replace(tzinfo=None) >= R["orb_last_entry"]:
            break
        if bar["h"] >= long_trig and all(item["h"] < long_trig for item in bars[1:index]):
            return ("long", "ORB", index, long_trig, long_stop, width, width_ok)
        if bar["l"] <= short_trig and all(item["l"] > short_trig for item in bars[1:index]):
            return ("short", "ORB", index, short_trig, short_stop, width, width_ok)
    return None


def _live_vwap(bars):
    """The live VWAP setup on 5-minute bars. Observation only; not a new rule."""
    if len(bars) < R["vwap_wrong_side_bars"] + 2:
        return None
    vw = D.vwap_series(bars)
    need = R["vwap_wrong_side_bars"]
    for index in range(need + 1, len(bars)):
        if bars[index]["dt"].timetz().replace(tzinfo=None) < R["vwap_first_entry"]:
            continue
        signal = bars[index - 1]
        prior = bars[index - 1 - need:index - 1]
        level = vw[index - 1]
        prior_levels = [vw[pos] for pos in range(index - 1 - need, index - 1)]
        if all(bar["c"] <= level for bar, level in zip(prior, prior_levels)) and signal["c"] > level:
            trigger = round(signal["h"] + 0.01, 2)
            stop = round(min(signal["l"], prior[-1]["l"]) - 0.01, 2)
            if bars[index]["h"] >= trigger:
                return ("long", "VWAP reclaim", index, trigger, stop)
        elif all(bar["c"] < level for bar, level in zip(prior, prior_levels)) and signal["h"] >= level and signal["c"] < level:
            trigger = round(signal["l"] - 0.01, 2)
            stop = round(signal["h"] + 0.01, 2)
            if bars[index]["l"] <= trigger:
                return ("short", "VWAP rejection", index, trigger, stop)
    return None


def _vwap_reclaim(bars):
    """Shadow-only reclaim: a 5-minute close back through session VWAP.

    Long: the bar trades below VWAP and closes above it. Short is the mirror.
    The stop is that bar's low or high. One signal per side. Exit is the
    session close, or the stop if a later bar hits it. Not a live setup.
    """
    if len(bars) < 2:
        return []
    vw = D.vwap_series(bars)
    found = []
    sides = set()
    for index, bar in enumerate(bars):
        level = vw[index]
        if "long" not in sides and bar["l"] < level and bar["c"] > level and index > 0:
            found.append(("long", index, bar["c"], bar["l"]))
            sides.add("long")
        if "short" not in sides and bar["h"] > level and bar["c"] < level and index > 0:
            found.append(("short", index, bar["c"], bar["h"]))
            sides.add("short")
        if len(sides) == 2:
            break
    return found


def _failed_gap_rvol(row):
    gap = row.get("gapPct")
    rvol = row.get("rvol")
    if not isinstance(gap, (int, float)):
        return False
    gap_ok = abs(gap) >= R["min_gap_pct"]
    rvol_ok = isinstance(rvol, (int, float)) and rvol >= R["min_rvol"]
    return not (gap_ok and rvol_ok)


def _regime_block(side, trigger, bar_index, bars, spy_bars, spy, name):
    trend_up = bool((spy or {}).get("priorTrendUp"))
    if side == "long":
        if not trend_up:
            return "longs blocked: SPY prior-day trend down"
        if spy_bars and bar_index > 0 and bar_index - 1 < len(spy_bars):
            vw = D.vwap_series(spy_bars)
            if not spy_bars[bar_index - 1]["c"] > vw[bar_index - 1]:
                return "longs blocked: SPY below VWAP"
        return None
    if spy_bars and bar_index > 0 and bar_index - 1 < len(spy_bars):
        vw = D.vwap_series(spy_bars)
        if spy_bars[bar_index - 1]["c"] >= vw[bar_index - 1]:
            return "shorts blocked: SPY above VWAP"
    if trigger < R["short_min_price"]:
        return "shorts blocked: under $10"
    prev = (name or {}).get("prevClose") or 0
    if (name or {}).get("rule201PrevDay") or (prev and min(bar["l"] for bar in bars[:bar_index + 1]) <= 0.9 * prev):
        return "shorts blocked: Rule 201"
    if bar_index > 0:
        vw = D.vwap_series(bars)
        if not bars[bar_index - 1]["c"] < vw[bar_index - 1]:
            return "shorts blocked: not below own VWAP"
    return None


def _risk_block(side, entry, stop, equity):
    risk = (entry - stop) if side == "long" else (stop - entry)
    if risk <= 0:
        return "gap through stop at entry"
    if entry <= 0:
        return "gap through stop at entry"
    if risk / entry > R["max_stop_pct"]:
        return "skipped: too wide (stop %.2f%% of price > 2.50%%)" % (100 * risk / entry)
    qty = math.floor(equity * R["risk_pct"] / risk)
    bp = equity * R["bp_multiple"]
    if entry > 0:
        qty = min(qty, math.floor(bp / entry))
    if qty < 1:
        return "skipped: size rounds to 0 shares"
    return None


def _setup(bars):
    opening = _orb(bars)
    if opening and opening[6]:
        side, setup, index, trigger, stop, _width, _ok = opening
        return side, setup, index, trigger, stop, None
    if opening and not opening[6]:
        side, setup, index, trigger, stop, width, _ok = opening
        reason = "skipped: OR width %.2f%% outside 0.30-2.50%%" % (width * 100)
        return side, setup, index, trigger, stop, ("or_width", reason)
    vwap = _live_vwap(bars)
    if vwap:
        side, setup, index, trigger, stop = vwap
        return side, setup, index, trigger, stop, None
    return None


def _classify(signal, bars, spy_bars, spy, name, equity, open_count, trade_count, halted, when):
    side, _setup_name, index, trigger, stop, early = signal
    if early:
        return early
    if halted and (when is None or bars[index]["dt"] >= when):
        return "day_stop", "daily loss stop -4%"
    if trade_count >= R["max_trades"] or open_count >= R["max_open"]:
        why = "max trades" if trade_count >= R["max_trades"] else "max positions"
        return "max_positions", why
    if D.in_blackout(bars[index]["dt"]):
        return "blackout", "data-release blackout"
    regime = _regime_block(side, trigger, index, bars, spy_bars, spy, name)
    if regime:
        return "regime", regime
    entry = _entry_price(side, trigger, bars[index])
    risk = _risk_block(side, entry, stop, equity)
    if risk:
        kind = "risk_cap" if risk.startswith("skipped:") else "risk_cap"
        return kind, risk
    return None, None


def measure_day(day, bars_by_symbol, names, screened, trades, spy, equity, halt_at=None):
    """One session of shadow rows. bars_by_symbol values are session 5-minute bars."""
    rows = []
    spy_bars = bars_by_symbol.get("SPY") or []
    equity = equity if isinstance(equity, (int, float)) and equity > 0 else 1000.0
    seen = set()

    def add(symbol, side, variant, reason, entry, stop, bars, index):
        key = (day, symbol, side, variant)
        if key in seen:
            return
        exit_px, how = _walk(side, entry, stop, bars, index)
        if exit_px is None:
            return
        record = _row(day, symbol, side, variant, reason, entry, stop, exit_px, how)
        if record:
            seen.add(key)
            rows.append(record)

    listed = {item.get("symbol") for item in (names or [])}
    candidates = []
    for name in list(screened or []):
        symbol = name.get("symbol")
        bars = bars_by_symbol.get(symbol) or []
        if not symbol or symbol in listed or not bars or D.public_blocked(symbol) or not _failed_gap_rvol(name):
            continue
        signal = _setup(bars)
        if not signal:
            continue
        side, _setup_name, index, trigger, stop, _early = signal
        entry = _entry_price(side, trigger, bars[index])
        add(symbol, side, "gap_rvol", "failed gap/RVOL", entry, stop, bars, index)
    for name in names or []:
        symbol = name.get("symbol")
        bars = bars_by_symbol.get(symbol) or []
        if not symbol or not bars or D.public_blocked(symbol):
            continue
        signal = _setup(bars)
        if not signal:
            continue
        candidates.append((bars[signal[2]]["dt"], symbol, name, bars, signal))

    candidates.sort(key=lambda item: (item[0], item[1]))
    open_until = []
    trade_count = 0
    used = set()
    for when, symbol, name, bars, signal in candidates:
        if symbol in used:
            continue
        side, _setup_name, index, trigger, stop, _early = signal
        open_until = [moment for moment in open_until if moment > when]
        variant, reason = _classify(
            signal, bars, spy_bars, spy, name, equity, len(open_until), trade_count, bool(halt_at), halt_at,
        )
        entry = _entry_price(side, trigger, bars[index])
        if variant:
            add(symbol, side, variant, reason, entry, stop, bars, index)
            used.add(symbol)
            continue
        used.add(symbol)
        trade_count += 1
        _exit_px, how = _walk(side, entry, stop, bars, index)
        freed = bars[-1]["dt"]
        if how == "stop":
            for bar in bars[index:]:
                hit = bar["l"] <= stop if side == "long" else bar["h"] >= stop
                if hit:
                    freed = bar["dt"]
                    break
        open_until.append(freed)

    for trade in trades or []:
        if trade.get("date") and trade.get("date") != day:
            continue
        symbol = trade.get("symbol")
        side = trade.get("side")
        bars = bars_by_symbol.get(symbol) or []
        entry = trade.get("entry")
        stop = trade.get("plannedStop", trade.get("stop"))
        if not symbol or side not in ("long", "short") or not isinstance(entry, (int, float)) or not isinstance(stop, (int, float)):
            continue
        if D.public_blocked(symbol):
            continue
        start = 0
        opened = trade.get("openedAt")
        if opened and bars:
            try:
                moment = datetime.fromisoformat(opened)
            except ValueError:
                moment = None
            if moment is not None:
                for index, bar in enumerate(bars):
                    if bar["dt"] >= moment:
                        start = index
                        break
                else:
                    start = len(bars) - 1
        add(symbol, side, "no_cap", "taken live; no 2R target; exit at close", entry, stop, bars, start)

    for symbol, bars in bars_by_symbol.items():
        if symbol == "SPY" or not bars or D.public_blocked(symbol):
            continue
        for side, index, raw_entry, swing in _vwap_reclaim(bars):
            entry = _slip_entry(side, raw_entry)
            add(symbol, side, "vwap_reclaim", "shadow only", entry, swing, bars, index)
    return rows


def summarize(signals):
    by_variant = {name: [] for name in VARIANTS}
    for row in signals:
        variant = row.get("variant")
        if variant not in by_variant:
            by_variant[variant] = []
        by_variant[variant].append(row.get("r"))
    summary = {}
    for variant, values in by_variant.items():
        stats = M.bootstrap_mean_ci(values)
        stats["variant"] = variant
        stats["meetsPromotionBar"] = False
        summary[variant] = stats
    # The bar is recorded so a reader can see it. meetsPromotionBar stays false
    # on purpose: this log does not promote a variant into the live rules.
    bar = M.promotion_bar()
    return {"byVariant": summary, "promotion": bar}


def _blank():
    return {
        "schemaVersion": 1,
        "disclaimer": (
            "Paper only. Shadow measurement from 5-minute bars. Not a live rule, "
            "not a backtest claim, and not financial advice."
        ),
        "barSize": "5m",
        "slippagePerSide": R["slippage"],
        "signals": [],
        "summary": summarize([]),
    }


def merge_day(document, day, rows):
    document = document if isinstance(document, dict) else _blank()
    kept = [row for row in document.get("signals") or [] if row.get("date") != day]
    kept.extend(rows)
    kept.sort(key=lambda row: (row.get("date") or "", row.get("variant") or "", row.get("symbol") or "", row.get("side") or ""))
    document["schemaVersion"] = 1
    document["signals"] = kept
    document["summary"] = summarize(kept)
    document["slippagePerSide"] = R["slippage"]
    document["barSize"] = "5m"
    document["disclaimer"] = _blank()["disclaimer"]
    text = json.dumps(document)
    if D.public_blocked(text):
        clean = [row for row in kept if not D.public_blocked(json.dumps(row))]
        document["signals"] = clean
        document["summary"] = summarize(clean)
    return document


def _parse_halt(ledger, day):
    if not (ledger.get("day") or {}).get("halted"):
        return None
    for event in ledger.get("events") or []:
        if event.get("type") == "halt" and str(event.get("at") or "").startswith(day):
            try:
                return datetime.fromisoformat(event["at"])
            except ValueError:
                return None
    return None


def _five(symbol, day, fetch):
    _meta, bars = fetch(symbol, "5m", "5d", prepost=False)
    session = [bar for bar in D.session_bars(bars, datetime.fromisoformat(day).date())]
    return D.five_min(session) if session and (session[0]["dt"].minute % 5) else session


def record_session(day=None, bars_by_symbol=None, fetch=None, path=None):
    """Append one session. Pass bars_by_symbol in tests so nothing is fetched."""
    ledger = D.load_json(D.LEDGER, {}) or {}
    watch = D.load_json(D.WATCHLIST, {}) or {}
    if day is None:
        day = (ledger.get("day") or {}).get("date") or (watch.get("date"))
    if not day:
        return None
    names = [row for row in (watch.get("names") or []) if isinstance(row, dict)]
    screened = [row for row in (watch.get("screenedOut") or []) if isinstance(row, dict)]
    trades = [
        trade for trade in (ledger.get("closedTrades") or []) + (ledger.get("openPositions") or [])
        if trade.get("date", day) == day or str(trade.get("openedAt") or "").startswith(day)
    ]
    for trade in trades:
        trade.setdefault("date", day)
    if bars_by_symbol is None:
        fetch = fetch or D.chart
        symbols = {row.get("symbol") for row in names + screened + trades}
        symbols.add("SPY")
        bars_by_symbol = {}
        for symbol in sorted(item for item in symbols if item):
            try:
                bars_by_symbol[symbol] = _five(symbol, day, fetch)
            except (D.DataError, OSError, ValueError, KeyError, TypeError) as err:
                print(f"SHADOW_SKIP {symbol}: {err}")
    equity = ((ledger.get("day") or {}).get("startEquity")
              or (ledger.get("balances") or {}).get("equity")
              or (ledger.get("account") or {}).get("startingEquity")
              or 1000)
    rows = measure_day(
        day,
        bars_by_symbol,
        names,
        screened,
        trades,
        watch.get("spy") or {},
        equity,
        _parse_halt(ledger, day),
    )
    path = path or SHADOW
    document = merge_day(D.load_json(path, _blank()) or _blank(), day, rows)
    text = json.dumps(document)
    if D.public_blocked(text):
        print("SHADOW_SKIP blocked public word")
        return None
    D.save_json(path, document)
    counts = {name: document["summary"]["byVariant"].get(name, {}).get("count", 0) for name in VARIANTS}
    print("SHADOW " + day + " " + " ".join(f"{name}={counts[name]}" for name in VARIANTS))
    return document


def main():
    try:
        record_session()
    except (D.DataError, OSError, ValueError) as err:
        print(f"SHADOW_SKIP {err}")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
