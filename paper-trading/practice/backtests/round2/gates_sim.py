"""GATES STUDY COPY of study1-sip/sim.py (v1.1 engine port). Defaults are byte-for-byte the baseline; only the optional var keys listed in
PREREGISTRATION-gates-a-2026-12-12.md change anything (min_rvol, max_stop_pct, max_trades, max_open, day_loss_stop_pct, or_widths,
regime_level, blackout_mode). Paper only.
Original docstring: Step 3: replay rules v1.1 over archived IEX 1-minute bars, one session at a time.
Faithful port of stocks/day-trade/engine/scripts/intraday_step.py (entry/exit loop, limits, regime, fill model)
and premarket_plan.py (top 8 by |gap| x min(RVOL,10)). Helpers vwap_series, five_min, in_blackout, is_leveraged and
the rule constants R come from the engine's own dtlib.py. Variants change only what is named in PREREGISTRATION.md.
Paper only. Not advice."""
import sys, os, math, pickle
sys.path.insert(0, '/workspace/dt-backtest/engine_ref')
import dtlib as D
from datetime import datetime, date, time as dtime, timedelta

HIST_EARLY = {'2024-07-03', '2024-11-29', '2024-12-24', '2025-07-03', '2025-11-28', '2025-12-24', '2026-11-27'}
D.EARLY_CLOSES = set(D.EARLY_CLOSES) | HIST_EARLY
FOMC = ['2024-06-12', '2024-07-31', '2024-09-18', '2024-11-07', '2024-12-18', '2025-01-29', '2025-03-19', '2025-05-07',
        '2025-06-18', '2025-07-30', '2025-09-17', '2025-10-29', '2025-12-10', '2026-01-28', '2026-03-18', '2026-04-29',
        '2026-06-17', '2026-07-29', '2026-09-16', '2026-10-28']
for f in FOMC:
    D.EXTRA_BLACKOUTS.setdefault(f, [(dtime(13, 58), dtime(14, 2))])

VARIANTS = {
    'V0_baseline_v1.1': {},
    'V1_orb_first_candle_no_cap': {'orb_first_candle': True, 'orb_no_target': True},
    'V2_min_stop_0.8pct': {'min_stop_pct': 0.008},
    'V3_no_vwap_rejection_short': {'no_vwap_reject': True},
    'V4_risk_1pct': {'risk_pct': 0.01},
    'V5_combo_V1_V2_V3': {'orb_first_candle': True, 'orb_no_target': True, 'min_stop_pct': 0.008, 'no_vwap_reject': True},
}

def watchlist(day, min_cov, min_rvol=None):
    min_rvol = D.R['min_rvol'] if min_rvol is None else min_rvol
    # RVOL = first 5-min IEX bar volume vs the prior 9 sessions' first 5-min IEX bars (IEX/IEX ratio).
    # The engine also takes premarket RVOL (max of the two), but IEX premarket volume is near zero
    # (e.g. MOD on a +23.7% gap day: 100 IEX shares before 9:30), so premarket RVOL is dropped as unmeasurable.
    rows = [dict(r, rvol=r['orRvol']) for r in day['candidates']
            if r['coverage'] >= min_cov and r.get('orRvol') is not None and r['orRvol'] >= min_rvol]
    rows.sort(key=lambda r: abs(r['gapPct']) * min(r['rvol'] or 1, 10), reverse=True)
    return rows[:D.R['max_watch']]

