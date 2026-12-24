#!/usr/bin/env python3
"""ST-41: PR #389 day-trade guardrails vs the pre-merge baseline (1b6ec30). Paper only, simulated money.
See PREREG.md (sha256 in PREREG.sha256). Usage:
  python3 study.py build_earnings
  python3 study.py run dev|test [sip|iex]
  python3 study.py leak dev
Signals/exits port the baseline intraday_step.py loop (as in backtests study-1 sim.py); guardrails call the merged
scripts/paper_guardrails.py (7debba0) functions directly."""
import sys, os, json, pickle, math, glob, bisect
from datetime import datetime, date, time as dtime, timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
W = '/workspace/pr389-guardrails'; S = W + '/scratch'
sys.path.insert(0, W + '/engine_base')
os.environ['PAPER_DECISION_LOG_DIR'] = S + '/declog'
import dtlib as D
import paper_guardrails_merged as G
ET = ZoneInfo('America/New_York')
EARLY = {'2016-11-25', '2017-07-03', '2017-11-24', '2018-07-03', '2018-11-23', '2018-12-24', '2019-07-03', '2019-11-29',
         '2019-12-24', '2020-11-27', '2020-12-24', '2021-11-26', '2022-11-25', '2023-07-03', '2023-11-24',
         '2024-07-03', '2024-11-29', '2024-12-24', '2025-07-03', '2025-11-28', '2025-12-24', '2026-11-27'}
D.EARLY_CLOSES = set(D.EARLY_CLOSES) | EARLY
WINDOWS = {'dev': (date(2016, 1, 4), date(2020, 12, 31)), 'test': (date(2021, 1, 4), date(2026, 11, 30))}
VARIANTS = {
    'B0_baseline': set(),
    'V1_full_bundle': {'a', 'b', 'c', 'd', 'e', 'f', 'g', 'data'},
    'V2_trend_agreement': {'a'},
    'V3_sizing_caps': {'f', 'g'},
    'V4_earnings_block': {'c'},
    'V5_minus2pct_halt': {'e'},
}
COSTS = [0.0005, 0.0010, 0.0015]
POLICY = {'risk_pct': 0.005, 'bp_multiple': 1.0}

# ---------------- earnings (EDGAR 8-K Item 2.02) ----------------
def build_earnings():
    SUB = "/workspace/net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub"
    t2c = pickle.load(open("/workspace/prereg-struct-counts/t2c.pkl", "rb"))
    t2c = {str(k).upper().replace(".", "-"): int(v) for k, v in dict(t2c).items()}
    for v in json.load(open("/workspace/prereg-struct-counts/company_tickers.json")).values():
        t2c.setdefault(v["ticker"].upper().replace(".", "-"), int(v["cik_str"]))
    cik_events = {}
    def add(cik, acc, fdate):
        cik_events.setdefault(int(cik), {})[acc] = fdate
    for f in glob.glob(SUB + '/*.json'):
        o = json.load(open(f)); r = o["filings"]["recent"] if "filings" in o else o
        base = os.path.basename(f); cik = int(base[3:13])
        for fm, it, fd, an in zip(r["form"], r.get("items", [""] * len(r["form"])), r["filingDate"], r["acceptanceDateTime"]):
            if fm.startswith("8-K") and "2.02" in (it or ""):
                add(cik, an, fd)
    for fn in ('earn_events_8k.json', 'earn_events_extra.json'):
        for row in json.load(open('/workspace/stock-trader/practice/candidate-screen-2026-12-24/' + fn)):
            sym, cik, an = row[0], row[1], row[2]
            t2c.setdefault(sym.upper().replace('.', '-'), int(cik))
            add(cik, an, None)
    out = {}
    for cik, ev in cik_events.items():
        lst = []
        for an, fd in ev.items():
            t = datetime.fromisoformat(an.replace('Z', '+00:00')).astimezone(ET)
            lst.append((t.date().isoformat(), t.strftime('%H:%M')))
        out[str(cik)] = sorted(set(lst))
    pickle.dump(dict(t2c=t2c, cik_events=out), open(S + '/earnings.pkl', 'wb'))
    print('ciks with events', len(out), 'tickers mapped', len(t2c))

