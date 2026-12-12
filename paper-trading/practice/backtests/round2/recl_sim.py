"""Shadow-log 5-minute VWAP-reclaim study: trade generator (pre-registered in PREREGISTRATION-vwap-reclaim-shadow-2026-12-12.md).
Replicates shadow_log.py _vwap_reclaim / _settle_reclaim / _walk on 5-minute bars built from the cached 1-minute bars. Paper only, not advice.
Usage: recl_sim.py <iex|sip> <dev|test>. Test refuses to run twice (marker). 3 workers."""
import sys, os, glob, pickle
sys.path.insert(0, '/workspace/dt-backtest/engine_ref'); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'study1-sip'))
import pandas as pd, dtlib as D
import sim as S          # Study 1 harness: baseline V0 and the coverage/watchlist conventions
from datetime import date, timedelta
from concurrent.futures import ProcessPoolExecutor
DATA = {'iex': '/workspace/dt-backtest/data/days', 'sip': '/workspace/dt-backtest/data/days_sip'}
OUT = os.environ.get('RC_OUT', '/workspace/s3-work/results')
WINDOWS = {'dev': (date(2024, 6, 1), date(2025, 6, 30)), 'test': (date(2025, 7, 1), date(2026, 11, 30))}
SLIPS = (0.0005, 0.0010); MIN_COV = 0.85
EXITS = ('shadow', 'live', 't15'); STARTS = (0, 600, 630)     # exit rule; earliest signal-bar start (minutes ET)

def universe(day):
    return [r['symbol'] for r in day['candidates'] if r['coverage'] >= MIN_COV and r['symbol'] != 'SPY' and r['symbol'] in day['bars']]

def signals(bars5):
    vw = D.vwap_series(bars5); found = []; sides = set()
    for i, b in enumerate(bars5):
        lv = vw[i]
        if 'long' not in sides and b['l'] < lv and b['c'] > lv and i > 0: found.append(('long', i, b['c'], b['l'])); sides.add('long')
        if 'short' not in sides and b['h'] > lv and b['c'] < lv and i > 0: found.append(('short', i, b['c'], b['h'])); sides.add('short')
        if len(sides) == 2: break
    return found

def settle(side, entry, stop, bars, i, mode, flat_dt, slip):
    lng = side == 'long'; sg = 1 if lng else -1
    rps = (entry - stop) if lng else (stop - entry)
    if rps <= 0: return None
    tgt = None if mode == 'shadow' else entry + sg * (2.0 if mode == 'live' else 1.5) * rps
    be = False; cur = stop
    if i + 1 >= len(bars): return sg * (bars[i]['c'] * (1 - slip if lng else 1 + slip) - entry) / rps
    for b in bars[i + 1:]:
        if mode != 'shadow' and b['dt'] >= flat_dt:
            return sg * (b['o'] * (1 - slip if lng else 1 + slip) - entry) / rps
        if (b['l'] <= cur) if lng else (b['h'] >= cur):
            base = min(b['o'], cur) if lng else max(b['o'], cur)
            return sg * (base * (1 - slip if lng else 1 + slip) - entry) / rps
        if tgt is not None and ((b['h'] >= tgt) if lng else (b['l'] <= tgt)):
            px = max(b['o'], tgt) if lng else min(b['o'], tgt)
            return sg * (px - entry) / rps          # target fills at the target, no slippage, as the live engine
        if tgt is not None and not be:
            one = entry + sg * rps
            if (b['h'] >= one) if lng else (b['l'] <= one): be = True; cur = entry
    lb = bars[-1]
    return sg * (lb['c'] * (1 - slip if lng else 1 + slip) - entry) / rps

def reclaim_rows(day):
    st = D.session_times(day['date']); out = []
    for s in universe(day):
        b5 = D.five_min(day['bars'][s])
        if len(b5) < 2: continue
        for side, i, raw, stop in signals(b5):
            start = b5[i]['dt'].hour * 60 + b5[i]['dt'].minute
            for ex in EXITS:
                for slip in SLIPS:
                    entry = raw * (1 + slip if side == 'long' else 1 - slip)
                    r = settle(side, entry, stop, b5, i, ex, st['flatten'], slip)
                    if r is None: continue
                    out.append(dict(symbol=s, side=side, date=str(day['date']), start=start, exit=ex, cost=slip, r=round(r, 4)))
    return out

def one(args):
    f = args; day = pickle.load(open(f, 'rb')); rows = reclaim_rows(day); base = []
    for c in SLIPS:
        tr, _ = S.run_day(day, {}, c, min_cov=MIN_COV)
        for t in tr: base.append(dict(symbol=t['symbol'], side=t['side'], date=str(t['date']), start=0, exit='base', cost=c, r=round(t['r'], 4)))
    return str(day['date']), rows + base

if __name__ == '__main__':
    src, win = sys.argv[1], sys.argv[2]; a, b = WINDOWS[win]
    if win == 'test':
        mk = f'{OUT}/.test_ran_reclaim_{src}'
        assert not os.path.exists(mk), 'test already run'; open(mk, 'w').write('ran')
    files = sorted(f for f in glob.glob(DATA[src] + '/*.pkl') if a <= date.fromisoformat(os.path.basename(f)[:10]) <= b)
    rows, sess = [], []
    with ProcessPoolExecutor(3) as ex:
        for d, o in ex.map(one, files, chunksize=4): sess.append(d); rows += o
    pd.DataFrame(rows).to_csv(f'{OUT}/trades_reclaim_{src}_{win}.csv', index=False)
    pd.Series(sess).to_csv(f'{OUT}/sessions_reclaim_{src}_{win}.csv', index=False, header=['date'])
    print(src, win, 'sessions', len(sess), 'rows', len(rows))
