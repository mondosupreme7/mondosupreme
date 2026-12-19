"""ORB both-sides-break study simulator (paper only, not advice). Copy of catalyst-events/cat_sim.py with the
var['both'] switch added (PREREGISTRATION-orb-both-sides-2026-12-18.md). With var['both'] unset the behavior is identical.

Original docstring: Catalyst event study simulator (paper only, not advice). A copy of study1-sip/sim.py (the v1.1 engine port used by
#217/#222) with the live rules read from the engine's own dtlib.py (stocks/day-trade/engine/scripts/dtlib.py, D.R).
Changes vs sim.py, all fixed in PREREGISTRATION-catalyst-2026-12-16.md before any run:
  * one catalyst event (ticker-day) is replayed at a time, so the top-8 watchlist rank, max 3 trades/day, max 2 open and the
    -4% daily stop do not apply (book-level caps; each event is independent). Every per-trade rule is unchanged.
  * sizing uses a large fixed base, so no event is skipped by share rounding; R is per share, as in the ledger.
  * var['only'] keeps only the listed (side, setup) signals. A filtered signal does not use up the ticker (as orb_sim.py).
  * var['target_r'] overrides the 2R target (None = no target, breakeven at +1R and the 3:55 flatten kept).
Entry/exit loop, regime filter, Rule 201, own-VWAP, OR width, 2.5% stop cap, blackouts, fill model: verbatim from sim.py."""
import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.normpath(os.path.join(HERE, '../../../../stocks/day-trade/engine/scripts'))
sys.path.insert(0, ENGINE)
import dtlib as D
from datetime import datetime, time as dtime, timedelta

HIST_EARLY = {'2024-07-03', '2024-11-29', '2024-12-24', '2025-07-03', '2025-11-28', '2025-12-24', '2026-11-27'}
D.EARLY_CLOSES = set(D.EARLY_CLOSES) | HIST_EARLY
FOMC = ['2024-06-12', '2024-07-31', '2024-09-18', '2024-11-07', '2024-12-18', '2025-01-29', '2025-03-19', '2025-05-07',
        '2025-06-18', '2025-07-30', '2025-09-17', '2025-10-29', '2025-12-10', '2026-01-28', '2026-03-18', '2026-04-29',
        '2026-06-17', '2026-07-29', '2026-09-16', '2026-10-28']
for f in FOMC:
    D.EXTRA_BLACKOUTS.setdefault(f, [(dtime(13, 58), dtime(14, 2))])


