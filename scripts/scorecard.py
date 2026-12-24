#!/usr/bin/env python3
"""Write stocks/scorecard.json, the daily paper P&L scorecard.

Runs after paper settlement (paper-settlement.yml). It only reads files the
books already publish and never changes them:

  swing      stocks/paper/ledger.json        closedTrades, and the equity in
                                             each session's mark event
  day-trade  stocks/day-trade/book.json      closedTrades and dailyLog
                                             (symbol bar-fetch notes on
                                             dailyLog.dataNotes are flagged)
             stocks/day-trade/engine/plans/  the pre-open plan (morning ideas)
             paper-trading/watchlists/       the archived pre-open watchlist
  crypto     stocks/crypto.json              sleeve equity (no trade history
                                             is recorded, so its trades stay empty)

The scorecard date is the latest session that has a swing mark or a day-trade
daily log entry. A missing number is written as null, never guessed. The file
is rewritten only when something other than generatedAt changed, so a rerun
does not commit. Paper only, simulated money. Standard library only.

Each of the swing and day-trade books also carries a riskMetrics object over
all closed trades to date: trade count, mean R with a day-clustered 95% CI,
max drawdown, and the live-minus-backtest expectancy gap (the backtest figure
is paper-trading/practice/backtests/reference_expectancy.json). The existing
fields are unchanged. riskMetrics is measurement only; no gate or size reads it.
"""

from __future__ import annotations

import argparse
import json
import random
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
EASTERN = ZoneInfo("America/New_York")
RECENT_DAYS = 20
DISCLAIMER = "Paper only. Simulated money. Informational only, not financial advice."

SWING_MARK = re.compile(r"Equity \$([0-9,]+(?:\.[0-9]+)?)")
BOOTSTRAP_DRAWS = 2000
BOOTSTRAP_SEED = 20261130
MIN_TRADES = 150
REFERENCE_PATH = Path("paper-trading") / "practice" / "backtests" / "reference_expectancy.json"

PLAN_ROW = re.compile(r"^\|\s*([A-Z][A-Z.\-]{0,6})\s*\|")