_E = None
def earnings_for(sym, sessions):
    """Returns (covered, reaction_sessions sorted list, filing_dates sorted list)."""
    global _E
    if _E is None:
        _E = pickle.load(open(S + '/earnings.pkl', 'rb'))
    cik = _E['t2c'].get(sym.upper().replace('.', '-'))
    ev = _E['cik_events'].get(str(cik)) if cik else None
    if not ev:
        return False, [], []
    react = set(); fdates = []
    for d, hm in ev:
        dd = date.fromisoformat(d); fdates.append(dd)
        if hm < '09:30':
            k = bisect.bisect_left(sessions, dd)
        else:
            k = bisect.bisect_right(sessions, dd)
        if k < len(sessions):
            react.add(sessions[k])
    return True, sorted(react), sorted(set(fdates))

# ---------------- daily indicators (completed prior-day bars only) ----------------
_DAILY = None
def daily_bars(sym):
    global _DAILY
    if _DAILY is None:
        df = pd.read_pickle(S + '/daily_sip_long.pkl')
        df['date'] = pd.to_datetime(df['date']).dt.date
        _DAILY = {s: g.sort_values('date') for s, g in df.groupby('sym')}
    g = _DAILY.get(sym)
    if g is None:
        return None
    return g

def prior_daily(sym, day, n=130, partial=None):
    g = daily_bars(sym)
    if g is None:
        return []
    dates = g['date'].values
    k = bisect.bisect_left(list(dates), day)
    sub = g.iloc[max(0, k - n):k]
    bars = [dict(dt=datetime.combine(r.date, dtime(0, 0), ET), o=r.o, h=r.h, l=r.l, c=r.c) for r in sub.itertuples()]
    if partial is not None:
        bars.append(partial)
    return bars

# ---------------- simulation ----------------
def watchlist(day):
    rows = sorted(day['top'], key=lambda r: abs(r['gapPct']) * min(r['rvol'] or 1, 10), reverse=True)
    return rows[:D.R['max_watch']]

def load_days(feed, window):
    a, b = WINDOWS[window]
    out = []
    for f in sorted(glob.glob(f'{S}/days_{feed}/*.pkl')):
        d = date.fromisoformat(os.path.basename(f)[:10])
        if a <= d <= b:
            out.append(f)
    return out

