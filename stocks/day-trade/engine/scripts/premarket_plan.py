#!/usr/bin/env python3
"""PAPER-ONLY day-trade book: written pre-session plan + watchlist. Informational only, not advice.
Run ~9:15 ET (pre-open names/bias) and again after 9:36 ET (opening-range levels and exact triggers).
Prints a short summary and NOTABLE=yes/no."""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dtlib as D

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
WATCH_ARCHIVE = os.environ.get("DT_WATCH_ARCHIVE") or os.path.join(ROOT, "paper-trading", "watchlists")

def _session_day(day):
    if not isinstance(day, str) or len(day) != 10 or day[4] != "-" or day[7] != "-":
        return None
    if not (day[:4] + day[5:7] + day[8:]).isdigit():
        return None
    return day


def _publishable(wl):
    """Drop rows that must not be written to the public archive."""
    copy = json.loads(json.dumps(wl))
    for key in ("names", "screenedOut"):
        rows = copy.get(key)
        if isinstance(rows, list):
            copy[key] = [row for row in rows if not D.public_blocked(json.dumps(row))]
    if D.public_blocked(json.dumps(copy)):
        return None
    return copy


def archive_morning_watchlist(wl, folder=None):
    """Save the 9:15 pre-open watchlist once. A later run must not replace it."""
    if not isinstance(wl, dict) or wl.get("phase") != "pre-open":
        return None
    published = _publishable(wl)
    if published is None:
        print("ARCHIVE_SKIP blocked public word")
        return None
    day = _session_day(published.get("date"))
    if day is None:
        return None
    folder = folder or WATCH_ARCHIVE
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, day + ".json")
    if os.path.exists(path):
        return path
    payload = json.dumps(published, indent=2) + "\n"
    if D.public_blocked(payload):
        print("ARCHIVE_SKIP blocked public word")
        return None
    tmp = path + "." + str(os.getpid()) + ".tmp"
    try:
        with open(tmp, "w") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(tmp, path)
        except FileExistsError:
            return path
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    print(f"ARCHIVE {day}")
    return path


CORE = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "AMD", "NFLX", "PLTR", "COIN", "MSTR",
        "SMCI", "MU", "INTC", "ORCL", "CRM", "ADBE", "UBER", "SHOP", "SNOW", "CRWD", "PANW", "ARM", "TSM",
        "BA", "JPM", "XOM", "LLY", "UNH", "WMT", "COST", "DIS", "NKE", "SBUX", "HOOD", "SOFI", "RIVN", "LCID",
        "MRVL", "MDB", "OKTA", "ZS", "DG", "KR", "ULTA", "DOCU", "CRDO", "WDC", "STX", "QQQ", "IWM", "SMH",
        "XLE", "XLF", "GLD", "TLT", "ARKK", "IBIT"]


def daily_ctx(sym):
    meta, bars = D.chart(sym, "1d", "3mo")
    return meta, bars


