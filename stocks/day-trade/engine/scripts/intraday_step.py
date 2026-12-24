#!/usr/bin/env python3
"""PAPER-ONLY day-trade book: idempotent intraday step. Run every 15 min during the session.
Replays completed 1-minute bars since the last run: entries (ORB after 9:35, VWAP after 10:30), stops,
targets, breakeven trail, limits, flatten at 3:55 (12:55 on early closes). Never trades bars that start
before the book's createdAt. While entriesPaused.entries_paused is set for this session, or equity is
10% or more below the peak, no new paper position is opened. An open position is still managed.
Prints EVENTS lines or NO_CHANGE. Informational only, not advice."""
import os, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dtlib as D
import premarket_plan as P

_SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "scripts"))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)
import paper_guardrails as G

R = D.R


def iso(dt):
    return dt.isoformat(timespec="seconds")


def et_str(dt):
    return dt.strftime("%Y-%m-%d %-I:%M %p ET")


def new_day(L, today):
    return dict(date=today.isoformat(), startEquity=L["balances"]["equity"], realizedPnl=0.0, trades=0, wins=0,
                losses=0, halted=False, haltReason=None, lastProcessedTs=None, lastProcessedBarEt=None,
                tradedSymbols=[], maxConcurrent=0, blocked=[])


def _marked_equity(L, bars, idx, T):
    """Cash plus unrealized on the completed bar at T. Does not change the book."""
    cash = float(L["balances"].get("cash") or 0)
    unreal = 0.0
    for p in L["openPositions"]:
        series = bars.get(p["symbol"]) or []
        i = idx.get(p["symbol"], {}).get(T)
        if i is None:
            prior = [x for x in series if x["t"] <= T]
            if not prior:
                continue
            last = prior[-1]["c"]
        else:
            last = series[i]["c"]
        sign = 1 if p["side"] == "long" else -1
        unreal += sign * (last - p["entry"]) * p["qty"]
    return round(cash + unreal, 2)


def ensure_watchlist(now):
    wl = D.load_json(D.WATCHLIST)
    st = D.session_times(now.date())
    if (not wl or wl.get("date") != now.date().isoformat()
            or (wl.get("phase") == "pre-open" and now >= st["open"] + timedelta(minutes=6))):
        wl = P.build(write=True, quiet=True)
    return wl