def simulate(files, variant, slip, sessions, leak=None):
    flags = VARIANTS[variant]
    R = dict(D.R); R['slippage'] = slip
    equity = 1000.0; peak = 1000.0
    trades = []; daily_eq = []; blocks = {}
    for fp in files:
        day = pickle.load(open(fp, 'rb'))
        today = day['date']; st = D.session_times(today)
        names = {n['symbol']: n for n in watchlist(day)}
        bars = {s: [x for x in b if st['open'] <= x['dt'] < st['close']] for s, b in day['bars'].items() if s in names or s == 'SPY'}
        start_eq = equity
        if not names or 'SPY' not in bars or not bars['SPY']:
            daily_eq.append((today, equity)); continue
        vw = {s: D.vwap_series(b) for s, b in bars.items()}
        idx = {s: {x['t']: i for i, x in enumerate(b)} for s, b in bars.items()}
        minutes = sorted({x['t'] for b in bars.values() for x in b})
        cash = start_eq; open_pos = []; closed = []
        dd = dict(trades=0, realized=0.0, halted=False, traded=[])
        spy_trend = day['spy']['priorTrendUp']
        or_end = st['open'] + timedelta(minutes=5)
        ind_cache = {}

        def marked(T):
            unreal = 0.0
            for p in open_pos:
                series = bars.get(p['symbol']) or []
                prior = [x for x in series if x['t'] <= T]
                if not prior: continue
                last = prior[-1]['c']; sign = 1 if p['side'] == 'long' else -1
                unreal += sign * (last - p['entry']) * p['qty']
            return cash + unreal

        def close_pos(p, px, dt, reason, gap=False):
            nonlocal cash
            sign = 1 if p['side'] == 'long' else -1
            pnl = sign * (px - p['entry']) * p['qty']; r = sign * (px - p['entry']) / p['rps']
            closed.append(dict(p, exit=px, exitDt=dt, exitReason=reason, pnl=pnl, r=r, date=today, gapStop=gap))
            open_pos.remove(p); cash += pnl; dd['realized'] += pnl
            if not dd['halted'] and dd['realized'] <= R['day_loss_stop_pct'] * start_eq:
                dd['halted'] = True

        def block(why):
            blocks[why] = blocks.get(why, 0) + 1

        def indicators(s, T=None):
            key = (s, T if leak else None)
            if key in ind_cache: return ind_cache[key]
            partial = None
            if leak and T is not None:
                sb = [x for x in bars.get(s, []) if x['t'] <= T]
                if sb:
                    partial = dict(dt=datetime.combine(today, dtime(0, 0), ET), o=sb[0]['o'], h=max(x['h'] for x in sb),
                                   l=min(x['l'] for x in sb), c=sb[-1]['c'])
            ind_cache[key] = G.indicators_from_bars(prior_daily(s, today, partial=partial))
            return ind_cache[key]

        for T in minutes:
            dt = datetime.fromtimestamp(T, ET)
            for p in list(open_pos):
                lng = p['side'] == 'long'; i = idx[p['symbol']].get(T)
                if dt >= st['flatten']:
                    prior = [x for x in bars[p['symbol']] if x['t'] <= T]
                    if not prior: continue
                    ref = prior[-1]['o'] if prior[-1]['t'] == T else prior[-1]['c']
                    close_pos(p, ref * (1 - slip if lng else 1 + slip), dt, 'flatten'); continue
                if i is None: continue
                b = bars[p['symbol']][i]
                if (b['l'] <= p['stop']) if lng else (b['h'] >= p['stop']):
                    gap = (b['o'] < p['stop']) if lng else (b['o'] > p['stop'])
                    base = min(b['o'], p['stop']) if lng else max(b['o'], p['stop'])
                    close_pos(p, base * (1 - slip if lng else 1 + slip), dt, 'breakeven stop' if p['beMoved'] else 'stop', gap and not p['beMoved']); continue
                if T == p['entryTs']: continue
                if (b['h'] >= p['target']) if lng else (b['l'] <= p['target']):
                    close_pos(p, max(b['o'], p['target']) if lng else min(b['o'], p['target']), dt, 'target 2R'); continue
                one_r = p['entry'] + p['rps'] if lng else p['entry'] - p['rps']
                if not p['beMoved'] and ((b['h'] >= one_r) if lng else (b['l'] <= one_r)):
                    p['beMoved'] = True; p['stop'] = p['entry']
            mk = marked(T)
            if not (st['open'] + timedelta(minutes=5) <= dt < st['last_entry']) or dd['halted']:
                continue
            if 'e' in flags:
                eh, why = G.daily_loss_halted(start_eq, mk, R['day_loss_stop_pct'])
                if eh and why and why.startswith('daily loss circuit breaker'):
                    dd['halted'] = True; block('guard: -2% circuit'); continue
            spy_i = idx['SPY'].get(T)
            if spy_i is None or spy_i == 0: continue
            if 'data' in flags:
                ok, _ = G.check_intraday_data('SPY', bars['SPY'][:spy_i + 1], None, dt + timedelta(minutes=1))
                if not ok: block('guard: SPY data'); continue
            spy_prev, spy_vw = bars['SPY'][spy_i - 1]['c'], vw['SPY'][spy_i - 1]
            for s, n in names.items():
                if dd['trades'] >= R['max_trades'] or len(open_pos) >= R['max_open']: break
                if s in dd['traded'] or any(p['symbol'] == s for p in open_pos) or s not in idx: continue
                i = idx[s].get(T)
                if i is None: continue
                if 'data' in flags:
                    ok, _ = G.check_intraday_data(s, bars[s][:i + 1], None, dt + timedelta(minutes=1))
                    if not ok: block('guard: symbol data'); continue
                sb = bars[s]; b = sb[i]
                if i < 5: continue
                orbars = sb[:5]   # baseline engine: first five 1-minute bars
                sig = None
                orh = max(x['h'] for x in orbars); orl = min(x['l'] for x in orbars)
                or_w = (orh - orl) / ((orh + orl) / 2)
                orb_ok = R['or_min_width'] <= or_w <= R['or_max_width']
                if dt.time() < R['orb_last_entry'] and orb_ok:
                    lt, stt = round(orh + 0.01, 2), round(orl - 0.01, 2)
                    after = sb[5:i]
                    fresh_l = all(x['h'] < lt for x in after); fresh_s = all(x['l'] > stt for x in after)
                    if b['h'] >= lt and fresh_l: sig = ('long', 'ORB', lt, stt)
                    elif b['l'] <= stt and fresh_s: sig = ('short', 'ORB', stt, lt)
                if sig is None and dt.time() >= R['vwap_first_entry']:
                    bucket = dt.replace(minute=dt.minute - dt.minute % 5, second=0)
                    fm = D.five_min(sb[:i])
                    done = [x for x in fm if x['dt'] + timedelta(minutes=5) <= bucket]
                    need = R['vwap_wrong_side_bars']
                    if len(done) >= need + 1 and done[-1]['dt'] + timedelta(minutes=5) == bucket:
                        def vwap_at(end):
                            j = max(k for k, x in enumerate(sb) if x['dt'] < end); return vw[s][j]
                        B = done[-1]; prior = done[-1 - need:-1]
                        vB = vwap_at(B['dt'] + timedelta(minutes=5))
                        pv = [vwap_at(x['dt'] + timedelta(minutes=5)) for x in prior]
                        earlier = [x for x in sb[:i] if x['dt'] >= bucket]
                        if all(x['c'] <= v for x, v in zip(prior, pv)) and B['c'] > vB:
                            t_ = round(B['h'] + 0.01, 2)
                            if b['h'] >= t_ and all(x['h'] < t_ for x in earlier):
                                sig = ('long', 'VWAP reclaim', t_, round(min(B['l'], prior[-1]['l']) - 0.01, 2))
                        elif all(x['c'] < v for x, v in zip(prior, pv)) and B['h'] >= vB and B['c'] < vB:
                            t_ = round(B['l'] - 0.01, 2)
                            if b['l'] <= t_ and all(x['l'] > t_ for x in earlier):
                                sig = ('short', 'VWAP rejection', t_, round(B['h'] + 0.01, 2))
                if sig is None: continue
                side, setup, trig, stop = sig
                if peak > 0 and mk <= peak * (1 - D.DRAWDOWN_BLOCK_PCT):
                    block('baseline: 10% drawdown'); continue
                if D.in_blackout(dt): continue
                if side == 'long':
                    if not spy_trend: continue
                    if not spy_prev > spy_vw: continue
                else:
                    low_today = min(x['l'] for x in sb[:i + 1])
                    if spy_prev >= spy_vw: continue
                    if trig < R['short_min_price']: continue
                    if n.get('rule201PrevDay') or low_today <= 0.9 * n['prevClose']: continue
                    if not sb[i - 1]['c'] < vw[s][i - 1]: continue
                lng = side == 'long'
                base = max(trig, b['o']) if lng else min(trig, b['o'])
                entry = base * (1 + slip if lng else 1 - slip)
                rps = (entry - stop) if lng else (stop - entry)
                if rps <= 0: continue
                if rps / entry > R['max_stop_pct']: continue
                eq_cash = cash
                open_notional = sum(p['qty'] * p['entry'] for p in open_pos)
                available = max(0.0, eq_cash - open_notional)
                qty, why = D.size_position(eq_cash, entry, rps, available, open_notional, POLICY)
                if qty < 1: continue
                tgt = entry + R['target_r'] * rps if lng else entry - R['target_r'] * rps
                ind = indicators(s, T)
                covered, react, fdates = earnings_for(s, sessions)
                earn_date = None
                if covered:
                    # PR rule compares the earnings DATE with the session; use the filing date (report date).
                    k = bisect.bisect_left(fdates, today)
                    if k < len(fdates): earn_date = fdates[k].isoformat()
                if leak is not None:
                    base_ind = indicators(s, None) if leak is not None else ind
                    leak.append(dict(date=today, symbol=s, side=side,
                                     dis_prior=G.trends_disagree(base_ind) if not G.missing_indicator_reason(base_ind) else None,
                                     dis_partial=G.trends_disagree(ind) if not G.missing_indicator_reason(ind) else None,
                                     atr_prior=base_ind.get('atr'), atr_partial=ind.get('atr')))
                if flags:
                    # V1 calls the merged evaluate_new_entry; single-rule variants apply the same merged functions.
                    rejected = None
                    if variant == 'V1_full_bundle':
                        v = G.evaluate_new_entry(ticker=s, side=side, entry=entry, stop=stop, proposed_stop=stop, target=tgt,
                                                 shares=qty, equity=mk, start_equity=start_eq, current_equity=mk,
                                                 open_count=len(open_pos), existing_max_open=R['max_open'],
                                                 existing_risk_pct=POLICY['risk_pct'], existing_daily_loss_pct=R['day_loss_stop_pct'],
                                                 data_ok=True, entry_type='STOP_LIMIT', log=False, setup=setup,
                                                 allowed_tickers=set(names), long_only=False, last_price=b['c'],
                                                 open_positions=open_pos,
                                                 closed_symbols_today=[t['symbol'] for t in closed],
                                                 indicators=ind, spy_indicators=indicators('SPY', T),
                                                 earnings_date=earn_date, hold_sessions=1, session=today.isoformat(),
                                                 require_indicators=True)
                        if not v.get('_allowed'):
                            rejected = v.get('rationale') or 'guard'
                        else:
                            qty = int(v.get('_shares') or 0)
                            try:
                                G.assert_sized_from_structural_stop(eq_cash, POLICY['risk_pct'], entry, stop, stop, qty, side)
                            except G.GuardrailReject as e:
                                rejected = str(e)
                    else:
                        if 'a' in flags:
                            miss = G.missing_indicator_reason(ind)
                            if miss: rejected = miss
                            elif G.trends_disagree(ind): rejected = 'guard: trends disagree'
                        if rejected is None and 'c' in flags:
                            if earn_date and G.earnings_in_hold_window(earn_date, today.isoformat(), 1):
                                rejected = 'guard: earnings'
                        if rejected is None and 'f' in flags:
                            atr = ind.get('atr')
                            if atr is not None:
                                q2, w2 = G.shrink_for_gap(qty, entry, stop, atr, mk, side)
                                if q2 < 1: rejected = w2
                                else: qty = q2
                        if rejected is None and 'g' in flags:
                            ok, w2, _ = G.check_risk_per_trade(mk, qty, entry, stop, POLICY['risk_pct'])
                            if not ok: rejected = w2
                            else:
                                ok, w2 = G.check_notional(mk, qty, entry)
                                if not ok: rejected = w2
                                else:
                                    ok, w2 = G.check_max_positions(len(open_pos), R['max_open'])
                                    if not ok: rejected = w2
                    if rejected is not None:
                        block(rejected.split(':')[0][:60] + ': ' + rejected.split(':', 1)[-1].strip()[:50]); continue
                    if qty < 1: continue
                held_earn = any(today <= x <= today for x in react)
                open_pos.append(dict(symbol=s, side=side, setup=setup, qty=qty, entry=entry, stop=stop, plannedStop=stop,
                                     target=tgt, rps=rps, entryTs=T, entryDt=dt, beMoved=False, earnCovered=covered,
                                     heldThroughEarnings=held_earn, startEq=start_eq))
                dd['trades'] += 1; dd['traded'].append(s)
        for p in list(open_pos):
            lb = bars[p['symbol']][-1]; lng = p['side'] == 'long'
            close_pos(p, lb['c'] * (1 - slip if lng else 1 + slip), lb['dt'], 'end of data')
        equity = cash
        peak = max(peak, equity)
        trades.extend(closed)
        daily_eq.append((today, equity))
    return trades, daily_eq, blocks