def analyze(sym, today, now, qinfo):
    try:
        meta, bars = D.chart(sym, "5m", "10d", prepost=True)
    except Exception:
        return None
    prev = D.prev_session(today)
    pprev = D.prev_session(prev)
    prev_reg = D.session_bars(bars, prev)
    pprev_reg = D.session_bars(bars, pprev)
    if not prev_reg:
        return None
    prev_close = prev_reg[-1]["c"]
    st = D.session_times(today)
    today_reg = D.session_bars(bars, today)
    pre_start = datetime.combine(today, datetime.min.time(), D.ET).replace(hour=4)
    pm_today = [b for b in bars if pre_start <= b["dt"] < min(now, st["open"])]
    if today_reg and now >= st["open"] + timedelta(minutes=1):
        ref = today_reg[0]["o"]; basis = "open"
    elif pm_today:
        ref = pm_today[-1]["c"]; basis = "premarket last"
    else:
        return None
    gap = (ref / prev_close - 1) * 100
    cutoff = min(now, st["open"]).timetz().replace(tzinfo=None)
    days = sorted({b["dt"].date() for b in bars if b["dt"].date() < today and D.is_session(b["dt"].date())})
    pm_hist = []
    or_hist = []
    for dd in days:
        ps = datetime.combine(dd, datetime.min.time(), D.ET).replace(hour=4)
        pe = datetime.combine(dd, cutoff, D.ET)
        pm_hist.append(sum(b["v"] for b in bars if ps <= b["dt"] < pe))
        reg = D.session_bars(bars, dd)
        if reg:
            or_hist.append(reg[0]["v"])
    pm_vol = sum(b["v"] for b in pm_today)
    pm_avg = sum(pm_hist) / len(pm_hist) if pm_hist else 0
    pm_rvol = pm_vol / pm_avg if pm_avg else None
    or_rvol = None
    if today_reg and today_reg[0]["dt"] + timedelta(minutes=5) <= now and or_hist:
        avg = sum(or_hist) / len(or_hist)
        or_rvol = today_reg[0]["v"] / avg if avg else None
    price = ref if not today_reg else today_reg[-1]["c"]
    adv_usd = (qinfo.get("averageDailyVolume3Month") or 0) * prev_close
    if not adv_usd:
        reg_days = {}
        for b in bars:
            if D.session_times(b["dt"].date())["open"] <= b["dt"] < D.session_times(b["dt"].date())["close"] and b["dt"].date() < today:
                reg_days[b["dt"].date()] = reg_days.get(b["dt"].date(), 0) + b["v"] * b["c"]
        adv_usd = sum(reg_days.values()) / len(reg_days) if reg_days else 0
    rule201_prev = bool(pprev_reg) and min(b["l"] for b in prev_reg) <= 0.9 * pprev_reg[-1]["c"]
    orh = orl = None
    if today_reg and today_reg[0]["dt"] + timedelta(minutes=5) <= now:
        orh, orl = round(today_reg[0]["h"], 4), round(today_reg[0]["l"], 4)
    et = qinfo.get("earningsTimestamp")
    earn_recent = bool(et) and 0 <= (now.timestamp() - et) <= 36 * 3600
    return dict(symbol=sym, name=qinfo.get("shortName") or meta.get("shortName") or "", prevClose=round(prev_close, 4),
                ref=round(ref, 4), refBasis=basis, gapPct=round(gap, 2), price=round(price, 4),
                pmRvol=round(pm_rvol, 2) if pm_rvol is not None else None,
                orRvol=round(or_rvol, 2) if or_rvol is not None else None,
                advUsd=round(adv_usd), orHigh=orh, orLow=orl, rule201PrevDay=rule201_prev,
                earningsRecent=earn_recent, quoteType=qinfo.get("quoteType") or meta.get("instrumentType"))


def spy_context(today, now):
    meta, d = D.chart("SPY", "1d", "3mo")
    prev = D.prev_session(today)
    closes = [b for b in d if b["dt"].date() <= prev]
    if len(closes) < 20:
        raise D.DataError("SPY daily history is short")
    if closes[-1]["dt"].date() < prev:
        raise D.DataError("SPY daily bars are older than the previous session")
    prev_close = closes[-1]["c"]
    sma20 = sum(b["c"] for b in closes[-20:]) / 20
    ctx = dict(prevClose=round(prev_close, 2), sma20=round(sma20, 2), priorTrendUp=prev_close > sma20)
    try:
        _, m1 = D.chart("SPY", "1m", "1d")
        reg = [b for b in D.session_bars(m1, today) if b["dt"] + timedelta(minutes=1) <= now]
        if reg:
            vw = D.vwap_series(reg)
            ctx.update(last=round(reg[-1]["c"], 2), vwap=round(vw[-1], 2), aboveVwap=reg[-1]["c"] > vw[-1])
    except Exception:
        pass
    return ctx