def load(path: Path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def money(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return round(float(value), 2)


def day_of(value) -> str | None:
    text = str(value or "")[:10]
    return text if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text) else None


# ---------------------------------------------------------------- swing

def swing_marks(ledger: dict) -> dict[str, float]:
    marks: dict[str, float] = {}
    for event in ledger.get("events") or []:
        if not isinstance(event, dict) or event.get("type") != "mark":
            continue
        day = day_of(event.get("session"))
        found = SWING_MARK.search(str(event.get("detail") or ""))
        if day and found:
            marks[day] = float(found.group(1).replace(",", ""))
    return marks


def swing_r(trade: dict):
    try:
        entry = float(trade["entryPrice"])
        stop = float(trade["stop"])
        shares = float(trade["shares"])
        pnl = float(trade["realizedPnlUsd"])
    except (KeyError, TypeError, ValueError):
        return None
    risk = abs(entry - stop) * shares
    if risk <= 0:
        return None
    return round(pnl / risk, 2)


def swing_day(ledger: dict, day: str) -> dict:
    marks = swing_marks(ledger)
    trades = []
    for t in ledger.get("closedTrades") or []:
        if isinstance(t, dict) and day_of(t.get("exitAt")) == day:
            trades.append({
                "symbol": t.get("symbol"),
                "side": t.get("side") or "long",
                "entry": t.get("entryPrice"),
                "exit": t.get("exitPrice"),
                "rMultiple": swing_r(t),
                "pnlUsd": money(t.get("realizedPnlUsd")),
                "exitReason": t.get("exitReason"),
            })
    equity = marks.get(day)
    earlier = sorted(d for d in marks if d < day)
    if equity is None:
        day_pnl = None
    elif earlier:
        day_pnl = round(equity - marks[earlier[-1]], 2)
    else:
        start = (ledger.get("account") or {}).get("startingCash")
        day_pnl = round(equity - float(start), 2) if isinstance(start, (int, float)) else None
    return {
        "settled": day in marks,
        "equity": money(equity),
        "dayPnlUsd": day_pnl,
        "tradesClosed": trades,
        "openPositions": len(ledger.get("openPositions") or []),
    }


# ---------------------------------------------------------------- day-trade

def day_trade_ideas(root: Path, day: str) -> tuple[list[str] | None, str | None]:
    """Morning idea list: the pre-open plan (about 9:15 ET), else the archived
    pre-open watchlist. The archive is only a fallback because on 2026-12-10 it
    kept an earlier 8:55 ET list that differs from the plan."""
    plan = root / "stocks" / "day-trade" / "engine" / "plans" / f"{day}-preopen.md"
    if plan.exists():
        names = []
        in_table = False
        for line in plan.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                in_table = line.startswith("## Names")
                continue
            m = PLAN_ROW.match(line) if in_table else None
            if m and m.group(1) != "Symbol":
                names.append(m.group(1))
        return names, f"stocks/day-trade/engine/plans/{day}-preopen.md"
    archive = load(root / "paper-trading" / "watchlists" / f"{day}.json")
    if archive and archive.get("phase") == "pre-open":
        names = [n.get("symbol") for n in archive.get("names") or [] if isinstance(n, dict) and n.get("symbol")]
        return names, f"paper-trading/watchlists/{day}.json"
    return None, None


def symbol_fetch_failures(log) -> list:
    """Structured one-symbol bar gaps. Empty when the log has none."""
    found = []
    if not isinstance(log, dict):
        return found
    for note in log.get("dataNotes") or []:
        if not isinstance(note, dict) or note.get("kind") != "symbol_bar_fetch_failed":
            continue
        found.append({
            "symbol": note.get("symbol"),
            "windowStart": note.get("windowStart"),
            "windowEnd": note.get("windowEnd"),
            "openPosition": bool(note.get("openPosition")),
        })
    return found


def day_trade_day(book: dict, root: Path, day: str) -> dict:
    log = next((r for r in book.get("dailyLog") or [] if isinstance(r, dict) and r.get("date") == day), None)
    closed = [t for t in book.get("closedTrades") or [] if isinstance(t, dict)]
    trades = [{
        "symbol": t.get("symbol"),
        "side": t.get("side"),
        "setup": t.get("setup"),
        "entry": t.get("entry"),
        "exit": t.get("exit"),
        "rMultiple": t.get("r"),
        "pnlUsd": money(t.get("pnl")),
        "exitReason": t.get("exitReason"),
    } for t in closed if t.get("date") == day]
    traded = {t.get("symbol") for t in closed if t.get("date") == day}
    traded |= {p.get("symbol") for p in book.get("openPositions") or []
               if isinstance(p, dict) and day_of(p.get("openedAt")) == day}
    ideas, source = day_trade_ideas(root, day)
    out = {
        "reviewed": log is not None,
        "equity": money(log.get("equityEnd")) if log else None,
        "dayPnlUsd": money(log.get("pnl")) if log else None,
        "tradesClosed": trades,
        "ideas": None if ideas is None else [{"symbol": s, "triggered": s in traded} for s in ideas],
        "ideasSource": source,
    }
    if log is not None and log.get("processScore") is not None:
        out["processScore"] = log.get("processScore")
    failures = symbol_fetch_failures(log)
    if failures:
        out["symbolFetchFailures"] = failures
    return out


# ---------------------------------------------------------------- crypto

def crypto_book(crypto: dict | None) -> dict | None:
    if not crypto or not isinstance(crypto.get("sleeve"), dict):
        return None
    sleeve = crypto["sleeve"]
    return {
        "equity": money(sleeve.get("equity")),
        "dayPnlUsd": None,
        "tradesClosed": [],
        "openPositions": len(sleeve.get("positions") or []),
        "asOf": crypto.get("updatedAt"),
        "note": "The crypto sleeve records no trade or equity history, so day P&L is null.",
    }



# ---------------------------------------------------------------- risk metrics

def clustered_mean_ci(rows, draws=BOOTSTRAP_DRAWS, seed=BOOTSTRAP_SEED):
    """Mean R and a day-clustered percentile bootstrap 95% CI.

    rows is [(day, r)]. Whole days are redrawn with replacement, so trades on
    the same day (which share one market) are not treated as independent. Same
    method the backtest harness uses. Fewer than two days has no interval.
    """
    by_day: dict[str, list[float]] = {}
    for day, r in rows:
        by_day.setdefault(day, []).append(float(r))
    n = sum(len(v) for v in by_day.values())
    if n == 0:
        return {"meanR": None, "ci95": None, "days": 0}
    all_r = [x for v in by_day.values() for x in v]
    mean = sum(all_r) / n
    clusters = list(by_day.values())
    if len(clusters) < 2:
        return {"meanR": round(mean, 4), "ci95": None, "days": len(clusters)}
    rng = random.Random(seed)
    sums = [sum(c) for c in clusters]
    counts = [len(c) for c in clusters]
    k = len(clusters)
    means = []
    for _ in range(draws):
        total = cnt = 0
        for _i in range(k):
            j = rng.randrange(k)
            total += sums[j]
            cnt += counts[j]
        means.append(total / cnt)
    means.sort()
    lo = means[int(round(0.025 * (draws - 1)))]
    hi = means[int(round(0.975 * (draws - 1)))]
    return {"meanR": round(mean, 4), "ci95": [round(lo, 4), round(hi, 4)], "days": k}


def max_drawdown(series):
    """Largest peak-to-trough fall of an equity series (list of floats, in order).

    Returns (usd, pct of the peak). The first value counts as a peak.
    """
    peak = None
    worst_usd = worst_pct = 0.0
    for value in series:
        if value is None:
            continue
        peak = value if peak is None or value > peak else peak
        fall = peak - value
        if fall > worst_usd:
            worst_usd = fall
        if peak > 0 and fall / peak > worst_pct:
            worst_pct = fall / peak
    return round(worst_usd, 2), round(100 * worst_pct, 2)


def profit_factor(values):
    """Sum of winning R over the absolute sum of losing R. None with no losing trade (undefined) or no trades."""
    wins = sum(v for v in values if v > 0)
    losses = -sum(v for v in values if v < 0)
    if losses <= 0:
        return None
    return round(wins / losses, 3)


def sharpe(day_returns, periods=252):
    """Annualised Sharpe of per-session returns, risk-free 0. None under 2 sessions or zero variance."""
    xs = [float(x) for x in day_returns if x is not None]
    if len(xs) < 2:
        return None
    mean = sum(xs) / len(xs)
    var = sum((x - mean) ** 2 for x in xs) / (len(xs) - 1)
    if var <= 0:
        return None
    return round(mean / var ** 0.5 * periods ** 0.5, 3)


def proof_status(n: int) -> str:
    return "unproven" if n < MIN_TRADES else "evaluated"


def load_reference(root: Path, book: str):
    ref = load(root / REFERENCE_PATH) or {}
    row = ref.get(book)
    return row if isinstance(row, dict) else None


def risk_metrics(root: Path, book: str, rows, equity_series, basis: str, day_returns=None) -> dict:
    """Risk-adjusted view of one book, all closed trades to date. Additive; no gate reads it.

    rows: [(day, R)]. equity_series: equity in order, starting equity first.
    liveMinusBacktestR is live mean R minus the backtest expectancy in
    reference_expectancy.json, or null when no reference is recorded.
    """
    stats = clustered_mean_ci(rows)
    dd_usd, dd_pct = max_drawdown(equity_series)
    ref = load_reference(root, book)
    ref_r = ref.get("expR") if ref else None
    live = stats["meanR"]
    gap = round(live - float(ref_r), 4) if live is not None and isinstance(ref_r, (int, float)) else None
    out = {
        "tradeCount": len(rows),
        "meanR": live,
        "ci95R": stats["ci95"],
        "ciMethod": f"day-clustered bootstrap, {BOOTSTRAP_DRAWS} draws, seed {BOOTSTRAP_SEED}; whole days redrawn",
        "clusterDays": stats["days"],
        "profitFactor": profit_factor([r for _d, r in rows]),
        "sharpe": sharpe(day_returns or []),
        "sharpeBasis": "annualised (252) mean/stdev of per-session returns, risk-free 0, sessions with a recorded equity change or trade",
        "sharpeSessions": len([x for x in (day_returns or []) if x is not None]),
        "status": proof_status(len(rows)),
        "maxDrawdownUsd": dd_usd,
        "maxDrawdownPct": dd_pct,
        "drawdownBasis": basis,
        "backtestExpectancyR": ref_r,
        "liveMinusBacktestR": gap,
        "backtestRef": ref.get("source") if ref else None,
        "minTradesToJudge": MIN_TRADES,
        "enoughTrades": len(rows) >= MIN_TRADES,
    }
    if len(rows) < MIN_TRADES:
        out["note"] = f"Only {len(rows)} closed trades. Under {MIN_TRADES}, a mean R and its gap to the backtest are not evidence either way."
    return out


def swing_risk(ledger: dict, root: Path) -> dict:
    rows = []
    for t in ledger.get("closedTrades") or []:
        if isinstance(t, dict):
            r = swing_r(t)
            day = day_of(t.get("exitAt"))
            if r is not None and day:
                rows.append((day, r))
    start = (ledger.get("account") or {}).get("startingCash")
    marks = swing_marks(ledger)
    series = ([float(start)] if isinstance(start, (int, float)) else []) + [marks[d] for d in sorted(marks)]
    days = sorted(marks)
    rets = []
    prev = float(start) if isinstance(start, (int, float)) else None
    for d in days:
        if prev:
            rets.append(marks[d] / prev - 1)
        prev = marks[d]
    return risk_metrics(root, "swing", rows, series, "daily session-mark equity (includes open positions at the close)", rets)


def day_trade_risk(book: dict, root: Path) -> dict:
    closed = [t for t in book.get("closedTrades") or [] if isinstance(t, dict)]
    closed.sort(key=lambda t: str(t.get("exitAt") or t.get("date") or ""))
    rows = [(t.get("date"), t["r"]) for t in closed
            if day_of(t.get("date")) and isinstance(t.get("r"), (int, float)) and not isinstance(t.get("r"), bool)]
    account = book.get("account") if isinstance(book.get("account"), dict) else {}
    start = account.get("startingEquity")
    series = []
    equity = float(start) if isinstance(start, (int, float)) else None
    if equity is not None:
        series.append(equity)
        for t in closed:
            if isinstance(t.get("pnl"), (int, float)):
                equity += float(t["pnl"])
                series.append(equity)
    pnl_by_day: dict[str, float] = {}
    for t in closed:
        if day_of(t.get("date")) and isinstance(t.get("pnl"), (int, float)):
            pnl_by_day[t["date"]] = pnl_by_day.get(t["date"], 0.0) + float(t["pnl"])
    for r in book.get("dailyLog") or []:
        if isinstance(r, dict) and day_of(r.get("date")):
            pnl_by_day.setdefault(r["date"], float(r.get("pnl") or 0))
    rets = []
    eq = float(start) if isinstance(start, (int, float)) else None
    for d in sorted(pnl_by_day):
        if eq:
            rets.append(pnl_by_day[d] / eq)
            eq += pnl_by_day[d]
    out = risk_metrics(root, "day-trade", rows, series, "equity after each closed trade (realized, intraday excursions not captured)", rets)
    by_setup = {}
    for t in closed:
        if t.get("setup") and isinstance(t.get("r"), (int, float)):
            by_setup.setdefault(t["setup"], []).append((t.get("date"), t["r"]))
    out["bySetup"] = {
        name: {"tradeCount": len(v), "meanR": round(sum(r for _d, r in v) / len(v), 4),
               "profitFactor": profit_factor([r for _d, r in v]), "status": proof_status(len(v))}
        for name, v in sorted(by_setup.items())
    }
    return out

# ---------------------------------------------------------------- scorecard

def build(root: Path, now: datetime | None = None) -> dict:
    swing = load(root / "stocks" / "paper" / "ledger.json") or {}
    dt = load(root / "stocks" / "day-trade" / "book.json") or {}
    crypto = load(root / "stocks" / "crypto.json")
    marks = swing_marks(swing)
    dt_days = {r.get("date") for r in dt.get("dailyLog") or [] if isinstance(r, dict) and day_of(r.get("date"))}
    days = sorted(set(marks) | dt_days)
    if not days:
        raise SystemExit("scorecard: no settled session found")
    latest = days[-1]

    def books_for(day: str) -> dict:
        out = {"swing": swing_day(swing, day), "day-trade": day_trade_day(dt, root, day)}
        return out

    books = books_for(latest)
    books["swing"]["riskMetrics"] = swing_risk(swing, root)
    books["day-trade"]["riskMetrics"] = day_trade_risk(dt, root)
    try:
        import paper_guardrails as guard

        books["swing"]["reviewFlags"] = {
            "averageLossVsWin": guard.average_loss_flag(swing.get("closedTrades") or []),
            "concentration": guard.concentration_check(swing.get("openPositions") or []),
        }
        books["day-trade"]["reviewFlags"] = {
            "averageLossVsWin": guard.average_loss_flag(dt.get("closedTrades") or []),
            "concentration": guard.concentration_check(dt.get("openPositions") or []),
        }
    except Exception:
        pass
    cb = crypto_book(crypto)
    if cb is not None:
        books["crypto"] = cb
    recent = []
    for day in days[-RECENT_DAYS:][::-1]:
        b = books_for(day)
        recent.append({
            "date": day,
            "swing": {k: b["swing"][k] for k in ("equity", "dayPnlUsd")} | {"trades": len(b["swing"]["tradesClosed"])},
            "day-trade": {k: b["day-trade"][k] for k in ("equity", "dayPnlUsd")} | {"trades": len(b["day-trade"]["tradesClosed"])},
        })
    moment = now or datetime.now(EASTERN)
    return {
        "schemaVersion": 1,
        "date": latest,
        "timezone": "America/New_York",
        "generatedAt": moment.astimezone(EASTERN).isoformat(timespec="seconds"),
        "disclaimer": DISCLAIMER,
        "books": books,
        "recent": recent,
    }


def write_if_changed(card: dict, out: Path) -> bool:
    old = load(out)
    if old is not None:
        a = {k: v for k, v in card.items() if k != "generatedAt"}
        b = {k: v for k, v in old.items() if k != "generatedAt"}
        if a == b:
            return False
    out.write_text(json.dumps(card, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Write the daily paper P&L scorecard.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--out", default="")
    args = parser.parse_args(argv)
    root = Path(args.root)
    out = Path(args.out) if args.out else root / "stocks" / "scorecard.json"
    card = build(root)
    changed = write_if_changed(card, out)
    b = card["books"]
    print(f"scorecard {card['date']}: swing day P&L {b['swing']['dayPnlUsd']} equity {b['swing']['equity']}; "
          f"day-trade day P&L {b['day-trade']['dayPnlUsd']} equity {b['day-trade']['equity']}; "
          f"{'written' if changed else 'unchanged'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
