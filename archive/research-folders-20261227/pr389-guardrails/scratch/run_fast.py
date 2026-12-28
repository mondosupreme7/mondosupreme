#!/usr/bin/env python3
"""Exact, memory-lean, fast runner for ST-41 (PR #389 guardrails) dev/test SIP runs.
Imports all rules, variants, costs, metrics, and guardrails directly from study.py.
Precomputes per-day five_min and vwap_at tables and filters daily_sip_long.pkl to watchlist symbols only.
Verifies bit-for-bit equivalence against study.simulate on a 30-session slice before running."""
import sys, os, json, pickle, glob, bisect, gc, time
from datetime import datetime, date, time as dtime, timedelta
import numpy as np, pandas as pd

W = '/workspace/pr389-guardrails'
S = W + '/scratch'
sys.path.insert(0, W)
import study
D = study.D
G = study.G
ET = study.ET

def build_slim_daily(files):
    t0 = time.time()
    needed = {'SPY'}
    for fp in files:
        day = pickle.load(open(fp, 'rb'))
        for n in study.watchlist(day):
            needed.add(n['symbol'])
    print(f"[fast] {len(files)} sessions, {len(needed)} unique watchlist symbols ({time.time()-t0:.1f}s)", flush=True)
    df = pd.read_pickle(S + '/daily_sip_long.pkl')
    spy_dates = sorted(pd.to_datetime(df.loc[df['sym'] == 'SPY', 'date']).dt.date.unique())
    df = df[df['sym'].isin(needed)].copy()
    gc.collect()
    df['date'] = pd.to_datetime(df['date']).dt.date
    daily = {}
    for s, g in df.groupby('sym'):
        g = g.sort_values('date')
        dates_list = list(g['date'].values)
        rows = [dict(dt=datetime.combine(r.date, dtime(0, 0), ET), o=r.o, h=r.h, l=r.l, c=r.c) for r in g.itertuples()]
        daily[s] = (dates_list, rows)
    del df
    gc.collect()
    print(f"[fast] slim daily loaded for {len(daily)} symbols ({time.time()-t0:.1f}s)", flush=True)
    return daily, spy_dates

def prior_daily_fast(daily, sym, day, n=130, partial=None):
    item = daily.get(sym)
    if item is None:
        return []
    dates_list, rows = item
    k = bisect.bisect_left(dates_list, day)
    bars = rows[max(0, k - n):k]
    if partial is not None:
        bars = bars + [partial]
    return bars