# ---------------- metrics ----------------
def boot_lb(trades, seed=389, n=2000):
    if not trades: return None
    by = {}
    for t in trades: by.setdefault(t['date'], []).append(t['r'])
    days = list(by.values()); rng = np.random.default_rng(seed)
    sums = np.array([sum(x) for x in days]); cnt = np.array([len(x) for x in days])
    out = []
    for _ in range(n):
        k = rng.integers(0, len(days), len(days))
        out.append(sums[k].sum() / cnt[k].sum())
    return float(np.percentile(out, 2.5))

def metrics(tr_by_cost, daily_eq, spy):
    tr = tr_by_cost[0.0005]
    res = dict(trades=len(tr))
    for c in COSTS:
        tt = tr_by_cost[c]
        res[f'expR_{c}'] = float(np.mean([t['r'] for t in tt])) if tt else None
    res['lb95'] = boot_lb(tr)
    q = {}
    for t in tr_by_cost[0.0005]:
        k = f"{t['date'].year}Q{(t['date'].month - 1) // 3 + 1}"; q.setdefault(k, []).append(t['r'])
    res['quarters_pos'] = sum(1 for v in q.values() if np.mean(v) > 0); res['quarters'] = len(q)
    eq = pd.Series([e for _, e in daily_eq], index=[d for d, _ in daily_eq])
    res['end_equity'] = float(eq.iloc[-1]) if len(eq) else None
    res['total_return'] = float(eq.iloc[-1] / 1000 - 1) if len(eq) else None
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25 if len(eq) else 0
    res['cagr'] = float((eq.iloc[-1] / 1000) ** (1 / yrs) - 1) if yrs > 0 and eq.iloc[-1] > 0 else None
    curve = pd.concat([pd.Series([1000.0]), eq.reset_index(drop=True)])
    res['max_dd'] = float((curve / curve.cummax() - 1).min())
    pn = [t['pnl'] for t in tr]
    wins = [x for x in pn if x > 0]; losses = [x for x in pn if x <= 0]
    res['win_rate'] = len(wins) / len(pn) if pn else None
    res['avg_win'] = float(np.mean(wins)) if wins else None
    res['avg_loss'] = float(np.mean(losses)) if losses else None
    res['profit_factor'] = float(sum(wins) / -sum(losses)) if losses and sum(losses) < 0 else None
    res['avg_hold_min'] = float(np.mean([(t['exitDt'] - t['entryDt']).total_seconds() / 60 for t in tr])) if tr else None
    res['spy_buy_hold'] = spy
    # audits
    gaps = [t for t in tr if t.get('gapStop')]
    res['gap_stops'] = len(gaps)
    res['gap_stop_extra_loss_usd'] = float(sum((t['plannedStop'] - t['exit']) * t['qty'] * (1 if t['side'] == 'long' else -1) for t in gaps))
    cov = [t for t in tr if t['earnCovered']]
    res['earn_covered_trades'] = len(cov)
    res['held_through_earnings'] = sum(1 for t in cov if t['heldThroughEarnings'])
    worst = 0; cur = 0; worst_loss = 0.0; cur_loss = 0.0
    for t in tr:
        if t['pnl'] <= 0:
            cur += 1; cur_loss += t['pnl']
            if cur > worst: worst = cur
            worst_loss = min(worst_loss, cur_loss)
        else:
            cur = 0; cur_loss = 0.0
    res['worst_losing_streak'] = worst; res['worst_streak_pnl_usd'] = float(worst_loss)
    return res

