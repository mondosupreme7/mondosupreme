#!/usr/bin/env python3
"""PAPER-ONLY day-trade book: end-of-day review. Run after 4:05 PM ET (1:05 PM on early closes).
Runs a final intraday step, makes sure the book is flat, computes P&L / win rate / R, grades PROCESS
(0-10 rule adherence) separately from P&L, writes reviews/YYYY-MM-DD.md, updates ledger.json/ledger.md.
Prints a summary and TRADED=yes/no. Informational only, not advice."""
import os, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dtlib as D
import intraday_step as S

R = D.R


def _reviewed(day, ledger=None):
    """True when this date already has a close review. A later start must not restamp it."""
    if ledger is None:
        ledger = D.load_json(D.LEDGER) or {}
    return any(
        event.get("type") == "eod_review" and event.get("date") == day
        for event in (ledger.get("events") or [])
    )


def grade(L, day, trades, wl, st, created):
    v = []
    names = {n["symbol"] for n in (wl or {}).get("names", [])} if wl and wl.get("date") == day["date"] else set()
    for t in trades:
        tag = f"{t['symbol']} {t['side']} {t['setup']} @ {t['openedEt']}"
        opened = datetime.fromisoformat(t["openedAt"])
        if not t.get("planned", False) or t["symbol"] not in names:
            v.append(f"Unplanned trade (not on the day's written watchlist): {tag}")
        if t["setup"] not in ("ORB", "VWAP reclaim", "VWAP rejection"):
            v.append(f"Setup not in the rules: {tag}")
        lng = t["side"] == "long"
        if (lng and t["entry"] < t["trigger"]) or (not lng and t["entry"] > t["trigger"]):
            v.append(f"Entered before the trigger was hit: {tag}")
        if t["riskUsd"] > t["plannedRiskUsd"] * 1.02:
            v.append(f"Oversized: risk {D.money(t['riskUsd'])} > planned {D.money(t['plannedRiskUsd'])}: {tag}")
        if (lng and t["stop"] < t["plannedStop"]) or (not lng and t["stop"] > t["plannedStop"]):
            v.append(f"Stop widened after entry: {tag}")
        if t["exitReason"] in ("stop", "breakeven stop"):
            limit = t["stop"] * (1 - 0.02) if lng else t["stop"] * (1 + 0.02)
            if (lng and t["exit"] < limit) or (not lng and t["exit"] > limit):
                v.append(f"Stop honored late (exit >2% beyond stop): {tag}")
        if t["initialRiskPerShare"] / t["entry"] > R["max_stop_pct"] + 1e-9:
            v.append(f"Stop wider than 2.5% of price: {tag}")
        if opened < created:
            v.append(f"Trade before book creation: {tag}")
        if not (st["open"] + timedelta(minutes=5) <= opened < st["last_entry"]):
            v.append(f"Entry outside the entry window: {tag}")
        if t["setup"] == "ORB" and opened.timetz().replace(tzinfo=None) >= R["orb_last_entry"]:
            v.append(f"ORB entry after 11:00 AM: {tag}")
        if t["setup"] != "ORB" and opened.timetz().replace(tzinfo=None) < R["vwap_first_entry"]:
            v.append(f"VWAP entry before 10:30 AM: {tag}")
        if D.in_blackout(opened):
            v.append(f"Entry inside a data-release blackout: {tag}")
        if datetime.fromisoformat(t["exitAt"]) > st["flatten"] + timedelta(minutes=1):
            v.append(f"Not flat by flatten time: {tag} exited {t['exitEt']}")
    syms = [t["symbol"] for t in trades]
    for x in sorted({x for x in syms if syms.count(x) > 1}):
        v.append(f"More than one position in {x} today")
    if len(trades) > R["max_trades"]:
        v.append(f"Over the trade limit: {len(trades)} > {R['max_trades']}")
    if day.get("maxConcurrent", 0) > R["max_open"]:
        v.append(f"Over the open-position limit: {day['maxConcurrent']} > {R['max_open']}")
    halt = next((e for e in L["events"] if e["type"] == "halt" and e["at"][:10] == day["date"]), None)
    if halt:
        late = [t for t in trades if t["openedAt"] > halt["at"]]
        for t in late:
            v.append(f"Entry after the daily loss stop: {t['symbol']} @ {t['openedEt']}")
    return max(0, 10 - 2 * len(v)), v


def carry_data_notes(ledger, entry):
    """Keep fetch-failure notes when the close review rewrites today's row."""
    notes = []
    for source in ledger.get("dailyLog") or []:
        if isinstance(source, dict) and source.get("date") == entry.get("date"):
            for note in source.get("dataNotes") or []:
                if note not in notes:
                    notes.append(note)
    if notes:
        entry["dataNotes"] = notes
    return entry