def triggers(n, equity, spy, policy=None):
    if n.get("orHigh") is None:
        return None
    h, l = n["orHigh"], n["orLow"]
    w = (h - l) / ((h + l) / 2) if (h + l) else 0
    out = {"orWidthPct": round(w * 100, 2), "orbSkip": None}
    if not (D.R["or_min_width"] <= w <= D.R["or_max_width"]):
        out["orbSkip"] = f"skipped: OR width {w * 100:.2f}% outside 0.30-2.50%"
    policy = policy or {"risk_pct": D.R["risk_pct"], "bp_multiple": D.R["bp_multiple"]}
    for side in ("long", "short"):
        if side == "long":
            trig = round(h + 0.01, 2); stop = round(l - 0.01, 2)
            entry = trig * (1 + D.R["slippage"])
        else:
            trig = round(l - 0.01, 2); stop = round(h + 0.01, 2)
            entry = trig * (1 - D.R["slippage"])
        rps = abs(entry - stop)
        if policy["bp_multiple"] > 1:
            # Prior plan estimate only: buying power split across the open-position cap.
            risk_usd = equity * policy["risk_pct"]
            bp = equity * policy["bp_multiple"]
            qty = int(min(risk_usd / rps if rps > 0 else 0, (bp / D.R["max_open"]) / entry)) if entry else 0
            skip_size = None if qty >= 1 else "skipped: size rounds to 0 shares"
        else:
            qty, skip_size = D.size_position(equity, entry, rps, equity, 0, policy)
        tgt = entry + D.R["target_r"] * rps if side == "long" else entry - D.R["target_r"] * rps
        skip = None
        if entry and rps / entry > D.R["max_stop_pct"]:
            skip = f"skipped: too wide (stop {100 * rps / entry:.2f}% of price)"
        elif qty < 1:
            skip = skip_size or "skipped: size rounds to 0 shares"
        out[side] = dict(skip=skip, trigger=trig, stop=stop, target=round(tgt, 2), riskPerShare=round(rps, 3), qty=qty,
                         riskUsd=round(qty * rps, 2), notional=round(qty * entry, 2))
    return out


def build(write=True, quiet=False):
    now = D.now_et(); today = now.date()
    if not D.is_session(today):
        if not quiet:
            print(f"SKIP {today} is not an NYSE session (weekend/holiday)."); print("NOTABLE=no")
        return None
    L = D.load_json(D.LEDGER, {})
    equity = (L.get("balances") or {}).get("equity", 1000.0)
    policy = D.sizing_policy(L, today)
    quotes = {}
    for scr in ("day_gainers", "day_losers", "most_actives"):
        for q in D.screener(scr, 100):
            quotes.setdefault(q["symbol"], q)
    syms = set(CORE)
    for s, q in quotes.items():
        p = q.get("regularMarketPrice") or 0
        adv = (q.get("averageDailyVolume3Month") or 0) * p
        if q.get("quoteType") in ("EQUITY", "ETF") and p >= D.R["min_price"] and adv >= D.R["min_adv_usd"] and "." not in s:
            syms.add(s)
    syms = sorted(s for s in syms if not D.is_leveraged(s, (quotes.get(s) or {}).get("shortName", "")))
    spy = spy_context(today, now)
    with ThreadPoolExecutor(8) as ex:
        res = [r for r in ex.map(lambda s: analyze(s, today, now, quotes.get(s, {})), syms) if r]
    if not res:
        raise D.DataError("no quotes analyzed")
    st = D.session_times(today)
    phase = "post-OR" if now >= st["open"] + timedelta(minutes=5) else "pre-open"
    names = []
    screened = []
    for r in res:
        rv = max([x for x in (r["pmRvol"], r["orRvol"]) if x is not None], default=None)
        r["rvol"] = rv
        ok = (abs(r["gapPct"]) >= D.R["min_gap_pct"] and r["prevClose"] >= D.R["min_price"] and r["advUsd"] >= D.R["min_adv_usd"]
              and ((rv is not None and rv >= D.R["min_rvol"]) or (phase == "pre-open" and rv is None))
              and not D.is_leveraged(r["symbol"], r["name"]))
        r["provisional"] = rv is None
        if ok:
            names.append(r)
        elif (
            not D.is_leveraged(r["symbol"], r["name"])
            and r["prevClose"] >= D.R["min_price"]
            and r["advUsd"] >= D.R["min_adv_usd"]
            and (abs(r["gapPct"]) < D.R["min_gap_pct"] or not (rv is not None and rv >= D.R["min_rvol"]))
            and D.public_blocked(r["symbol"]) is None
        ):
            screened.append({
                "symbol": r["symbol"],
                "gapPct": r["gapPct"],
                "rvol": rv,
                "prevClose": r["prevClose"],
                "price": r["price"],
                "advUsd": r["advUsd"],
                "orHigh": r["orHigh"],
                "orLow": r["orLow"],
                "rule201PrevDay": r["rule201PrevDay"],
            })
    names.sort(key=lambda r: abs(r["gapPct"]) * min(r["rvol"] or 1, 10), reverse=True)
    names = names[: D.R["max_watch"]]
    for n in names:
        n["shortEligible"] = n["price"] >= D.R["short_min_price"] and not n["rule201PrevDay"]
        n["triggers"] = triggers(n, equity, spy, policy)
    wl = dict(date=today.isoformat(), generatedAt=now.isoformat(timespec="seconds"), phase=phase, spy=spy,
              scanned=len(syms), analyzed=len(res), names=names, screenedOut=screened, earlyClose=st["early"])
    if write:
        os.makedirs(os.path.join(D.BOOK, "plans"), exist_ok=True)
        D.save_json(D.WATCHLIST, wl)
        archive_morning_watchlist(wl)
        md = render(wl, equity, st, policy)
        path = os.path.join(D.BOOK, "plans", f"{today.isoformat()}.md")
        with open(path, "w") as f:
            f.write(md)
        if phase == "pre-open":
            with open(os.path.join(D.BOOK, "plans", f"{today.isoformat()}-preopen.md"), "w") as f:
                f.write(md)
    return wl


