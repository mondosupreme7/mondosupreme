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
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
EASTERN = ZoneInfo("America/New_York")
RECENT_DAYS = 20
DISCLAIMER = "Paper only. Simulated money. Informational only, not financial advice."

SWING_MARK = re.compile(r"Equity \$([0-9,]+(?:\.[0-9]+)?)")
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