def run_event(day, n, var, slippage, base_equity=1e9):
    """Replay one event n (a candidate row of the day pickle) under the live rules. Returns (closed trades, blocked)."""
    R = dict(D.R); R['slippage'] = slippage
    tr = var.get('target_r', R['target_r'])
    only = var.get('only')
    today = day['date']; st = D.session_times(today)
    s0 = n['symbol']
    names = {s0: n}
    bars = {s: b for s, b in day['bars'].items() if s == s0 or s == 'SPY'}
    if 'SPY' not in bars or s0 not in bars:
        return [], {'no bars': 1}
    vw = {s: D.vwap_series(b) for s, b in bars.items()}
    idx = {s: {x['t']: i for i, x in enumerate(b)} for s, b in bars.items()}
    minutes = sorted({x['t'] for b in bars.values() for x in b})
    cash = base_equity; open_pos = []; closed = []; blocked = {}
    dd = dict(trades=0, traded=[])
    spy_trend = day['spy']['priorTrendUp']
    or_end = st['open'] + timedelta(minutes=R['or_minutes'])
    fm_cache = {}
    both_mode = var.get('both')          # None | 'skip1' | 'close1' | 'skipfb' | 'closefb' | 'skip5'
    info = dict(first_min_both=False, first_break_both=False, first5_both=False, or_ok=False)
    sb0 = bars.get(s0, [])
    orb0 = [x for x in sb0 if x['dt'] < or_end]
    if orb0:
        orh0 = max(x['h'] for x in orb0); orl0 = min(x['l'] for x in orb0)
        lt0, st0 = round(orh0 + 0.01, 2), round(orl0 - 0.01, 2)
        w0 = (orh0 - orl0) / ((orh0 + orl0) / 2)
        info['or_ok'] = R['or_min_width'] <= w0 <= R['or_max_width']
        post = [x for x in sb0 if x['dt'] >= or_end]
        if post:
            fb0 = post[0]
            info['first_min_both'] = fb0['h'] >= lt0 and fb0['l'] <= st0
            info['first_min_close'] = 'long' if fb0['c'] > orh0 else ('short' if fb0['c'] < orl0 else None)
        brk = [x for x in post if (x['h'] >= lt0 or x['l'] <= st0) and x['dt'].time() < R['orb_last_entry']]
        if brk:
            info['first_break_both'] = brk[0]['h'] >= lt0 and brk[0]['l'] <= st0
            info['first_break_close'] = 'long' if brk[0]['c'] > orh0 else ('short' if brk[0]['c'] < orl0 else None)
            info['first_break_is_first_min'] = bool(post) and brk[0] is post[0]
        f5 = [x for x in post if x['dt'] < or_end + timedelta(minutes=5)]
        if f5:
            info['first5_both'] = max(x['h'] for x in f5) >= lt0 and min(x['l'] for x in f5) <= st0
    five_done = or_end + timedelta(minutes=5)

    def close_pos(p, px, dt, reason):
        nonlocal cash
        sign = 1 if p['side'] == 'long' else -1
        pnl = sign * (px - p['entry']) * p['qty']; r = sign * (px - p['entry']) / p['rps']
        closed.append(dict(p, exit=px, exitDt=dt, exitReason=reason, pnl=pnl, r=r, date=today))
        open_pos.remove(p); cash += pnl
    seen = set()
    def block(s, setup, why):
        if (s, setup, why) in seen: return
        seen.add((s, setup, why)); blocked[why] = blocked.get(why, 0) + 1

    def apply_both(sig, b, dt, lt, stt, orh, orl):
        """Both-sides rules. Uses only bars up to and including the signal bar (V5 waits for the 9:40 completion)."""
        side = sig[0]
        if both_mode in ('skip1', 'close1'):
            if not info['first_min_both']: return sig
            if both_mode == 'skip1': return None
            ch = info.get('first_min_close')
        elif both_mode in ('skipfb', 'closefb'):
            if not info['first_break_both']: return sig
            if both_mode == 'skipfb': return None
            ch = info.get('first_break_close')
        elif both_mode == 'skip5':
            if info['first5_both'] and dt >= five_done: return None
            return sig
        else:
            return sig
        if ch is None: return None                      # close-side bar closed back inside the OR: skip ORB
        if ch == side: return sig
        return (ch, 'ORB', lt, stt) if ch == 'long' else (ch, 'ORB', stt, lt)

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
                close_pos(p, max(b['o'], p['target']) if lng else min(b['o'], p['target']), dt, 'target'); continue
            one_r = p['entry'] + p['rps'] if lng else p['entry'] - p['rps']
            if not p['beMoved'] and ((b['h'] >= one_r) if lng else (b['l'] <= one_r)):
                p['beMoved'] = True; p['stop'] = p['entry']
        if not open_pos and dd['trades'] >= 1:
            break   # single-event replay: the ticker is done after its one trade
        if not (st['open'] + timedelta(minutes=5) <= dt < st['last_entry']):
            continue
        spy_i = idx['SPY'].get(T)
        if spy_i is None or spy_i == 0: continue
        spy_prev, spy_vw = bars['SPY'][spy_i - 1]['c'], vw['SPY'][spy_i - 1]
        for s, n_ in names.items():
            if s in dd['traded'] or any(p['symbol'] == s for p in open_pos) or s not in idx: continue
            i = idx[s].get(T)
            if i is None: continue
            sb = bars[s]; b = sb[i]
            orbars = [x for x in sb if x['dt'] < or_end]
            if not orbars or i < len(orbars): continue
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
                if b['h'] >= lt and fresh_l:
                    sig = ('long', 'ORB', lt, stt)
                elif b['l'] <= stt and fresh_s:
                    sig = ('short', 'ORB', stt, lt)
                if sig is not None and both_mode:
                    sig = apply_both(sig, b, dt, lt, stt, orh, orl)
            if sig is None and dt.time() >= R['vwap_first_entry']:
                bucket = dt.replace(minute=dt.minute - dt.minute % 5, second=0)
                if i not in fm_cache: fm_cache[i] = D.five_min(sb[:i])
                fm = fm_cache[i]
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
            if only is not None and (side, setup) not in only: continue
            if D.in_blackout(dt): block(s, setup, 'blackout'); continue
            if side == 'long':
                if not spy_trend: block(s, setup, 'longs: SPY prior trend down'); continue
                if not spy_prev > spy_vw: block(s, setup, 'longs: SPY below VWAP'); continue
            else:
                low_today = min(x['l'] for x in sb[:i + 1])
                if spy_prev >= spy_vw: block(s, setup, 'shorts: SPY above VWAP'); continue
                if trig < R['short_min_price']: block(s, setup, 'shorts: under $10'); continue
                if n_.get('rule201PrevDay') or low_today <= 0.9 * n_['prevClose']: block(s, setup, 'shorts: Rule 201'); continue
                if not sb[i - 1]['c'] < vw[s][i - 1]: block(s, setup, 'shorts: not below own VWAP'); continue
            lng = side == 'long'
            base = max(trig, b['o']) if lng else min(trig, b['o'])
            entry = base * (1 + slippage if lng else 1 - slippage)
            rps = (entry - stop) if lng else (stop - entry)
            if rps <= 0: block(s, setup, 'gap through stop'); continue
            if rps / entry > R['max_stop_pct']: block(s, setup, 'skipped: too wide'); continue
            qty = math.floor(min(cash * R['risk_pct'] / rps, cash / entry))
            if qty < 1: block(s, setup, 'skipped: size rounds to 0 shares'); continue
            tgt = None if tr is None else (entry + tr * rps if lng else entry - tr * rps)
            open_pos.append(dict(symbol=s, side=side, setup=setup, qty=qty, trigger=trig, entry=entry, stop=stop, plannedStop=stop,
                                 target=tgt, rps=rps, stopPct=rps / entry, entryTs=T, entryDt=dt, beMoved=False,
                                 gapPct=n_['gapPct'], rvol=n_['rvol'], coverage=n_['coverage']))
            dd['trades'] += 1; dd['traded'].append(s)
    for p in list(open_pos):
        lb = bars[p['symbol']][-1]; lng = p['side'] == 'long'
        close_pos(p, lb['c'] * (1 - slippage if lng else 1 + slippage), lb['dt'], 'end of data')
    return closed, blocked, info
