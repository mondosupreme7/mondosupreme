#!/usr/bin/env python3
"""Export a public, paper-only snapshot of the day-trade book for /stocks/day-trade/ (book.json)."""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dtlib as D

BASE = D.BOOK


def rd(name):
    with open(os.path.join(BASE, name)) as f:
        return f.read()


def latest(folder):
    fs = sorted(f for f in glob.glob(os.path.join(BASE, folder, "*.md")) if re.search(r"/\d{4}-\d{2}-\d{2}\.md$", f))
    if not fs:
        return None, None
    with open(fs[-1]) as f:
        return os.path.basename(fs[-1])[:-3], f.read()


def build():
    led = json.loads(rd("ledger.json"))
    rules = rd("rules.md")
    ver = re.search(r"\(v([\d.]+)\)", rules.splitlines()[0])
    plan_date, plan_md = latest("plans")
    review_date, review_md = latest("reviews")
    try:
        watch = json.loads(rd("watchlist.json"))
    except Exception:
        watch = {}
    day = led.get("day") or {}
    balances = led.get("balances") or {}
    return {
        "schemaVersion": 1,
        "generatedAt": balances.get("asOf") or D.now_et().isoformat(timespec="seconds"),
        "stale": bool(led.get("stale")),
        "staleReason": led.get("staleReason") or "",
        "disclaimer": "Paper only. Simulated trades from 1-minute bars. Informational only, not financial advice. No edge found in the v1.1 baseline backtest; no claim these setups make money.",
        "rulesVersion": ver.group(1) if ver else None,
        "rulesSummary": [
            "Intraday only; flat by 3:55 PM ET (12:55 PM on early closes).",
            "Two setups: 5-minute opening-range breakout (9:35-11:00 AM) and VWAP reclaim/rejection (10:30 AM-3:30 PM).",
            "Watchlist: gap of at least 3% with relative volume of at least 2x, price $5+, $50M+ average dollar volume, no leveraged or inverse ETFs.",
            "Longs only when SPY's prior close is above its 20-day average and SPY is above VWAP; shorts only when SPY is below VWAP.",
            "From the 2026-12-11 open, each new paper trade risks 0.5% of equity, cash only. Notional cannot exceed available cash. Target stays 2:1, breakeven at +1R. Skip a stop wider than 2.5% or a size that rounds to 0 shares.",
            "Max 3 trades a day, 2 open at once, stop for the day at -4%.",
            "0.05% slippage on entries and stops; stop assumed first if a bar hits both.",
            "New entries are paused from 2026-12-11 until a variant passes the pre-registered backtest bar and fresh forward paper testing. A separate gate blocks new entries when equity is 10% or more below its peak.",
        ],
        "account": {k: led.get("account", {}).get(k) for k in ("startingEquity", "openedOn", "currency")},
        "balances": balances,
        "today": {k: day.get(k) for k in ("date", "trades", "wins", "losses", "realizedPnl", "halted", "haltReason", "lastProcessedBarEt", "blocked")},
        "openPositions": led.get("openPositions", []),
        "closedTrades": led.get("closedTrades", []),
        "dailyLog": led.get("dailyLog", []),
        "entryGate": D.public_entry_gate(led),
        "watchlist": {key: value for key, value in watch.items() if key != "screenedOut"} if isinstance(watch, dict) else watch,
        "latestPlan": {"date": plan_date, "markdown": plan_md},
        "latestReview": {"date": review_date, "markdown": review_md},
    }


def main(dest=None):
    out = build()
    text = json.dumps(out, indent=1)
    hit = D.public_blocked(text)
    if hit:
        print(f"blocked word in export: {hit}", file=sys.stderr)
        return 1
    for name in ("ledger.md", "rules.md"):
        path = os.path.join(BASE, name)
        if os.path.exists(path):
            with open(path) as handle:
                hit = D.public_blocked(handle.read())
            if hit:
                print(f"blocked word in {name}: {hit}", file=sys.stderr)
                return 1
    dest = dest or (sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else D.PUBLIC_BOOK)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w") as f:
        f.write(text + "\n")
    print(dest, len(text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