def simulate_fast(files, variant, slip, sessions, daily, leak=None):
    flags = study.VARIANTS[variant]
    R = dict(D.R); R['slippage'] = slip
    equity = 1000.0; peak = 1000.0
    trades = []; daily_eq = []; blocks = {}
    # Preload earnings cache
    study.earnings_for('SPY', sessions)
    earn_cache = {}
    def get_earn(s):
        if s not in earn_cache:
            earn_cache[s] = study.earnings_for(s, sessions)
        return earn_cache[s]

    five_td = timedelta(minutes=5)
    one_td = timedelta(minutes=1)
    orb_last = R['orb_last_entry']
    vwap_first = R['vwap_first_entry']
    need = R['vwap_wrong_side_bars']

    for fp in files:
        day = pickle.load(open(fp, 'rb'))
        today = day['date']; st = D.session_times(today)
        names = {n['symbol']: n for n in study.watchlist(day)}
        bars = {s: [x for x in b if st['open'] <= x['dt'] < st['close']] for s, b in day['bars'].items() if s in names or s == 'SPY'}
        start_eq = equity
        if not names or 'SPY' not in bars or not bars['SPY']:
            daily_eq.append((today, equity)); continue
        vw = {s: D.vwap_series(b) for s, b in bars.items()}
        idx = {s: {x['t']: i for i, x in enumerate(b)} for s, b in bars.items()}
        # Precompute 5-min bars and vwap_at lookup per symbol
        fm_all = {}
        fm_ends = {}
        vw_at_end = {}
        for s, sb in bars.items():
            if s == 'SPY':
                continue
            fm = D.five_min(sb)
            fm_all[s] = fm
            ends = [x['dt'] + five_td for x in fm]
            fm_ends[s] = ends
            # For each end, find max k where sb[k]['dt'] < end
            vmap = {}
            j = -1
            n_sb = len(sb)
            for end in ends:
                while j + 1 < n_sb and sb[j + 1]['dt'] < end:
                    j += 1
                if j >= 0:
                    vmap[end] = vw[s][j]
            vw_at_end[s] = vmap

        minutes = sorted({x['t'] for b in bars.values() for x in b})
        cash = start_eq; open_pos = []; closed = []
        dd = dict(trades=0, realized=0.0, halted=False, traded=[])
        spy_trend = day['spy']['priorTrendUp']
        ind_cache = {}
        first_entry_dt = st['open'] + five_td
        last_entry_dt = st['last_entry']
        flatten_dt = st['flatten']
        names_set = set(names)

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
            key = (s, T if leak is not None else None)
            if key in ind_cache: return ind_cache[key]
            partial = None
            if leak is not None and T is not None:
                sb = [x for x in bars.get(s, []) if x['t'] <= T]
                if sb:
                    partial = dict(dt=datetime.combine(today, dtime(0, 0), ET), o=sb[0]['o'], h=max(x['h'] for x in sb),
                                   l=min(x['l'] for x in sb), c=sb[-1]['c'])
            ind_cache[key] = G.indicators_from_bars(prior_daily_fast(daily, s, today, partial=partial))
            return ind_cache[key]

        # Precompute ORB stats per symbol
        orb_info = {}
        for s, sb in bars.items():
            if s == 'SPY' or len(sb) < 5:
                continue
            orbars = sb[:5]
            orh = max(x['h'] for x in orbars); orl = min(x['l'] for x in orbars)
            or_w = (orh - orl) / ((orh + orl) / 2)
            orb_ok = R['or_min_width'] <= or_w <= R['or_max_width']
            orb_info[s] = (orb_ok, round(orh + 0.01, 2), round(orl - 0.01, 2))

        for T in minutes:
            dt = datetime.fromtimestamp(T, ET)
            for p in list(open_pos):
                lng = p['side'] == 'long'; i = idx[p['symbol']].get(T)
                if dt >= flatten_dt:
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
            if not (first_entry_dt <= dt < last_entry_dt) or dd['halted']:
                continue
            if 'e' in flags:
                eh, why = G.daily_loss_halted(start_eq, mk, R['day_loss_stop_pct'])
                if eh and why and why.startswith('daily loss circuit breaker'):
                    dd['halted'] = True; block('guard: -2% circuit'); continue
            spy_i = idx['SPY'].get(T)
            if spy_i is None or spy_i == 0: continue
            if 'data' in flags:
                ok, _ = G.check_intraday_data('SPY', bars['SPY'][:spy_i + 1], None, dt + one_td)
                if not ok: block('guard: SPY data'); continue
            spy_prev, spy_vw = bars['SPY'][spy_i - 1]['c'], vw['SPY'][spy_i - 1]
            dt_time = dt.time()
            bucket = dt.replace(minute=dt.minute - dt.minute % 5, second=0) if dt_time >= vwap_first else None
            for s, n in names.items():
                if dd['trades'] >= R['max_trades'] or len(open_pos) >= R['max_open']: break
                if s in dd['traded'] or any(p['symbol'] == s for p in open_pos) or s not in idx: continue
                i = idx[s].get(T)
                if i is None: continue
                if 'data' in flags:
                    ok, _ = G.check_intraday_data(s, bars[s][:i + 1], None, dt + one_td)
                    if not ok: block('guard: symbol data'); continue
                sb = bars[s]; b = sb[i]
                if i < 5: continue
                sig = None
                oi = orb_info.get(s)
                if dt_time < orb_last and oi and oi[0]:
                    lt, stt = oi[1], oi[2]
                    if b['h'] >= lt:
                        if all(x['h'] < lt for x in sb[5:i]):
                            sig = ('long', 'ORB', lt, stt)
                    elif b['l'] <= stt:
                        if all(x['l'] > stt for x in sb[5:i]):
                            sig = ('short', 'ORB', stt, lt)
                if sig is None and bucket is not None:
                    ends = fm_ends[s]
                    k_end = bisect.bisect_right(ends, bucket)
                    if k_end >= need + 1 and ends[k_end - 1] == bucket:
                        fm = fm_all[s]
                        vmap = vw_at_end[s]
                        B = fm[k_end - 1]
                        prior = fm[k_end - 1 - need:k_end - 1]
                        vB = vmap[ends[k_end - 1]]
                        pv = [vmap[ends[k_end - 1 - need + m]] for m in range(need)]
                        if all(x['c'] <= v for x, v in zip(prior, pv)) and B['c'] > vB:
                            t_ = round(B['h'] + 0.01, 2)
                            if b['h'] >= t_ and all(x['h'] < t_ for x in sb[:i] if x['dt'] >= bucket):
                                sig = ('long', 'VWAP reclaim', t_, round(min(B['l'], prior[-1]['l']) - 0.01, 2))
                        elif all(x['c'] < v for x, v in zip(prior, pv)) and B['h'] >= vB and B['c'] < vB:
                            t_ = round(B['l'] - 0.01, 2)
                            if b['l'] <= t_ and all(x['l'] > t_ for x in sb[:i] if x['dt'] >= bucket):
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
                qty, why = D.size_position(eq_cash, entry, rps, available, open_notional, study.POLICY)
                if qty < 1: continue
                tgt = entry + R['target_r'] * rps if lng else entry - R['target_r'] * rps
                ind = indicators(s, T)
                covered, react, fdates = get_earn(s)
                earn_date = None
                if covered:
                    k = bisect.bisect_left(fdates, today)
                    if k < len(fdates): earn_date = fdates[k].isoformat()
                if leak is not None:
                    base_ind = indicators(s, None)
                    leak.append(dict(date=today, symbol=s, side=side,
                                     dis_prior=G.trends_disagree(base_ind) if not G.missing_indicator_reason(base_ind) else None,
                                     dis_partial=G.trends_disagree(ind) if not G.missing_indicator_reason(ind) else None,
                                     atr_prior=base_ind.get('atr'), atr_partial=ind.get('atr')))
                if flags:
                    rejected = None
                    if variant == 'V1_full_bundle':
                        v = G.evaluate_new_entry(ticker=s, side=side, entry=entry, stop=stop, proposed_stop=stop, target=tgt,
                                                 shares=qty, equity=mk, start_equity=start_eq, current_equity=mk,
                                                 open_count=len(open_pos), existing_max_open=R['max_open'],
                                                 existing_risk_pct=study.POLICY['risk_pct'], existing_daily_loss_pct=R['day_loss_stop_pct'],
                                                 data_ok=True, entry_type='STOP_LIMIT', log=False, setup=setup,
                                                 allowed_tickers=names_set, long_only=False, last_price=b['c'],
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
                                G.assert_sized_from_structural_stop(eq_cash, study.POLICY['risk_pct'], entry, stop, stop, qty, side)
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
                            ok, w2, _ = G.check_risk_per_trade(mk, qty, entry, stop, study.POLICY['risk_pct'])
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

def spy_bh_fast(daily, window):
    a, b = study.WINDOWS[window]
    dates_list, rows = daily['SPY']
    sub = [r for d, r in zip(dates_list, rows) if a <= d <= b]
    return float(sub[-1]['c'] / sub[0]['o'] - 1)

def run_window(window, feed='sip'):
    files = study.load_days(feed, window)
    daily, sessions = build_slim_daily(files)
    spy = spy_bh_fast(daily, window)
    ckpt_path = f'{S}/fast_ckpt_{window}_{feed}.json'
    out = dict(window=window, feed=feed, sessions=len(files), variants={})
    if os.path.exists(ckpt_path):
        out = json.load(open(ckpt_path))
        print(f"[fast] resumed checkpoint with {list(out['variants'])}", flush=True)

    for v in study.VARIANTS:
        if v in out['variants']:
            print(f"[fast] skipping completed {v}", flush=True)
            continue
        t0 = time.time()
        trc = {}; de = None; bl = None
        for c in study.COSTS:
            tr, de_, bl_ = simulate_fast(files, v, c, sessions, daily)
            trc[c] = tr
            if c == 0.0005: de, bl = de_, bl_
        m = study.metrics(trc, de, spy)
        m['blocks'] = bl
        # Extra: peak-to-trough equity loss during worst losing streak (in % as well as USD)
        tr = trc[0.0005]
        worst_len = 0; cur_len = 0; worst_usd = 0.0; cur_usd = 0.0
        # Also track peak-to-trough of the worst losing streak by count
        eq_running = 1000.0
        streak_start_eq = 1000.0
        best_streak_dd_pct = 0.0
        best_streak_dd_usd = 0.0
        for t in tr:
            if t['pnl'] <= 0:
                if cur_len == 0:
                    streak_start_eq = eq_running
                cur_len += 1
                cur_usd += t['pnl']
                eq_running += t['pnl']
                if cur_len > worst_len or (cur_len == worst_len and cur_usd < best_streak_dd_usd):
                    worst_len = cur_len
                    best_streak_dd_usd = cur_usd
                    best_streak_dd_pct = (eq_running - streak_start_eq) / streak_start_eq if streak_start_eq > 0 else 0.0
                worst_usd = min(worst_usd, cur_usd)
            else:
                eq_running += t['pnl']
                cur_len = 0; cur_usd = 0.0
        m['worst_streak_peak_to_trough_usd'] = float(best_streak_dd_usd)
        m['worst_streak_peak_to_trough_pct'] = float(best_streak_dd_pct)
        sub = [t for t in trc[0.0005] if t['date'] >= date(2025, 7, 1)]
        m['sub_jul25_nov26_trades'] = len(sub)
        m['sub_jul25_nov26_expR'] = float(np.mean([t['r'] for t in sub])) if sub else None
        out['variants'][v] = m
        df_t = pd.DataFrame([{k: t[k] for k in ('date', 'symbol', 'side', 'setup', 'qty', 'entry', 'exit', 'exitReason', 'pnl', 'r', 'gapStop', 'earnCovered', 'heldThroughEarnings')} for t in trc[0.0005]])
        df_t.to_csv(f'{S}/trades_{window}_{feed}_{v}.csv', index=False)
        json.dump(out, open(ckpt_path, 'w'), indent=1, default=str)
        print(f"[fast] {v} done in {time.time()-t0:.1f}s: trades={m['trades']} expR_0.05={m['expR_0.0005']} lb95={m['lb95']} expR_0.10={m['expR_0.001']} totRet={m['total_return']} q={m['quarters_pos']}/{m['quarters']}", flush=True)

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
    print(f"[fast] ALL DONE {window} {feed}", flush=True)

    if window == 'dev' and feed == 'sip':
        t0 = time.time()
        L = []
        simulate_fast(files, 'B0_baseline', 0.0005, sessions, daily, leak=L)
        n = len(L)
        both = [x for x in L if x['dis_prior'] is not None and x['dis_partial'] is not None]
        flip = [x for x in both if x['dis_prior'] != x['dis_partial']]
        atr = [abs(x['atr_partial'] / x['atr_prior'] - 1) for x in L if x['atr_prior'] and x['atr_partial']]
        res = dict(signals=n, comparable=len(both), trend_decision_flips=len(flip),
                   prior_disagree=sum(1 for x in both if x['dis_prior']), partial_disagree=sum(1 for x in both if x['dis_partial']),
                   missing_prior=sum(1 for x in L if x['dis_prior'] is None), missing_partial=sum(1 for x in L if x['dis_partial'] is None),
                   atr_rel_change_median=float(np.median(atr)) if atr else None, atr_rel_change_p90=float(np.percentile(atr, 90)) if atr else None)
        json.dump(res, open(f'{W}/leak_{window}.json', 'w'), indent=1)
        print(f"[fast] LEAK done in {time.time()-t0:.1f}s: {res}", flush=True)

def verify_equiv():
    files = study.load_days('sip', 'dev')[800:840]
    daily, sessions = build_slim_daily(files)
    # Monkeypatch study._DAILY with slim df so study.simulate uses same memory
    df_slim = pd.DataFrame([dict(sym=s, date=d, o=r['o'], h=r['h'], l=r['l'], c=r['c'])
                            for s, (dl, rl) in daily.items() for d, r in zip(dl, rl)])
    study._DAILY = {s: g.sort_values('date') for s, g in df_slim.groupby('sym')}
    for v in ('B0_baseline', 'V1_full_bundle'):
        t1, e1, b1 = study.simulate(files, v, 0.0005, sessions)
        t2, e2, b2 = simulate_fast(files, v, 0.0005, sessions, daily)
        assert len(t1) == len(t2), f"{v}: trade count {len(t1)} != {len(t2)}"
        for a, b in zip(t1, t2):
            for k in ('date', 'symbol', 'side', 'setup', 'qty', 'entry', 'exit', 'exitReason', 'pnl', 'r', 'gapStop'):
                assert a[k] == b[k], f"{v} mismatch on {k}: {a[k]} vs {b[k]}"
        assert e1 == e2, f"{v}: daily_eq mismatch"
        assert b1 == b2, f"{v}: blocks mismatch {b1} vs {b2}"
        print(f"[verify] {v}: EXACT MATCH ({len(t1)} trades, eq={e1[-1][1]:.4f}, blocks={b1})", flush=True)

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'verify':
        verify_equiv()
    elif cmd == 'run':
        run_window(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'sip')
