#!/usr/bin/env python3
"""Dry-run paper decision evaluation. Does not write ledgers or place orders."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "stocks" / "day-trade" / "engine" / "scripts"))

import paper_guardrails as guard

EASTERN = ZoneInfo("America/New_York")


def _load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def dry_run(day=None):
    os.environ["PAPER_DECISION_LOG_DISABLE"] = "1"
    now = datetime.now(EASTERN)
    session = day or now.date().isoformat()
    records = []

    day_ledger = _load(ROOT / "stocks" / "day-trade" / "engine" / "ledger.json")
    watch = _load(ROOT / "stocks" / "day-trade" / "engine" / "watchlist.json")
    paused = ((day_ledger.get("entriesPaused") or {}).get("entries_paused") is True)
    for name in watch.get("names") or []:
        symbol = name.get("symbol")
        block = None
        if paused:
            block = "entries paused since %s: %s" % (
                (day_ledger.get("entriesPaused") or {}).get("since"),
                (day_ledger.get("entriesPaused") or {}).get("reason") or "new entries are paused",
            )
        record = guard.evaluate_new_entry(
            ticker=symbol,
            side="long",
            entry=name.get("price") or name.get("ref"),
            stop=(name.get("triggers") or {}).get("long", {}).get("stop") or name.get("orLow"),
            target=(name.get("triggers") or {}).get("long", {}).get("target"),
            shares=0,
            equity=(day_ledger.get("balances") or {}).get("equity"),
            existing_block=block or "dry-run: live day-trade entries stay paused; no order simulated",
            data_ok=True,
            entry_type="STOP_LIMIT",
            timestamp=now.isoformat(timespec="seconds"),
            day=session,
            thesis="Day-trade dry-run of the existing watchlist rules",
            invalidation_price=name.get("orLow") or 0.0,
            setup="day-trade watchlist",
            log=False,
        )
        record.pop("_allowed", None)
        record.pop("_shares", None)
        records.append(record)

    snap = _load(ROOT / "stocks" / "oversold.json")
    book = _load(ROOT / "stocks" / "paper" / "ledger.json")
    market = snap.get("market") or {}
    rows = [row for row in (snap.get("stocks") or []) if row.get("swingEligible")][:5]
    if not rows:
        records.append(guard.decision_record(
            decision="HOLD",
            ticker="",
            rationale="dry-run: no swing-eligible name on the published snapshot",
            data_checks_passed=True,
            timestamp=now.isoformat(timespec="seconds"),
            entry_type="LIMIT",
        ))
    sys.path.insert(0, str(ROOT / "scripts"))
    import update_oversold_stocks as scan  # noqa: F401  # imported only if the hyphen-free alias exists
    return records


def main():
    # Import the screener module by path because the filename has hyphens.
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "update_oversold_stocks", ROOT / "scripts" / "update-oversold-stocks.py"
    )
    scan = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scan)

    os.environ["PAPER_DECISION_LOG_DISABLE"] = "1"
    now = datetime.now(EASTERN)
    session = now.date().isoformat()
    records = []

    day_ledger = _load(ROOT / "stocks" / "day-trade" / "engine" / "ledger.json")
    watch = _load(ROOT / "stocks" / "day-trade" / "engine" / "watchlist.json")
    paused = ((day_ledger.get("entriesPaused") or {}).get("entries_paused") is True)
    pause_reason = None
    if paused:
        pause_reason = "entries paused since %s: %s" % (
            (day_ledger.get("entriesPaused") or {}).get("since"),
            (day_ledger.get("entriesPaused") or {}).get("reason") or "new entries are paused",
        )
    for name in (watch.get("names") or [])[:4]:
        symbol = name.get("symbol")
        long_trig = ((name.get("triggers") or {}).get("long") or {})
        stop = long_trig.get("stop") or name.get("orLow")
        entry = long_trig.get("trigger") or name.get("price")
        record = guard.evaluate_new_entry(
            ticker=symbol,
            side="long",
            entry=entry,
            stop=stop,
            shares=0,
            equity=(day_ledger.get("balances") or {}).get("equity"),
            existing_block=pause_reason,
            data_ok=bool(entry and stop),
            data_reason=None if (entry and stop) else "market data is missing a trigger or stop",
            entry_type="STOP_LIMIT",
            timestamp=now.isoformat(timespec="seconds"),
            day=session,
            setup="ORB",
            log=False,
        )
        record.pop("_allowed", None)
        record.pop("_shares", None)
        records.append(record)

    snap = _load(ROOT / "stocks" / "oversold.json")
    book = _load(ROOT / "stocks" / "paper" / "ledger.json")
    market = snap.get("market") or {}
    eligible = [row for row in (snap.get("stocks") or []) if row.get("swingEligible")]
    if not eligible:
        flat = guard.decision_record(
            decision="HOLD",
            ticker="SPY",
            rationale="dry-run: no swing-eligible name; SPY vs 200-day is "
            + str(market.get("vsSma200")),
            data_checks_passed=True,
            timestamp=now.isoformat(timespec="seconds"),
            entry_type="LIMIT",
        )
        records.append(flat)
        if not (book.get("openPositions") or book.get("workingOrders")):
            records.append(guard.decision_record(
                decision="HOLD",
                ticker="",
                rationale="flat swing paper book",
                data_checks_passed=True,
                timestamp=now.isoformat(timespec="seconds"),
                entry_type="LIMIT",
            ))
    for row in eligible[:3]:
        verdict = scan.consider_swing_paper_order(row, book, market)
        verdict.pop("_allowed", None)
        verdict.pop("_shares", None)
        records.append(verdict)

    for record in records:
        print(json.dumps(record, separators=(",", ":"), ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