def step(now=None):
    now = now or D.now_et(); today = now.date()
    if not D.is_session(today):
        print(f"SKIP {today} is not an NYSE session."); print("NO_CHANGE"); return []
    st = D.session_times(today)
    L = D.load_json(D.LEDGER)
    created = datetime.fromisoformat(L["account"]["createdAt"]).astimezone(D.ET)
    if not L.get("day") or L["day"]["date"] != today.isoformat():
        L["day"] = new_day(L, today)
    day = L["day"]
    if now < st["open"] + timedelta(minutes=1):
        print("Pre-open: nothing to replay."); print("NO_CHANGE"); return []
    wl = ensure_watchlist(now) or {"names": [], "spy": {"priorTrendUp": False}}
    names = {n["symbol"]: n for n in wl.get("names") or []}
    syms = set(names) | {p["symbol"] for p in L["openPositions"]} | {"SPY"}
    bars = {}
    metas = {}
    daily = {}
    failed = []
    for s in sorted(syms):
        try:
            meta, b = D.chart(s, "1m", "5d")
        except Exception as e:
            failed.append(s)
            print(f"WARN no 1m data for {D.public_symbol(s)}: {D.safe_note_text(e)}")
            continue
        metas[s] = meta if isinstance(meta, dict) else {}
        bars[s] = [x for x in D.session_bars(b, today) if x["t"] + 60 <= now.timestamp()]
        try:
            _, daily_bars = D.chart(s, "1d", "6mo")
            daily[s] = daily_bars or []
        except Exception:
            daily[s] = []
    if not bars:
        raise D.DataError("no intraday quotes" + (": " + ",".join(failed[:8]) if failed else ""))
    if "SPY" not in bars:
        print("WARN SPY data missing; no entries this run.")
    vw = {s: D.vwap_series(b) for s, b in bars.items()}
    idx = {s: {x["t"]: i for i, x in enumerate(b)} for s, b in bars.items()}
    start_ts = max(int(created.timestamp()), (day["lastProcessedTs"] or 0) + 60)
    minutes = sorted({x["t"] for b in bars.values() for x in b if x["t"] >= start_ts})
    # A failed fetch has no bars, so every minute from start_ts on was not read
    # for that symbol. Hold the shared cursor when one of those symbols is open.
    # The next run walks the same minutes in order. A flat name is only noted.
    open_symbols = {p["symbol"] for p in L["openPositions"]}
    latest_complete = (int(now.timestamp()) // 60) * 60 - 60
    window_end_ts = latest_complete if latest_complete >= start_ts else start_ts
    for s in failed:
        D.record_symbol_fetch_failure(L, today, s, start_ts, window_end_ts, s in open_symbols, now)
    held = [s for s in failed if s in open_symbols]
    if held and minutes:
        stayed = day.get("lastProcessedBarEt") or "unset"
        print(f"HOLD {','.join(D.public_symbol(s) for s in held)} bars missing for an open position; processed-through stays {stayed}")
        minutes = []
    events = []

    def ev(kind, **kw):
        e = dict(at=iso(kw.pop("dt")), type=kind, **kw); L["events"].append(e); events.append(e)

    def close_pos(p, px, dt, reason):
        sign = 1 if p["side"] == "long" else -1
        pnl = round(sign * (px - p["entry"]) * p["qty"], 2)
        r = round(sign * (px - p["entry"]) / p["initialRiskPerShare"], 2)
        t = dict(p, exit=round(px, 4), exitAt=iso(dt), exitEt=et_str(dt), exitReason=reason, pnl=pnl, r=r, date=today.isoformat())
        L["closedTrades"].append(t); L["openPositions"].remove(p)
        L["balances"]["cash"] = round(L["balances"]["cash"] + pnl, 2)
        day["realizedPnl"] = round(day["realizedPnl"] + pnl, 2)
        day["wins" if pnl > 0 else "losses"] += 1
        ev("exit", dt=dt, symbol=p["symbol"], side=p["side"], setup=p["setup"], qty=p["qty"], price=round(px, 4), reason=reason, pnl=pnl, r=r)
        if not day["halted"] and day["realizedPnl"] <= R["day_loss_stop_pct"] * day["startEquity"]:
            day["halted"] = True; day["haltReason"] = "daily loss stop -4%"
            ev("halt", dt=dt, reason=day["haltReason"], realizedPnl=day["realizedPnl"])

    def block(sym, setup, dt, why):
        key = f"{sym}:{setup}:{why}"
        if key not in [b["key"] for b in day["blocked"]]:
            day["blocked"].append(dict(key=key, at=iso(dt), symbol=sym, setup=setup, reason=why))

    def log_eval(decision, ticker, dt, *, shares=0, entry_type="STOP_LIMIT", stop_loss=0.0,
                 take_profit=0.0, risk_dollars=0.0, rationale="", data_checks_passed=True):
        G.log_decision(
            decision=decision,
            ticker=D.public_symbol(ticker),
            shares=shares,
            entry_type=entry_type,
            stop_loss=stop_loss,
            take_profit=take_profit,
            risk_dollars=risk_dollars,
            rationale=rationale,
            data_checks_passed=data_checks_passed,
            timestamp=iso(dt) if dt is not None else None,
            day=today,
        )

    def data_ok_for(sym):
        name = names.get(sym) or {}
        halted = bool(name.get("halted") or (metas.get(sym) or {}).get("halted"))
        return G.check_intraday_data(sym, bars.get(sym), metas.get(sym), now, halted=halted)

    spy_trend = bool((wl.get("spy") or {}).get("priorTrendUp"))
    gate_logged = False
    for T in minutes:
        dt = datetime.fromtimestamp(T, D.ET)
        for p in list(L["openPositions"]):
            pos_ok, pos_why = data_ok_for(p["symbol"])
            if not pos_ok:
                # NO_TRADE is for entries and adds. A bad print must not stop or flatten the position.
                p["stale"] = True
                p["staleReason"] = pos_why
                L["stale"] = True
                L["staleReason"] = pos_why
                series = bars.get(p["symbol"]) or []
                if series and series[-1].get("c"):
                    p["last"] = round(series[-1]["c"], 4)
                log_eval(
                    "HOLD", p["symbol"], dt, shares=p.get("qty") or 0,
                    stop_loss=p.get("stop") or 0.0, take_profit=p.get("target") or 0.0,
                    rationale="HOLD open position: " + pos_why + "; no exit on bad prices",
                    data_checks_passed=False,
                )
                continue
            if p.get("stale"):
                p.pop("stale", None)
                p.pop("staleReason", None)
            i = idx.get(p["symbol"], {}).get(T)
            lng = p["side"] == "long"
            if dt >= st["flatten"]:
                prior = [x for x in bars.get(p["symbol"], []) if x["t"] <= T]
                if not prior:
                    continue
                ref = prior[-1]["o"] if prior[-1]["t"] == T else prior[-1]["c"]
                px = ref * (1 - R["slippage"] if lng else 1 + R["slippage"])
                close_pos(p, px, dt, "flatten"); continue
            if i is None:
                continue
            b = bars[p["symbol"]][i]
            stop_hit = (b["l"] <= p["stop"]) if lng else (b["h"] >= p["stop"])
            if stop_hit:
                base = min(b["o"], p["stop"]) if lng else max(b["o"], p["stop"])
                px = base * (1 - R["slippage"] if lng else 1 + R["slippage"])
                close_pos(p, px, dt, "breakeven stop" if p["beMoved"] else "stop"); continue
            if T == p["entryTs"]:
                continue
            tgt_hit = (b["h"] >= p["target"]) if lng else (b["l"] <= p["target"])
            if tgt_hit:
                px = max(b["o"], p["target"]) if lng else min(b["o"], p["target"])
                close_pos(p, px, dt, "target 2R"); continue
            one_r = p["entry"] + p["initialRiskPerShare"] if lng else p["entry"] - p["initialRiskPerShare"]
            if not p["beMoved"] and ((b["h"] >= one_r) if lng else (b["l"] <= one_r)):
                p["beMoved"] = True; p["stop"] = p["entry"]
                ev("stop_to_breakeven", dt=dt, symbol=p["symbol"], stop=p["stop"])
        marked = _marked_equity(L, bars, idx, T)
        D.note_equity(L, marked, iso(dt))
        if not (st["open"] + timedelta(minutes=5) <= dt < st["last_entry"]) or day["halted"] or dt < created:
            continue
        spy_ok, spy_why = data_ok_for("SPY")
        spy_i = idx.get("SPY", {}).get(T)
        if not spy_ok or spy_i is None or spy_i == 0:
            for s in names:
                log_eval("NO_TRADE", s, dt, rationale=spy_why or "SPY market data is missing", data_checks_passed=False)
            continue
        spy_prev, spy_vw = bars["SPY"][spy_i - 1]["c"], vw["SPY"][spy_i - 1]
        extra_halt, extra_why = G.daily_loss_halted(day.get("startEquity"), marked, R["day_loss_stop_pct"])
        if extra_halt and extra_why and extra_why.startswith("daily loss circuit breaker"):
            if not day["halted"]:
                day["halted"] = True
                day["haltReason"] = extra_why
                ev("halt", dt=dt, reason=day["haltReason"], realizedPnl=day["realizedPnl"])
            for s in names:
                log_eval("NO_TRADE", s, dt, rationale=extra_why, data_checks_passed=True)
            continue
        for s, n in names.items():
            data_passed, data_why = data_ok_for(s)
            if not data_passed:
                log_eval("NO_TRADE", s, dt, rationale=data_why, data_checks_passed=False)
                block(s, "DATA", dt, data_why)
                continue
            if day["trades"] >= R["max_trades"] or len(L["openPositions"]) >= R["max_open"]:
                log_eval("NO_TRADE", s, dt, rationale="existing day-trade limit: max trades or max open")
                break
            if s in day["tradedSymbols"] or any(p["symbol"] == s for p in L["openPositions"]) or s not in idx:
                log_eval("HOLD", s, dt, rationale="no new entry: name already traded or already open")
                continue
            i = idx[s].get(T)
            if i is None or i < 5:
                log_eval("HOLD", s, dt, rationale="waiting for enough completed bars")
                continue
            b, sb = bars[s][i], bars[s]
            sig = None
            orh = max(x["h"] for x in sb[:5]); orl = min(x["l"] for x in sb[:5])
            or_w = (orh - orl) / ((orh + orl) / 2)
            orb_ok = R["or_min_width"] <= or_w <= R["or_max_width"]
            if dt.time() < R["orb_last_entry"] and not orb_ok:
                block(s, "ORB", dt, f"skipped: OR width {or_w * 100:.2f}% outside 0.30-2.50%")
            if dt.time() < R["orb_last_entry"] and orb_ok:
                lt, stt = round(orh + 0.01, 2), round(orl - 0.01, 2)
                fresh_l = all(x["h"] < lt for x in sb[5:i]); fresh_s = all(x["l"] > stt for x in sb[5:i])
                if b["h"] >= lt and fresh_l:
                    sig = ("long", "ORB", lt, stt)
                elif b["l"] <= stt and fresh_s:
                    sig = ("short", "ORB", stt, lt)
            if sig is None and dt.time() >= R["vwap_first_entry"]:
                bucket = dt.replace(minute=dt.minute - dt.minute % 5, second=0)
                fm = D.five_min(sb[:i])
                done = [x for x in fm if x["dt"] + timedelta(minutes=5) <= bucket]
                need = R["vwap_wrong_side_bars"]
                if len(done) >= need + 1 and done[-1]["dt"] + timedelta(minutes=5) == bucket:
                    def vwap_at(end):
                        j = max(k for k, x in enumerate(sb) if x["dt"] < end); return vw[s][j]
                    B = done[-1]; prior = done[-1 - need:-1]
                    vB = vwap_at(B["dt"] + timedelta(minutes=5))
                    pv = [vwap_at(x["dt"] + timedelta(minutes=5)) for x in prior]
                    earlier = [x for x in sb[:i] if x["dt"] >= bucket]
                    if all(x["c"] <= v for x, v in zip(prior, pv)) and B["c"] > vB:
                        t_ = round(B["h"] + 0.01, 2)
                        if b["h"] >= t_ and all(x["h"] < t_ for x in earlier):
                            sig = ("long", "VWAP reclaim", t_, round(min(B["l"], prior[-1]["l"]) - 0.01, 2))
                    elif all(x["c"] < v for x, v in zip(prior, pv)) and B["h"] >= vB and B["c"] < vB:
                        t_ = round(B["l"] - 0.01, 2)
                        if b["l"] <= t_ and all(x["l"] > t_ for x in earlier):
                            sig = ("short", "VWAP rejection", t_, round(B["h"] + 0.01, 2))
            if sig is None:
                log_eval("HOLD", s, dt, rationale="no ORB or VWAP signal")
                continue
            side, setup, trig, stop = sig
            book_why = D.entry_block_reason(L, dt, marked)
            if book_why:
                block(s, setup, dt, book_why)
                log_eval("NO_TRADE", s, dt, stop_loss=stop, rationale=book_why)
                if not gate_logged:
                    print("ENTRY_BLOCK " + book_why)
                    gate_logged = True
                continue
            if D.in_blackout(dt):
                block(s, setup, dt, "data-release blackout")
                log_eval("NO_TRADE", s, dt, stop_loss=stop, rationale="data-release blackout")
                continue
            if side == "long":
                if not spy_trend:
                    block(s, setup, dt, "longs blocked: SPY prior-day trend down")
                    log_eval("NO_TRADE", s, dt, stop_loss=stop, rationale="longs blocked: SPY prior-day trend down")
                    continue
                if not spy_prev > spy_vw:
                    block(s, setup, dt, "longs blocked: SPY below VWAP")
                    log_eval("NO_TRADE", s, dt, stop_loss=stop, rationale="longs blocked: SPY below VWAP")
                    continue
            else:
                low_today = min(x["l"] for x in sb[:i + 1])
                if spy_prev >= spy_vw:
                    block(s, setup, dt, "shorts blocked: SPY above VWAP")
                    log_eval("NO_TRADE", s, dt, stop_loss=stop, rationale="shorts blocked: SPY above VWAP")
                    continue
                if trig < R["short_min_price"]:
                    block(s, setup, dt, "shorts blocked: under $10")
                    log_eval("NO_TRADE", s, dt, stop_loss=stop, rationale="shorts blocked: under $10")
                    continue
                if n.get("rule201PrevDay") or low_today <= 0.9 * n["prevClose"]:
                    block(s, setup, dt, "shorts blocked: Rule 201")
                    log_eval("NO_TRADE", s, dt, stop_loss=stop, rationale="shorts blocked: Rule 201")
                    continue
                if not sb[i - 1]["c"] < vw[s][i - 1]:
                    block(s, setup, dt, "shorts blocked: not below own VWAP")
                    log_eval("NO_TRADE", s, dt, stop_loss=stop, rationale="shorts blocked: not below own VWAP")
                    continue
            lng = side == "long"
            base = max(trig, b["o"]) if lng else min(trig, b["o"])
            entry = base * (1 + R["slippage"] if lng else 1 - R["slippage"])
            rps = (entry - stop) if lng else (stop - entry)
            if rps <= 0:
                block(s, setup, dt, "gap through stop at entry")
                log_eval("NO_TRADE", s, dt, stop_loss=stop, rationale="gap through stop at entry")
                continue
            if rps / entry > R["max_stop_pct"]:
                why_wide = f"skipped: too wide (stop {100 * rps / entry:.2f}% of price > 2.50%)"
                block(s, setup, dt, why_wide)
                log_eval("NO_TRADE", s, dt, stop_loss=stop, rationale=why_wide)
                continue
            equity = L["balances"]["cash"]
            open_notional = sum(p["qty"] * p["entry"] for p in L["openPositions"])
            policy = D.sizing_policy(L, dt)
            available = max(0.0, equity - open_notional)
            qty, why = D.size_position(equity, entry, rps, available, open_notional, policy)
            if qty < 1:
                block(s, setup, dt, why or "skipped: size rounds to 0 shares")
                log_eval("NO_TRADE", s, dt, stop_loss=stop, rationale=why or "skipped: size rounds to 0 shares")
                continue
            tgt = entry + R["target_r"] * rps if lng else entry - R["target_r"] * rps
            thesis, invalidation = G.thesis_and_invalidation(setup, side, stop, entry)
            stock_ind = G.indicators_from_bars(daily.get(s) or [])
            spy_ind = G.indicators_from_bars(daily.get("SPY") or [])
            closed_today = [t["symbol"] for t in L.get("closedTrades") or [] if t.get("date") == today.isoformat()]
            verdict = G.evaluate_new_entry(
                ticker=s,
                side=side,
                entry=entry,
                stop=stop,
                proposed_stop=stop,
                target=tgt,
                shares=qty,
                equity=marked,
                start_equity=day.get("startEquity"),
                current_equity=marked,
                open_count=len(L["openPositions"]),
                existing_max_open=R["max_open"],
                existing_risk_pct=policy["risk_pct"],
                existing_daily_loss_pct=R["day_loss_stop_pct"],
                data_ok=True,
                entry_type="STOP_LIMIT",
                timestamp=iso(dt),
                day=today,
                thesis=thesis,
                invalidation_price=invalidation,
                bear_case=G.bear_case_for(setup, side, invalidation),
                setup=setup,
                allowed_tickers=set(names),
                long_only=False,
                last_price=b["c"],
                open_positions=L["openPositions"],
                closed_symbols_today=closed_today,
                indicators=stock_ind,
                spy_indicators=spy_ind,
                earnings_date=G.earnings_date_from_row(n),
                hold_sessions=1,
                session=today.isoformat(),
                require_indicators=True,
            )
            if not verdict.get("_allowed"):
                block(s, setup, dt, verdict.get("rationale") or "guardrail rejected the entry")
                continue
            qty = int(verdict.get("_shares") or verdict.get("shares") or 0)
            if qty < 1:
                block(s, setup, dt, "guardrail size rounds to 0 shares")
                continue
            try:
                G.assert_sized_from_structural_stop(
                    equity, policy["risk_pct"], entry, stop, stop, qty, side,
                )
            except G.GuardrailReject as error:
                block(s, setup, dt, str(error))
                log_eval("NO_TRADE", s, dt, stop_loss=stop, rationale=str(error))
                continue
            p = dict(id=f"dt-{today.isoformat()}-{s}-{len(L['closedTrades']) + len(L['openPositions']) + 1}", symbol=s, side=side,
                     setup=setup, qty=qty, trigger=trig, entry=round(entry, 4), stop=stop, plannedStop=stop,
                     target=round(tgt, 4), initialRiskPerShare=round(rps, 4), riskUsd=round(qty * rps, 2),
                     plannedRiskUsd=round(equity * policy["risk_pct"], 2), notional=round(qty * entry, 2),
                     entryTs=T, openedAt=iso(dt), openedEt=et_str(dt), beMoved=False, planned=True,
                     spyVsVwap=round(spy_prev - spy_vw, 3))
            L["openPositions"].append(p)
            day["trades"] += 1; day["tradedSymbols"].append(s)
            day["maxConcurrent"] = max(day["maxConcurrent"], len(L["openPositions"]))
            ev("entry", dt=dt, symbol=s, side=side, setup=setup, qty=qty, price=p["entry"], stop=stop, target=p["target"], riskUsd=p["riskUsd"])
            _record_entry(p)
    if minutes:
        day["lastProcessedTs"] = minutes[-1]
        day["lastProcessedBarEt"] = et_str(datetime.fromtimestamp(minutes[-1], D.ET))
    unreal = 0.0
    any_stale = False
    for p in L["openPositions"]:
        pos_ok, pos_why = data_ok_for(p["symbol"])
        b = bars.get(p["symbol"])
        if b:
            last = b[-1]["c"]; p["last"] = round(last, 4)
            unreal += (last - p["entry"]) * p["qty"] * (1 if p["side"] == "long" else -1)
        if not pos_ok:
            any_stale = True
            p["stale"] = True
            p["staleReason"] = pos_why
            L["stale"] = True
            L["staleReason"] = pos_why
    if not any_stale and L.get("stale") and not any(p.get("stale") for p in L["openPositions"]):
        L["stale"] = False
        L["staleReason"] = ""
    bal = L["balances"]
    bal["equity"] = round(bal["cash"] + unreal, 2)
    bal["openNotional"] = round(sum(p["qty"] * p["entry"] for p in L["openPositions"]), 2)
    D.stamp_buying_power(bal, L)
    bal["versusStartUsd"] = round(bal["equity"] - L["account"]["startingEquity"], 2)
    bal["versusStartPct"] = round(100 * bal["versusStartUsd"] / L["account"]["startingEquity"], 2)
    bal["asOf"] = iso(now); bal["asOfEt"] = et_str(now)
    D.note_equity(L, bal["equity"], bal["asOf"])
    D.save_json(D.LEDGER, L); D.write_ledger_md(L)
    if events:
        for e in events:
            print("EVENTS " + " ".join(f"{k}={v}" for k, v in e.items()))
    else:
        print(f"NO_CHANGE (processed through {day['lastProcessedBarEt']}; open {len(L['openPositions'])}; trades today {day['trades']}; blocked signals {len(day['blocked'])})")
    return events


def _record_entry(p):
    """A confirmed day-trade entry. Stops, targets, and the flatten are not entries."""
    scripts = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir, os.pardir, os.pardir, os.pardir, "scripts"))
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import buys_feed
    buys_feed.record_buy(
        "day-trade", p["symbol"], p["side"], p["qty"], p["entry"], p["stop"], p["target"], p["openedAt"],
        status="filled",
    )


if __name__ == "__main__":
    try:
        step()
    except D.DataError as err:
        D.note_data_failure(str(err))
        print(f"DATA_UNAVAILABLE {err}")