def spy_bh(window):
    g = daily_bars('SPY'); a, b = WINDOWS[window]
    g = g[(g.date >= a) & (g.date <= b)]
    return float(g.c.iloc[-1] / g.o.iloc[0] - 1)

def run(window, feed='sip'):
    files = load_days(feed, window)
    sessions = sorted(pd.read_pickle(S + '/daily_sip_long.pkl').query("sym == 'SPY'")['date'].pipe(pd.to_datetime).dt.date.unique())
    spy = spy_bh(window)
    out = dict(window=window, feed=feed, sessions=len(files), variants={})
    allt = {}
    for v in VARIANTS:
        trc = {}; de = None; bl = None
        for c in COSTS:
            tr, de_, bl_ = simulate(files, v, c, sessions)
            trc[c] = tr
            if c == 0.0005: de, bl = de_, bl_
        m = metrics(trc, de, spy)
        m['blocks'] = bl
        # sub-window Jul 2025 - Nov 2026
        sub = [t for t in trc[0.0005] if t['date'] >= date(2025, 7, 1)]
        m['sub_jul25_nov26_trades'] = len(sub)
        m['sub_jul25_nov26_expR'] = float(np.mean([t['r'] for t in sub])) if sub else None
        out['variants'][v] = m
        allt[v] = pd.DataFrame([{k: t[k] for k in ('date', 'symbol', 'side', 'setup', 'qty', 'entry', 'exit', 'exitReason', 'pnl', 'r', 'gapStop', 'earnCovered', 'heldThroughEarnings')} for t in trc[0.0005]])
        print(v, {k: (round(x, 4) if isinstance(x, float) else x) for k, x in m.items() if k != 'blocks'}, flush=True)
        ck = dict(done=list(out['variants']))
        json.dump(ck, open(f'{S}/checkpoint_{window}_{feed}.json', 'w'))
    b0 = out['variants']['B0_baseline']
    for v, m in out['variants'].items():
        fails = []
        if m['trades'] < 150: fails.append('trades<150')
        if m['expR_0.0005'] is None or m['expR_0.0005'] < 0.2: fails.append('expR<0.2')
        if m['lb95'] is None or m['lb95'] <= 0: fails.append('LB95<=0')
        if m['expR_0.001'] is None or m['expR_0.001'] <= 0: fails.append('not positive at 0.10%')
        if m['quarters'] == 0 or m['quarters_pos'] <= m['quarters'] / 2: fails.append('not positive in most quarters')
        if v != 'B0_baseline':
            if (m['expR_0.0005'] or -9) <= (b0['expR_0.0005'] or -9): fails.append('does not beat baseline expR')
            if (m['total_return'] or -9) < (b0['total_return'] or -9): fails.append('total return below baseline')
        m['fails'] = fails; m['verdict'] = 'PASS' if not fails else 'FAIL'
    json.dump(out, open(f'{W}/summary_{window}_{feed}.json', 'w'), indent=1, default=str)
    for v, df in allt.items():
        df.to_csv(f'{S}/trades_{window}_{feed}_{v}.csv', index=False)
    print('done', window, feed)

