#!/usr/bin/env python3
"""Point-in-time replay of the swing scan. Manual only. Not scheduled.

For each of the last NYSE sessions, rebuild the scan from daily bars that
were already printed, run the live gate functions, and walk the book's
entry, stop, target, and time-stop forward on later bars. Paper only.
No orders, no broker, and no change to a live threshold.

    python3 scripts/replay-swing-scan.py
    python3 scripts/replay-swing-scan.py --sessions 60 --as-of 2026-12-03
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import paper_measure as measure
import paper_settlement as settle

EASTERN = ZoneInfo("America/New_York")
SCREENER_PATH = ROOT / "scripts" / "update-oversold-stocks.py"
OUT_DIR = ROOT / "paper-trading" / "replay"
# 0.05% per side, the same cost the day-trade book applies as slippage and the
# settlement script now applies to the swing book. Measurement only: it changes
# the R this replay reports, not a gate, an entry, a stop, a target or a size.
COST_PER_SIDE = float(settle.DEFAULT_COST_PER_SIDE_PCT) / 100.0


def load_scan():
    spec = importlib.util.spec_from_file_location("update_oversold_stocks", SCREENER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scan = load_scan()


def bars_on_or_before(bars, day):
    """Bars whose session date is on or before day. Later bars are not visible."""
    token = day.isoformat()
    kept = []
    for bar in bars or []:
        if not isinstance(bar, dict) or "time" not in bar:
            continue
        if scan.trading_date(bar["time"]) <= token:
            kept.append(bar)
    return kept


def earnings_soon(session, dates):
    """A report date inside the live earnings window, using only that window.

    Dates before the session are already out. Dates past the window are not
    a skip. The window length is the live parameter, not a second copy.
    """
    window = int(scan.swing_param("gates.earningsWindowDays", 7))
    soon = None
    for raw in dates or []:
        try:
            moment = date.fromisoformat(str(raw)[:10])
        except ValueError:
            continue
        delta = (moment - session).days
        if 0 <= delta <= window and (soon is None or moment.isoformat() < soon):
            soon = moment.isoformat()
    return soon


def apply_gates(row, soon=None, sector=""):
    """The live flag builder and finalize_swing. Thresholds stay in that module."""
    facts = {"earningsSoon": soon} if soon else {}
    row["flags"] = scan.build_flags(row, facts)
    if sector and not row.get("sector"):
        row["sector"] = sector
    scan.finalize_swing(row)
    return row


def _num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def funnel(rows):
    """How many names reached each live gate, in the order finalize_swing uses."""
    min_dollar = float(scan.swing_param("liquidity.minPromotedDollarVolume", 20000000))
    min_cushion = float(scan.swing_param("gates.minAbove200Pct", 5))
    max_pullback = float(scan.swing_param("gates.maxPullback21Pct", -15))
    min_signals = int(scan.swing_param("gates.minConfirmingSignals", 2))
    min_score = float(scan.swing_param("gates.minAdjustedScore", 36))
    min_reward = float(scan.swing_param("gates.minRewardRisk", 2.0))
    earnings = scan.earnings_flag_label()

    def confirming(row):
        return [label for label in (row.get("swingSignals") or []) if label not in scan.SWING_CONTEXT]

    checks = [
        ("noShock", lambda row: not row.get("shock") and "Falling knife" not in (row.get("flags") or []) and row.get("planStyle") != "none"),
        ("earningsClear", lambda row: earnings not in (row.get("flags") or [])),
        ("liquidity", lambda row: _num(row.get("avgDollarVolume")) and row["avgDollarVolume"] >= min_dollar),
        ("trend", lambda row: row.get("above200") and row.get("sma200Rising") is True and _num(row.get("vsSma200")) and row["vsSma200"] >= min_cushion),
        ("pullback", lambda row: _num(row.get("drop21")) and row["drop21"] > max_pullback),
        ("volumeReversal", lambda row: "Volume reversal" in (row.get("swingSignals") or [])),
        ("confirming", lambda row: len(confirming(row)) >= min_signals),
        ("score", lambda row: _num(row.get("swingScore")) and row["swingScore"] >= min_score),
        ("rewardRisk", lambda row: _num(row.get("rewardRisk")) and row["rewardRisk"] >= min_reward),
        ("plannedEntry", lambda row: scan.entry_is_planned(row)),
    ]
    stages = {"analyzed": len(rows)}
    passing = list(rows)
    for name, check in checks:
        passing = [row for row in passing if check(row)]
        stages[name] = len(passing)
    stages["swingEligible"] = sum(1 for row in rows if row.get("swingEligible"))
    return stages


def _pick_from(row, session):
    return {
        "symbol": row.get("symbol"),
        "status": "open",
        "pickedOn": session.isoformat(),
        "priceAtPick": row.get("price"),
        "entryLow": row.get("entryLow"),
        "entryHigh": row.get("entryHigh"),
        "entryStyle": row.get("planStyle") or "limit",
        "stop": row.get("stop"),
        "target": row.get("target"),
    }


def _trade_r(pick, cost=0.0):
    """R of one closed pick. cost is the fraction paid on each side.

    The buy fills at fill * (1 + cost) and the exit is exit * (1 - cost), the
    way the day-trade book applies slippage. R divides by the risk from the
    slipped fill to the stop, as the day-trade harness does. cost=0 is the
    gross R the replay reported before costs.
    """
    fill = pick.get("fillPrice")
    stop = pick.get("stop")
    ret = pick.get("returnPct")
    if not (_num(fill) and _num(stop) and _num(ret)) or pick.get("status") != "closed":
        return None
    if pick.get("outcome") == "never filled":
        return None
    exit_px = fill * (1.0 + ret / 100.0) * (1.0 - cost)
    entry_px = fill * (1.0 + cost)
    risk = entry_px - stop
    if risk <= 0:
        return None
    return round((exit_px - entry_px) / risk, 4)


def simulate_picks(picks, bars_by_symbol, cost=COST_PER_SIDE):
    """Forward fills and exits through the live pick evaluator. save stays off."""
    document = {"picks": [dict(pick) for pick in picks]}
    scan.evaluate_picks(bars_by_symbol, document, save=False)
    trades = []
    filled = 0
    never = 0
    pending = 0
    for pick in document["picks"]:
        outcome = pick.get("outcome")
        if pick.get("filledOn"):
            filled += 1
        if outcome == "never filled":
            never += 1
        elif pick.get("status") == "open" and not pick.get("filledOn"):
            pending += 1
        multiple = _trade_r(pick, cost)
        if multiple is None:
            continue
        trades.append({
            "symbol": pick.get("symbol"),
            "pickedOn": pick.get("pickedOn"),
            "filledOn": pick.get("filledOn"),
            "closedOn": pick.get("closedOn"),
            "outcome": outcome,
            "r": multiple,
            "rGross": _trade_r(pick, 0.0),
        })
    return {
        "filled": filled,
        "neverFilled": never,
        "pendingWindow": pending,
        "trades": trades,
    }


def replay_sessions(sessions, bars_by_symbol, earnings, sectors, spy_bars, cost=COST_PER_SIDE):
    """Rebuild each session from bars dated on or before that close."""
    per_session = []
    closed_days = []
    all_trades = []
    for session in sessions:
        spy_slice = bars_on_or_before(spy_bars, session)
        market = scan.market_from_bars(spy_slice)
        regime = scan.regime_block(market)
        closed = bool(regime and regime.get("newEntriesBlocked"))
        if closed:
            closed_days.append(session.isoformat())
        rows = []
        for symbol, series in bars_by_symbol.items():
            if symbol in scan.EXCLUDE or symbol == "RCL":
                continue
            sliced = bars_on_or_before(series, session)
            if len(sliced) < int(scan.swing_param("liquidity.minBars", 60)):
                continue
            if scan.trading_date(sliced[-1]["time"]) != session.isoformat():
                continue
            try:
                row = scan.analyze(symbol, sliced, symbol, "NYSE")
            except (RuntimeError, ZeroDivisionError, ValueError, KeyError, IndexError):
                continue
            row.pop("series", None)
            row.pop("why", None)
            row.pop("chips", None)
            apply_gates(row, earnings_soon(session, earnings.get(symbol)), sectors.get(symbol) or "")
            rows.append(row)
        stages = funnel(rows)
        official = scan.official_picks(rows, market or None)
        picks = [_pick_from(row, session) for row in official]
        forward = {symbol: bars_by_symbol.get(symbol) or [] for symbol in {pick["symbol"] for pick in picks}}
        sim = simulate_picks(picks, forward, cost) if picks else {"filled": 0, "neverFilled": 0, "pendingWindow": 0, "trades": []}
        decided = sim["filled"] + sim["neverFilled"]
        per_session.append({
            "date": session.isoformat(),
            "regimeClosed": closed,
            "vsSma200": market.get("vsSma200") if market else None,
            "analyzed": stages["analyzed"],
            "funnel": stages,
            "official": len(official),
            "filled": sim["filled"],
            "neverFilled": sim["neverFilled"],
            "pendingWindow": sim["pendingWindow"],
            "fillRate": round(sim["filled"] / decided, 4) if decided else None,
        })
        all_trades.extend(sim["trades"])
    stats = measure.bootstrap_mean_ci([trade["r"] for trade in all_trades])
    gross_stats = measure.bootstrap_mean_ci([trade["rGross"] for trade in all_trades])
    official_total = sum(item["official"] for item in per_session)
    filled_total = sum(item["filled"] for item in per_session)
    decided_total = filled_total + sum(item["neverFilled"] for item in per_session)
    funnel_totals = {}
    for item in per_session:
        for key, value in item["funnel"].items():
            funnel_totals[key] = funnel_totals.get(key, 0) + value
    return {
        "schemaVersion": 1,
        "disclaimer": (
            "Paper only. Point-in-time swing replay. Not a live order, not a performance claim, "
            "and not financial advice. Gates are the live scan functions."
        ),
        "sessions": len(sessions),
        "sessionStart": sessions[0].isoformat() if sessions else None,
        "sessionEnd": sessions[-1].isoformat() if sessions else None,
        "regimeClosedDays": closed_days,
        "funnelTotals": funnel_totals,
        "official": official_total,
        "filled": filled_total,
        "fillRate": round(filled_total / decided_total, 4) if decided_total else None,
        "perSession": per_session,
        "trades": all_trades,
        "costPerSidePct": round(cost * 100, 4),
        "r": stats,
        "rGross": gross_stats,
        "promotion": measure.promotion_bar(),
    }


def recent_sessions(as_of, count):
    if isinstance(as_of, datetime):
        moment = settle.as_eastern(as_of)
    elif isinstance(as_of, date):
        moment = datetime(as_of.year, as_of.month, as_of.day, 20, 0, tzinfo=EASTERN)
    else:
        moment = settle.eastern_now()
    last = settle.last_closed_session(moment)
    days = []
    while last is not None and len(days) < count:
        days.append(last)
        last = settle.previous_nyse_session(last)
    days.reverse()
    return days


def _chart_url(symbol):
    return (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        + urllib.parse.quote(symbol)
        + "?range=2y&interval=1d&includePrePost=false&events=earn"
    )


def _earn_dates(result):
    events = result.get("events") if isinstance(result, dict) else None
    earnings = events.get("earnings") if isinstance(events, dict) else None
    found = []
    if isinstance(earnings, dict):
        for value in earnings.values():
            if isinstance(value, dict) and value.get("date"):
                moment = datetime.fromtimestamp(int(value["date"]), EASTERN).date()
                found.append(moment.isoformat())
    return sorted(set(found))


def fetch_symbol(symbol, gate, opener, allow_etf=False):
    gate.wait()
    payload = json.loads(scan.read_url(opener, _chart_url(symbol), 30, attempts=4))
    result = ((payload.get("chart") or {}).get("result") or [None])[0]
    if not isinstance(result, dict):
        raise RuntimeError("empty chart")
    meta = result.get("meta") or {}
    name = meta.get("shortName") or meta.get("longName") or ""
    if isinstance(name, str) and scan.BANNED_NAME.search(name):
        raise RuntimeError("removed name")
    allowed = {None, "EQUITY", "ETF"} if allow_etf else {None, "EQUITY"}
    if meta.get("instrumentType") not in allowed:
        raise RuntimeError("not an equity")
    if meta.get("currency") not in (None, "USD"):
        raise RuntimeError("not USD")
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    bars = []
    for index, moment in enumerate(timestamps):
        try:
            opened = float(quote["open"][index])
            high = float(quote["high"][index])
            low = float(quote["low"][index])
            close = float(quote["close"][index])
            volume = float(quote["volume"][index] or 0)
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if min(opened, high, low, close) <= 0 or volume < 0:
            continue
        bars.append({
            "time": int(moment),
            "open": opened,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        })
    sector = ""
    return bars, _earn_dates(result), sector


def fetch_many(symbols, cache_path):
    cache = {}
    if cache_path and cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            cache = {}
    gate = scan.Gate(scan.CHART_GAP)
    opener = urllib.request.build_opener()
    bars = {}
    earnings = {}
    missing = [symbol for symbol in symbols if symbol not in cache]
    print(f"Fetching {len(missing)} symbols ({len(symbols) - len(missing)} cached).", flush=True)
    for index, symbol in enumerate(missing, start=1):
        try:
            got, earned, _sector = fetch_symbol(symbol, gate, opener, allow_etf=(symbol == "SPY"))
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError, ValueError) as err:
            cache[symbol] = {"error": str(err).splitlines()[0][:120]}
        else:
            cache[symbol] = {"bars": got, "earnings": earned}
        if cache_path and index % 50 == 0:
            cache_path.write_text(json.dumps(cache), encoding="utf-8")
            print(f"Fetched {index} of {len(missing)}.", flush=True)
    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache), encoding="utf-8")
    for symbol in symbols:
        item = cache.get(symbol) or {}
        if item.get("bars"):
            bars[symbol] = item["bars"]
            earnings[symbol] = item.get("earnings") or []
    return bars, earnings


def fetch_earnings_calendar(start, end, fetch=None):
    """Report dates from the same Nasdaq calendar the live scan uses.

    Only the symbol and the calendar date are kept. A date is later applied
    only when it falls inside the live earnings window for that session.
    """
    def default_fetch(day):
        opener = default_fetch.opener
        url = scan.NASDAQ_EARNINGS.format(day=day.isoformat())
        payload = json.loads(scan.read_url(opener, url, 25, attempts=3, user_agent=scan.NASDAQ_UA))
        data = payload.get("data") if isinstance(payload, dict) else None
        found = []
        for row in (data or {}).get("rows") or []:
            symbol = row.get("symbol") if isinstance(row, dict) else None
            if isinstance(symbol, str) and symbol.strip():
                found.append(symbol.strip().upper())
        return found

    default_fetch.opener = urllib.request.build_opener()
    fetch = fetch or default_fetch
    earnings = {}
    day = start
    while day <= end:
        try:
            symbols = fetch(day)
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError, ValueError):
            symbols = []
        for symbol in symbols or []:
            symbol = str(symbol).upper()
            for form in {symbol, symbol.replace(".", "-"), symbol.replace("-", ".")}:
                if form in scan.EXCLUDE or form == "RCL":
                    continue
                earnings.setdefault(form, [])
                if day.isoformat() not in earnings[form]:
                    earnings[form].append(day.isoformat())
        day += timedelta(days=1)
    return earnings


def fetch_sectors(symbols):
    """Best-effort Yahoo quote sectors. A miss leaves the live Unknown bucket."""
    sectors = {}
    opener = urllib.request.build_opener()
    chunk = 40
    for start in range(0, len(symbols), chunk):
        batch = symbols[start:start + chunk]
        url = "https://query1.finance.yahoo.com/v7/finance/quote?symbols=" + urllib.parse.quote(",".join(batch))
        try:
            payload = json.loads(scan.read_url(opener, url, 20, attempts=2))
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError, ValueError):
            continue
        for quote in ((payload.get("quoteResponse") or {}).get("result") or []):
            symbol = quote.get("symbol")
            sector = quote.get("sector")
            if symbol and isinstance(sector, str) and sector.strip():
                sectors[symbol] = sector.strip()
    return sectors


def write_report(report, as_of):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stem = OUT_DIR / f"swing-replay-{as_of.isoformat()}"
    text = json.dumps(report, indent=2) + "\n"
    if '"symbol": "RCL"' in text or "Royal Caribbean" in text or "E*TRADE" in text:
        raise RuntimeError("replay report mentioned a removed name")
    stem.with_suffix(".json").write_text(text, encoding="utf-8")
    stats = report.get("r") or {}
    ci = stats.get("ci95")
    ci_text = "n/a" if not ci else f"{ci[0]} to {ci[1]}"
    lines = [
        f"Swing scan replay through {as_of.isoformat()}",
        "Paper only. Not a live order and not a performance claim.",
        f"Sessions: {report.get('sessions')} ({report.get('sessionStart')} through {report.get('sessionEnd')}).",
        f"Regime gate closed on {len(report.get('regimeClosedDays') or [])} sessions: "
        + ", ".join(report.get("regimeClosedDays") or [])
        + ".",
        "Funnel totals (a name is counted on each session it reached):",
    ]
    for key, value in (report.get("funnelTotals") or {}).items():
        lines.append(f"  {key}: {value}")
    lines += [
        f"Official picks: {report.get('official')}. Filled: {report.get('filled')}. Fill rate: {report.get('fillRate')}.",
        f"Costs: {report.get('costPerSidePct')}% per side on the fill and the exit (the day-trade book's slippage). R below is net of costs.",
        f"Closed trades with an R: {stats.get('count')}. Mean R: {stats.get('meanR')}. Bootstrap 95% CI: {ci_text}.",
        f"Gross of costs: mean R {(report.get('rGross') or {}).get('meanR')}.",
        report.get("promotion", {}).get("rule", ""),
        "Earnings skips use the Nasdaq earnings calendar the live scan uses. A report date inside the live window blocks the name. Dates that calendar does not list are not invented.",
    ]
    stem.with_suffix(".txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return stem.with_suffix(".json"), stem.with_suffix(".txt")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Point-in-time swing scan replay. Manual only.")
    parser.add_argument("--sessions", type=int, default=60)
    parser.add_argument("--as-of", default="", help="YYYY-MM-DD. Defaults to the last closed NYSE session.")
    parser.add_argument("--cache", default="/tmp/swing-replay-cache.json")
    parser.add_argument("--cost-pct", type=float, default=COST_PER_SIDE * 100, help="Cost per side in percent. 0 is gross.")
    parser.add_argument("--max-symbols", type=int, default=0, help="Debug cap. 0 uses the full universe.")
    args = parser.parse_args(argv)
    as_of = date.fromisoformat(args.as_of) if args.as_of else None
    moment = datetime(as_of.year, as_of.month, as_of.day, 20, 0, tzinfo=EASTERN) if as_of else settle.eastern_now()
    sessions = recent_sessions(moment, max(1, args.sessions))
    if not sessions:
        print("No closed NYSE session.")
        return 1
    saved = json.loads((ROOT / "scripts" / "universe.json").read_text(encoding="utf-8"))
    universe = saved.get("symbols") if isinstance(saved, dict) else []
    symbols = [symbol for symbol in universe if symbol not in scan.EXCLUDE and symbol != "RCL"]
    if args.max_symbols:
        symbols = symbols[:args.max_symbols]
    symbols = ["SPY"] + [symbol for symbol in symbols if symbol != "SPY"]
    try:
        bars, earnings = fetch_many(symbols, Path(args.cache) if args.cache else None)
    except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError) as err:
        print("Replay fetch failed (" + str(err).splitlines()[0][:200] + "). No report written.")
        return 1
    window = int(scan.swing_param("gates.earningsWindowDays", 7))
    try:
        calendar = fetch_earnings_calendar(sessions[0], sessions[-1] + timedelta(days=window))
    except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError) as err:
        print("Earnings calendar failed (" + str(err).splitlines()[0][:160] + "). Names are not treated as clear.")
        calendar = {}
    if not calendar:
        print("No earnings dates. The earnings gate is not treated as clear.")
        return 1
    for symbol, dates in calendar.items():
        earnings[symbol] = sorted(set((earnings.get(symbol) or []) + dates))
    print(f"Earnings dates for {len(calendar)} symbols.", flush=True)
    spy = bars.pop("SPY", [])
    if len(spy) < 200:
        print("SPY history is shorter than 200 sessions. No report written.")
        return 1
    sectors = {}
    try:
        sectors = fetch_sectors(list(bars))
    except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError, ValueError) as err:
        print("Sector lookup failed (" + str(err).splitlines()[0][:160] + "). Unknown sectors stay on the live cap.")
    print(f"Replaying {len(sessions)} sessions on {len(bars)} names. Sectors known: {len(sectors)}.", flush=True)
    report = replay_sessions(sessions, bars, earnings, sectors, spy, args.cost_pct / 100.0)
    report["pricedSymbols"] = len(bars)
    report["sectorsKnown"] = len(sectors)
    json_path, text_path = write_report(report, sessions[-1])
    print(text_path.read_text(encoding="utf-8"))
    print(json_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