def render(wl, equity, st, policy=None):
    policy = policy or {"risk_pct": D.R["risk_pct"], "bp_multiple": D.R["bp_multiple"]}
    spy = wl["spy"]
    trend = "up (prior close above 20-day avg)" if spy["priorTrendUp"] else "down (prior close below 20-day avg)"
    longs_ok = spy["priorTrendUp"]
    fl = st["flatten"].strftime("%-I:%M %p"); le = st["last_entry"].strftime("%-I:%M %p")
    lines = [f"# Day-trade plan {wl['date']} ({wl['phase']}, written {wl['generatedAt']} ET)", "",
             "Paper only. Informational only, not financial advice. Rules: `../rules.md`.", "",
             "## Bias", "",
             f"- SPY prior close {spy['prevClose']} vs 20-day avg {spy['sma20']}: trend {trend}.",
             (f"- SPY now {spy.get('last')} vs session VWAP {spy.get('vwap')}: {'above' if spy.get('aboveVwap') else 'below'}."
              if spy.get("vwap") else "- SPY VWAP: not formed yet (pre-open)."),
             f"- Longs: {'allowed only while SPY is above VWAP at the trigger' if longs_ok else 'BLOCKED all day (prior-day trend down)'}. "
             "Shorts: allowed only while SPY is below VWAP, name is $10+, no Rule 201 restriction, and price is below its own VWAP (failed rally).",
             f"- Equity {D.money(equity)}; risk per trade {D.money(equity * policy['risk_pct'])} "
             f"({D.pct_label(policy['risk_pct'])}); max 3 trades, max 2 open; "
             f"daily stop {D.money(equity * D.R['day_loss_stop_pct'])}.",
             f"- Session: new entries 9:35 AM to {le} ET (ORB only until 11:00 AM; VWAP setup from 10:30 AM); everything flat by {fl} ET."
             + (" EARLY CLOSE today." if st["early"] else ""), "",
             f"## Names ({len(wl['names'])} of {wl['analyzed']} analyzed; gap >= 3%, RVOL >= 2x (pre-open names are provisional until the first 5-min bar confirms RVOL), price >= $5, ADV >= $50M, no leveraged/inverse ETFs)", ""]
    if not wl["names"]:
        lines.append("No name qualifies. Plan: stand aside.")
    else:
        lines += ["| Symbol | Gap | RVOL (pre/OR) | Prev close | ADV $ | Catalyst | Short OK |", "|---|---:|---:|---:|---:|---|---|"]
        for n in wl["names"]:
            cat = "earnings (recent)" if n["earningsRecent"] else "news proxy (gap >= 3% + RVOL >= 2x); headlines not checked"
            lines.append(f"| {n['symbol']} | {n['gapPct']:+.1f}% | {n['pmRvol'] if n['pmRvol'] is not None else 'n/a'}/{n['orRvol'] if n['orRvol'] is not None else ('pending' if n.get('provisional') else 'n/a')} | {n['prevClose']} | ${n['advUsd']/1e6:,.0f}M | {cat} | {'yes' if n['shortEligible'] else 'no'} |")
    lines += ["", "## Exact triggers", ""]
    any_t = False
    for n in wl["names"]:
        t = n.get("triggers")
        if not t:
            continue
        any_t = True
        lo, sh = t["long"], t["short"]
        if t["orbSkip"]:
            lines.append(f"- **{n['symbol']}** OR {n['orLow']}-{n['orHigh']} ({t['orWidthPct']}% wide): ORB {t['orbSkip']}. VWAP setup only.")
            continue
        def leg(x, name):
            if x["skip"]:
                return f"{name}: {x['skip']}."
            verb = "buy" if name.endswith("long") else "sell"
            extra = "" if (name.endswith("short") or spy["priorTrendUp"]) else " (blocked: trend)"
            return (f"{name}: {verb}-stop {x['trigger']}, stop {x['stop']}, target {x['target']}, "
                    f"~{x['qty']} sh, risk {D.money(x['riskUsd'])}{extra}.")
        lines.append(f"- **{n['symbol']}** OR {n['orLow']}-{n['orHigh']} ({t['orWidthPct']}% wide). "
                     + leg(lo, "ORB long") + " "
                     + (leg(sh, "ORB short") if n["shortEligible"] else "ORB short: not eligible."))
    if not any_t:
        lines.append("- Opening-range levels pending (run again after 9:36 AM ET). ORB: buy-stop at OR high + $0.01 / sell-stop at OR low - $0.01, stop at the other side of the 5-minute range, target 2R, stop to breakeven at +1R.")
    lines += ["- VWAP setup (after 10:30 AM, same names): long reclaim needs 3+ consecutive 5-minute closes at or below VWAP (a close exactly at VWAP is not a reclaim), then a 5-minute close strictly above it; buy-stop at that bar's high + $0.01, stop under the low of it and the bar before. "
              "Short rejection needs 3+ consecutive 5-minute closes strictly below VWAP, then a bar that tags VWAP and closes strictly below it; sell-stop at its low - $0.01, stop above its high. Target 2R, breakeven at +1R. "
              "One position per ticker per day; ORB has priority over VWAP; never long and short the same name the same day.", "",
              "## Stand aside if", "",
              "- No name meets all filters, or the only triggers fall in a blackout (9:58-10:02 AM, 8:28-8:32 AM, any listed Fed-time window).",
              "- Daily loss reaches -4% of start-of-day equity, or 3 trades are done, or 2 positions are open.",
              "- Longs while SPY is below VWAP or the prior-day trend is down; shorts while SPY is above VWAP, a name is under $10, down 10%+ on the day (Rule 201), or above its own VWAP.",
              "- Size rounds to 0 shares, the stop is wider than 2.5% of price ('skipped: too wide'), the opening range is wider than 2.5% or narrower than 0.3% of price (no ORB), the name was already traded today, or the trigger comes after the last-entry time.",
              "- Data looks broken (missing bars, stale quotes)."]
    return "\n".join(lines) + "\n"


def main():
    # The day-trade workflow calls this after the paper step. It archives the
    # watchlist that step just wrote and does not build another one.
    if "--archive-written" in sys.argv:
        archive_morning_watchlist(D.load_json(D.WATCHLIST, {}) or {})
        return
    wl = build()
    if wl is None:
        return
    s = wl["spy"]
    print(f"PLAN {wl['date']} phase={wl['phase']} scanned={wl['scanned']} analyzed={wl['analyzed']} qualified={len(wl['names'])}")
    print(f"SPY prev {s['prevClose']} vs sma20 {s['sma20']} trendUp={s['priorTrendUp']} vwap={s.get('vwap')} last={s.get('last')}")
    for n in wl["names"]:
        print(f"  {n['symbol']} gap {n['gapPct']:+.1f}% rvol {n['rvol']} OR {n['orLow']}-{n['orHigh']} shortOK={n['shortEligible']}")
    print(f"NOTABLE={'yes' if wl['names'] else 'no'}")


if __name__ == "__main__":
    try:
        main()
    except D.DataError as err:
        D.note_data_failure(str(err))
        print(f"DATA_UNAVAILABLE {err}")