def leak(window='dev'):
    files = load_days('sip', window)
    sessions = sorted(pd.read_pickle(S + '/daily_sip_long.pkl').query("sym == 'SPY'")['date'].pipe(pd.to_datetime).dt.date.unique())
    L = []
    simulate(files, 'B0_baseline', 0.0005, sessions, leak=L)
    n = len(L)
    both = [x for x in L if x['dis_prior'] is not None and x['dis_partial'] is not None]
    flip = [x for x in both if x['dis_prior'] != x['dis_partial']]
    atr = [abs(x['atr_partial'] / x['atr_prior'] - 1) for x in L if x['atr_prior'] and x['atr_partial']]
    res = dict(signals=n, comparable=len(both), trend_decision_flips=len(flip),
               prior_disagree=sum(1 for x in both if x['dis_prior']), partial_disagree=sum(1 for x in both if x['dis_partial']),
               missing_prior=sum(1 for x in L if x['dis_prior'] is None), missing_partial=sum(1 for x in L if x['dis_partial'] is None),
               atr_rel_change_median=float(np.median(atr)) if atr else None, atr_rel_change_p90=float(np.percentile(atr, 90)) if atr else None)
    json.dump(res, open(f'{W}/leak_{window}.json', 'w'), indent=1)
    print(res)

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'build_earnings': build_earnings()
    elif cmd == 'run': run(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'sip')
    elif cmd == 'leak': leak(sys.argv[2] if len(sys.argv) > 2 else 'dev')