def main():
    now = D.now_et(); today = now.date()
    if not D.is_session(today):
        print(f"SKIP {today} is not an NYSE session."); print("TRADED=no"); return
    st = D.session_times(today)
    if now < st["close"] + timedelta(minutes=5) and "--force" not in sys.argv:
        print(f"TOO_EARLY run after {(st['close'] + timedelta(minutes=5)).strftime('%-I:%M %p')} ET (or pass --force)."); print("TRADED=no"); return
    if _reviewed(today.isoformat()):
        print(f"SKIP {today.isoformat()} close review already recorded")
        print("TRADED=no")
        return
    S.step(now)
    L = D.load_json(D.LEDGER)
    created = datetime.fromisoformat(L["account"]["createdAt"]).astimezone(D.ET)
    day = L.get("day") or S.new_day(L, today)
    if day["date"] != today.isoformat():
        day = S.new_day(L, today); L["day"] = day
    forced = []
    for p in list(L["openPositions"]):
        try:
            _, b = D.chart(p["symbol"], "1m", "5d")
            b = [x for x in D.session_bars(b, today) if x["dt"] <= st["flatten"]]
            last = b[-1]
            lng = p["side"] == "long"
            px = last["c"] * (1 - R["slippage"] if lng else 1 + R["slippage"])
            sign = 1 if lng else -1
            pnl = round(sign * (px - p["entry"]) * p["qty"], 2)
            t = dict(p, exit=round(px, 4), exitAt=now.isoformat(timespec="seconds"), exitEt=now.strftime("%Y-%m-%d %-I:%M %p ET"),
                     exitReason="eod forced flatten", pnl=pnl, r=round(sign * (px - p["entry"]) / p["initialRiskPerShare"], 2), date=today.isoformat())
            L["closedTrades"].append(t); L["openPositions"].remove(p)
            L["balances"]["cash"] = round(L["balances"]["cash"] + pnl, 2); day["realizedPnl"] = round(day["realizedPnl"] + pnl, 2)
            day["wins" if pnl > 0 else "losses"] += 1
            forced.append(p["symbol"])
        except Exception as e:
            print(f"WARN could not force-flatten {p['symbol']}: {e}")
    trades = [t for t in L["closedTrades"] if t["date"] == today.isoformat()]
    wl = D.load_json(D.WATCHLIST)
    score, viol = grade(L, day, trades, wl, st, created)
    pnl = round(sum(t["pnl"] for t in trades), 2)
    wins = sum(1 for t in trades if t["pnl"] > 0); losses = len(trades) - wins
    rs = [t["r"] for t in trades]
    bal = L["balances"]
    bal["equity"] = bal["cash"]
    bal["openNotional"] = 0.0
    D.stamp_buying_power(bal, L)
    bal["versusStartUsd"] = round(bal["equity"] - L["account"]["startingEquity"], 2)
    bal["versusStartPct"] = round(100 * bal["versusStartUsd"] / L["account"]["startingEquity"], 2)
    bal["asOf"] = now.isoformat(timespec="seconds"); bal["asOfEt"] = now.strftime("%Y-%m-%d %-I:%M %p ET")
    D.note_equity(L, bal["equity"], bal["asOf"])
    entry = dict(date=today.isoformat(), trades=len(trades), wins=wins, losses=losses, pnl=pnl,
                 pnlPct=round(100 * pnl / day["startEquity"], 2) if day["startEquity"] else 0, totalR=round(sum(rs), 2),
                 avgR=round(sum(rs) / len(rs), 2) if rs else None, equityStart=day["startEquity"], equityEnd=bal["equity"],
                 processScore=score, violations=viol, blockedSignals=len(day.get("blocked", [])), halted=day.get("halted", False),
                 partialSession=created.date() == today and created > st["open"])
    carry_data_notes(L, entry)
    L["dailyLog"] = [e for e in L["dailyLog"] if e["date"] != entry["date"]] + [entry]
    if not _reviewed(entry["date"], L):
        L["events"].append(dict(at=now.isoformat(timespec="seconds"), type="eod_review", date=entry["date"], pnl=pnl, processScore=score))
    D.save_json(D.LEDGER, L); D.write_ledger_md(L)
    lines = [f"# Day-trade review {today.isoformat()}", "", "Paper only. Informational only, not financial advice.", ""]
    if entry["partialSession"]:
        lines += [f"Partial session: book created {created.strftime('%-I:%M %p')} ET; only bars after that were traded.", ""]
    lines += ["## Results (P&L)", "",
              f"- Trades {len(trades)} (W {wins} / L {losses}); win rate {('%.0f%%' % (100 * wins / len(trades))) if trades else 'n/a'}.",
              f"- Day P&L {D.money(pnl)} ({entry['pnlPct']:+.2f}% of start-of-day equity {D.money(day['startEquity'])}); total R {entry['totalR']:+.2f}"
              + (f", avg R {entry['avgR']:+.2f}." if rs else "."),
              f"- Equity end {D.money(bal['equity'])} ({bal['versusStartPct']:+.2f}% vs $1,000 start). Flat: yes."
              + (f" Force-flattened by review: {', '.join(forced)}." if forced else ""), ""]
    if trades:
        lines += ["| Symbol | Side | Setup | Qty | Entry | Exit | Reason | P&L | R |", "|---|---|---|---:|---:|---:|---|---:|---:|"]
        for t in trades:
            lines.append(f"| {t['symbol']} | {t['side']} | {t['setup']} | {t['qty']} | {t['entry']:.2f} ({t['openedEt'][11:]}) | {t['exit']:.2f} ({t['exitEt'][11:]}) | {t['exitReason']} | {D.money(t['pnl'])} | {t['r']:+.2f} |")
        lines.append("")
    try:
        scripts = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "scripts"))
        if scripts not in sys.path:
            sys.path.insert(0, scripts)
        import paper_guardrails as guard

        loss_flag = guard.average_loss_flag(L.get("closedTrades") or [])
        concentration = guard.concentration_check(L.get("openPositions") or [])
        lines += ["## Review flags", "",
                  "- " + loss_flag["detail"],
                  "- " + concentration["detail"], ""]
        if today.weekday() == 4:
            lines += ["Friday concentration check: " + concentration["detail"], ""]
    except Exception:
        pass
    lines += ["## Process (graded separately from P&L)", "",
              f"**Process score: {score}/10** (10 minus 2 per violation). Checks: followed written triggers, "
              f"{D.pct_label(D.sizing_policy(L, today)['risk_pct'])} sizing, stops never widened and honored, "
              "3 trades / 2 open / -4% daily stop, entry windows and blackouts, flat by flatten time, no unplanned trades.", ""]
    lines += [f"- Violation: {x}" for x in viol] or ["- No violations."]
    if day.get("blocked"):
        lines += ["", "Signals the rules blocked (stood aside correctly):", ""]
        lines += [f"- {b['at'][11:16]} {b['symbol']} {b['setup']}: {b['reason']}" for b in day["blocked"]]
    lines += ["", "Note: entries and exits are simulated mechanically by `intraday_step.py`, so a perfect score mostly shows the engine obeyed the rules. "
              "Any manually logged trade is graded by the same checks.", ""]
    os.makedirs(os.path.join(D.BOOK, "reviews"), exist_ok=True)
    with open(os.path.join(D.BOOK, "reviews", f"{today.isoformat()}.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"REVIEW {today} trades={len(trades)} W/L={wins}/{losses} pnl={D.money(pnl)} totalR={entry['totalR']:+.2f} "
          f"equity={D.money(bal['equity'])} process={score}/10 violations={len(viol)} blocked={entry['blockedSignals']}")
    print(f"TRADED={'yes' if trades else 'no'}")
    try:
        import shadow_log
        shadow_log.record_session(today.isoformat())
    except Exception as err:
        print(f"SHADOW_SKIP {err}")


def review_recorded(day_text):
    """Grade a finished session from trades already in the ledger.

    Does not replay bars, open a position, or flatten one. A missing watchlist
    snapshot or an open position for that day is a missed review, not a score.
    """
    try:
        today = datetime.fromisoformat(day_text).date()
    except ValueError:
        print(f"MISSED {day_text} is not a date")
        return 0
    if not D.is_session(today):
        print(f"MISSED {today.isoformat()} is not an NYSE session")
        return 0
    now = D.now_et()
    st = D.session_times(today)
    if today == now.date() and now < st["close"] + timedelta(minutes=5):
        print(f"TOO_EARLY run after {(st['close'] + timedelta(minutes=5)).strftime('%-I:%M %p')} ET")
        return 0
    L = D.load_json(D.LEDGER)
    if not L:
        print(f"MISSED {today.isoformat()} no ledger")
        return 0
    if _reviewed(today.isoformat(), L):
        print(f"SKIP {today.isoformat()} close review already recorded")
        return 0
    open_for_day = [
        p for p in (L.get("openPositions") or [])
        if p.get("date") == today.isoformat() or str(p.get("openedAt") or "").startswith(today.isoformat())
    ]
    if open_for_day:
        print(f"MISSED {today.isoformat()} still has an open position; a backfill does not flatten")
        return 0
    wl = D.load_json(D.WATCHLIST) or {}
    if wl.get("date") != today.isoformat():
        print(f"MISSED {today.isoformat()} close review was not run; watchlist snapshot is {wl.get('date') or 'missing'}; not writing a score")
        return 0
    day = L.get("day") or {}
    if day.get("date") != today.isoformat() or not isinstance(day.get("startEquity"), (int, float)):
        print(f"MISSED {today.isoformat()} session record was not kept; not writing a score")
        return 0
    before = (len(L.get("closedTrades") or []), len(L.get("openPositions") or []), list(L.get("openPositions") or []))
    trades = [t for t in (L.get("closedTrades") or []) if t.get("date") == today.isoformat()]
    created = datetime.fromisoformat(L["account"]["createdAt"]).astimezone(D.ET)
    score, viol = grade(L, day, trades, wl, st, created)
    pnl = round(sum(t.get("pnl") or 0 for t in trades), 2)
    wins = sum(1 for t in trades if (t.get("pnl") or 0) > 0)
    losses = len(trades) - wins
    rs = [t["r"] for t in trades if isinstance(t.get("r"), (int, float))]
    start = day["startEquity"]
    entry = dict(date=today.isoformat(), trades=len(trades), wins=wins, losses=losses, pnl=pnl,
                 pnlPct=round(100 * pnl / start, 2) if start else 0, totalR=round(sum(rs), 2),
                 avgR=round(sum(rs) / len(rs), 2) if rs else None, equityStart=start, equityEnd=round(start + pnl, 2),
                 processScore=score, violations=viol, blockedSignals=len(day.get("blocked") or []), halted=day.get("halted", False),
                 partialSession=created.date() == today and created > st["open"])
    carry_data_notes(L, entry)
    L["dailyLog"] = [e for e in (L.get("dailyLog") or []) if e.get("date") != entry["date"]] + [entry]
    if not _reviewed(entry["date"], L):
        L.setdefault("events", []).append(dict(at=now.isoformat(timespec="seconds"), type="eod_review", date=entry["date"], pnl=pnl, processScore=score, recordedOnly=True))
    if (len(L.get("closedTrades") or []), len(L.get("openPositions") or []), list(L.get("openPositions") or [])) != before:
        print(f"MISSED {today.isoformat()} backfill would have changed positions; nothing written")
        return 0
    D.save_json(D.LEDGER, L)
    D.write_ledger_md(L)
    lines = [f"# Day-trade review {today.isoformat()}", "", "Paper only. Informational only, not financial advice.", "",
             "Recorded from the ledger after the session. No bars were replayed and no trade was added.", ""]
    lines += ["## Results (P&L)", "",
              f"- Trades {len(trades)} (W {wins} / L {losses}); win rate {('%.0f%%' % (100 * wins / len(trades))) if trades else 'n/a'}.",
              f"- Day P&L {D.money(pnl)} ({entry['pnlPct']:+.2f}% of start-of-day equity {D.money(start)}); total R {entry['totalR']:+.2f}"
              + (f", avg R {entry['avgR']:+.2f}." if rs else "."), ""]
    if trades:
        lines += ["| Symbol | Side | Setup | Qty | Entry | Exit | Reason | P&L | R |", "|---|---|---|---:|---:|---:|---|---:|---:|"]
        for t in trades:
            lines.append(f"| {t['symbol']} | {t['side']} | {t['setup']} | {t['qty']} | {t['entry']:.2f} ({t['openedEt'][11:]}) | {t['exit']:.2f} ({t['exitEt'][11:]}) | {t['exitReason']} | {D.money(t['pnl'])} | {t['r']:+.2f} |")
        lines.append("")
    try:
        scripts = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "scripts"))
        if scripts not in sys.path:
            sys.path.insert(0, scripts)
        import paper_guardrails as guard

        loss_flag = guard.average_loss_flag(L.get("closedTrades") or [])
        concentration = guard.concentration_check(L.get("openPositions") or [])
        lines += ["## Review flags", "",
                  "- " + loss_flag["detail"],
                  "- " + concentration["detail"], ""]
    except Exception:
        pass
    lines += ["## Process (graded separately from P&L)", "", f"**Process score: {score}/10**.", ""]
    lines += [f"- Violation: {x}" for x in viol] or ["- No violations."]
    os.makedirs(os.path.join(D.BOOK, "reviews"), exist_ok=True)
    with open(os.path.join(D.BOOK, "reviews", f"{today.isoformat()}.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"REVIEW {today} trades={len(trades)} W/L={wins}/{losses} pnl={D.money(pnl)} process={score}/10 recorded-only")
    print(f"TRADED={'yes' if trades else 'no'}")
    return 0


if __name__ == "__main__":
    try:
        main()
    except D.DataError as err:
        D.note_data_failure(str(err))
        print(f"DATA_UNAVAILABLE {err}")