def run_day(day, var, slippage, base_equity=1000.0, min_cov=0.85):
    R = dict(D.R); R['slippage'] = slippage
    if 'risk_pct' in var: R['risk_pct'] = var['risk_pct']
    for k in ('max_stop_pct', 'max_trades', 'max_open', 'day_loss_stop_pct'):
        if k in var: R[k] = var[k]
    if 'or_widths' in var: R['or_min_width'], R['or_max_width'] = var['or_widths']
    reg = var.get('regime_level', 0); bmode = var.get('blackout_mode', 'live')
    today = day['date']; st = D.session_times(today)
    names = {n['symbol']: n for n in watchlist(day, min_cov, var.get('min_rvol'))}
    bars = {s: b for s, b in day['bars'].items() if s in names or s == 'SPY'}
    if 'SPY' not in bars or not names:
        return [], {}
    vw = {s: D.vwap_series(b) for s, b in bars.items()}
    idx = {s: {x['t']: i for i, x in enumerate(b)} for s, b in bars.items()}
    minutes = sorted({x['t'] for b in bars.values() for x in b})
    cash = base_equity; open_pos = []; closed = []; blocked = {}
    dd = dict(trades=0, realized=0.0, halted=False, traded=[])
    spy_trend = day['spy']['priorTrendUp']
    # SPY persistence below its own session VWAP (VWAP-rejection study): minutes of the unbroken run of 1-min closes
    # below the running VWAP that ends at each SPY bar (time span first..last bar, inclusive). Used only by var['spy_below_min'].
    spy_run = []
    for k, x in enumerate(bars['SPY']):
        if x['c'] < vw['SPY'][k]:
            spy_run.append(spy_run[-1] if (k and spy_run[-1] is not None) else x['t'])
        else:
            spy_run.append(None)
    or_end = st['open'] + timedelta(minutes=R['or_minutes'])

    def close_pos(p, px, dt, reason):
        nonlocal cash
        sign = 1 if p['side'] == 'long' else -1
        pnl = sign * (px - p['entry']) * p['qty']; r = sign * (px - p['entry']) / p['rps']
        closed.append(dict(p, exit=px, exitDt=dt, exitReason=reason, pnl=pnl, r=r, date=today))
        open_pos.remove(p); cash += pnl; dd['realized'] += pnl
        if not dd['halted'] and dd['realized'] <= R['day_loss_stop_pct'] * base_equity:
            dd['halted'] = True
    seen = set()
    def block(s, setup, why):
        if (s, setup, why) in seen: return
        seen.add((s, setup, why)); blocked[why] = blocked.get(why, 0) + 1

    for T in minutes:
        dt = datetime.fromtimestamp(T, D.ET)
        for p in list(open_pos):
            lng = p['side'] == 'long'; i = idx[p['symbol']].get(T)
            if dt >= st['flatten']:
                prior = [x for x in bars[p['symbol']] if x['t'] <= T]
                if not prior: continue
                ref = prior[-1]['o'] if prior[-1]['t'] == T else prior[-1]['c']
                close_pos(p, ref * (1 - slippage if lng else 1 + slippage), dt, 'flatten'); continue
            if i is None: continue
            b = bars[p['symbol']][i]
            if (b['l'] <= p['stop']) if lng else (b['h'] >= p['stop']):
                base = min(b['o'], p['stop']) if lng else max(b['o'], p['stop'])
                close_pos(p, base * (1 - slippage if lng else 1 + slippage), dt, 'breakeven stop' if p['beMoved'] else 'stop'); continue
            if T == p['entryTs']: continue
            if p['target'] is not None and ((b['h'] >= p['target']) if lng else (b['l'] <= p['target'])):
                close_pos(p, max(b['o'], p['target']) if lng else min(b['o'], p['target']), dt, 'target 2R'); continue
            one_r = p['entry'] + p['rps'] if lng else p['entry'] - p['rps']
            if not p['beMoved'] and ((b['h'] >= one_r) if lng else (b['l'] <= one_r)):
                p['beMoved'] = True; p['stop'] = p['entry']
        if not (st['open'] + timedelta(minutes=5) <= dt < st['last_entry']) or dd['halted']:
            continue
        spy_i = idx['SPY'].get(T)
        if spy_i is None or spy_i == 0: continue
        spy_prev, spy_vw = bars['SPY'][spy_i - 1]['c'], vw['SPY'][spy_i - 1]
        for s, n in names.items():
            if dd['trades'] >= R['max_trades'] or len(open_pos) >= R['max_open']: break
            if s in dd['traded'] or any(p['symbol'] == s for p in open_pos) or s not in idx: continue
            i = idx[s].get(T)
            if i is None: continue
            sb = bars[s]; b = sb[i]
            orbars = [x for x in sb if x['dt'] < or_end]
            if not orbars or i < len(orbars): continue   # time-based OR (engine: first 5 one-minute bars)
            sig = None
            orh = max(x['h'] for x in orbars); orl = min(x['l'] for x in orbars)
            or_w = (orh - orl) / ((orh + orl) / 2)
            orb_ok = R['or_min_width'] <= or_w <= R['or_max_width']
            if dt.time() < R['orb_last_entry'] and not orb_ok:
                block(s, 'ORB', 'skipped: OR width')
            if dt.time() < R['orb_last_entry'] and orb_ok:
                lt, stt = round(orh + 0.01, 2), round(orl - 0.01, 2)
                after = sb[len(orbars):i]
                fresh_l = all(x['h'] < lt for x in after); fresh_s = all(x['l'] > stt for x in after)
                dirn = None
                if var.get('orb_first_candle'):
                    co, cc = orbars[0]['o'], orbars[-1]['c']
                    dirn = 'long' if cc > co else ('short' if cc < co else 'none')
                if b['h'] >= lt and fresh_l and dirn in (None, 'long'):
                    sig = ('long', 'ORB', lt, stt)
                elif b['l'] <= stt and fresh_s and dirn in (None, 'short'):
                    sig = ('short', 'ORB', stt, lt)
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
                        if b['l'] <= t_ and all(x['l'] > t_ for x in earlier) and not var.get('no_vwap_reject'):
                            sig = ('short', 'VWAP rejection', t_, round(B['h'] + 0.01, 2))
            if sig is None: continue
            side, setup, trig, stop = sig
            def in_blk(x):
                if bmode == 'none': return False
                if bmode == 'live': return D.in_blackout(x)
                t = x.time(); wins = list(D.R['blackouts']) + D.EXTRA_BLACKOUTS.get(x.date().isoformat(), [])   # 'shrink1': 1 minute off each end
                return any((datetime.combine(x.date(), a) + timedelta(minutes=1)).time() <= t <= (datetime.combine(x.date(), b) - timedelta(minutes=1)).time() for a, b in wins)
            if in_blk(dt): block(s, setup, 'blackout'); continue
            if side == 'long':
                if not spy_trend and reg < 2: block(s, setup, 'longs: SPY prior trend down'); continue
                if not spy_prev > spy_vw and reg < 1: block(s, setup, 'longs: SPY below VWAP'); continue
            else:
                low_today = min(x['l'] for x in sb[:i + 1])
                if spy_prev >= spy_vw and reg < 1: block(s, setup, 'shorts: SPY above VWAP'); continue
                if trig < R['short_min_price'] and reg < 3: block(s, setup, 'shorts: under $10'); continue
                if (n.get('rule201PrevDay') or low_today <= 0.9 * n['prevClose']) and reg < 3: block(s, setup, 'shorts: Rule 201'); continue
                if not sb[i - 1]['c'] < vw[s][i - 1] and reg < 3: block(s, setup, 'shorts: not below own VWAP'); continue
                if setup == 'VWAP rejection' and var.get('spy_below_min'):
                    st0 = spy_run[spy_i - 1]
                    if st0 is None or (bars['SPY'][spy_i - 1]['t'] - st0) / 60 + 1 < var['spy_below_min']:
                        block(s, setup, 'VWAP rejection: SPY below VWAP < %d min' % var['spy_below_min']); continue
            lng = side == 'long'
            base = max(trig, b['o']) if lng else min(trig, b['o'])
            entry = base * (1 + slippage if lng else 1 - slippage)
            rps = (entry - stop) if lng else (stop - entry)
            if rps <= 0: block(s, setup, 'gap through stop'); continue
            if rps / entry > R['max_stop_pct']: block(s, setup, 'skipped: too wide'); continue
            if var.get('min_stop_pct') and rps / entry < var['min_stop_pct']: block(s, setup, 'V2: stop under min width'); continue
            bp_avail = cash * R['bp_multiple'] - sum(p['qty'] * p['entry'] for p in open_pos)
            qty = math.floor(min(cash * R['risk_pct'] / rps, bp_avail / entry))
            if qty < 1: block(s, setup, 'skipped: size rounds to 0 shares'); continue
            tgt = None if (setup == 'ORB' and var.get('orb_no_target')) else (entry + R['target_r'] * rps if lng else entry - R['target_r'] * rps)
            open_pos.append(dict(symbol=s, side=side, setup=setup, qty=qty, trigger=trig, entry=entry, stop=stop, plannedStop=stop,
                                 target=tgt, rps=rps, stopPct=rps / entry, riskUsd=qty * rps, notional=qty * entry, entryTs=T, entryDt=dt,
                                 beMoved=False, gapPct=n['gapPct'], rvol=n['rvol'], coverage=n['coverage'], spyVsVwap=spy_prev - spy_vw))
            dd['trades'] += 1; dd['traded'].append(s)
    # safety: anything still open at the end of data is flattened at the last bar (data gap); flagged
    for p in list(open_pos):
        lb = bars[p['symbol']][-1]; lng = p['side'] == 'long'
        close_pos(p, lb['c'] * (1 - slippage if lng else 1 + slippage), lb['dt'], 'end of data')
    return closed, blocked
