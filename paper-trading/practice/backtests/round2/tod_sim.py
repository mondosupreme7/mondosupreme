"""Time-of-day study (pre-registered in PREREGISTRATION-time-of-day-2026-12-12.md): trade generator for V1-V6 and their +/-1-step neighbors.
One trade per symbol per session per (variant, param). Data only; no orders. Paper only, not advice.
Usage: tod_sim.py dev|test   -> $TOD_OUT/trades_<window>.csv   (the test window refuses to run twice)"""
import sys, os, json, math
import numpy as np, pandas as pd
from datetime import date
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tod_fetch, rh_cache
CACHE = os.environ.get('TOD_CACHE', '/workspace/tod-cache'); OUT = os.environ.get('TOD_OUT', '/workspace/tod-work')
RH_ROOT = os.environ.get('RH_CACHE', '/workspace/rh-cache')
WINDOWS = {'dev': ('2024-06-03', '2025-06-30'), 'test': ('2025-07-01', '2026-11-30')}
ETF = ('SPY', 'QQQ', 'IWM'); RH_DAILY = ('SPY',)          # Amendment 1: Robinhood daily only for SPY (see report)
EARLY = {'2024-07-03', '2024-11-29', '2024-12-24', '2025-07-03', '2025-11-28', '2025-12-24', '2026-11-27'}
SLIPS = (0.0005, 0.0010); STOP_ATR = 0.5; TOL = 2
GRID = {'V1': ('win', (15, 30, 45)), 'V2': ('win', (15, 30, 45)), 'V5': ('win', (15, 30, 45)),
        'V3': ('anchor', (870, 900, 930)), 'V4': ('k', (0.75, 1.0, 1.25)), 'V6': ('lookback', (10, 20, 40))}
CENTRE = {'V1': 30, 'V2': 30, 'V5': 30, 'V3': 900, 'V4': 1.0, 'V6': 20}

def daily_feats(sym):
    if sym in RH_DAILY and rh_cache.load_daily(sym, RH_ROOT): bars = rh_cache.load_daily(sym, RH_ROOT); src = 'robinhood'
    else: bars = json.load(open(f'{CACHE}/daily/{sym}.json')); src = 'alpaca'
    bars = sorted(bars, key=lambda x: x['d']); h = np.array([x['h'] for x in bars]); l = np.array([x['l'] for x in bars]); c = np.array([x['c'] for x in bars])
    pc = np.r_[np.nan, c[:-1]]; tr = np.maximum.reduce([h - l, np.abs(h - pc), np.abs(l - pc)])
    atr = np.full(len(c), np.nan); sma = np.full(len(c), np.nan)
    for i in range(15, len(c)): atr[i] = tr[i - 14:i].mean() / c[i - 1]
    for i in range(200, len(c)): sma[i] = c[i - 1] > c[i - 200:i].mean()
    return src, {x['d']: (atr[i], sma[i]) for i, x in enumerate(bars)}

def load_min(sym):
    z = np.load(f'{CACHE}/min/{sym}.npz')
    if len(z['t']) == 0: return {}
    t = z['t']; zo, zh, zl, zc, zv = z['o'], z['h'], z['l'], z['c'], z['v']; et = pd.to_datetime(t, unit='s', utc=True).tz_convert('America/New_York')
    dint = (et.year * 10000 + et.month * 100 + et.day).values; mod = (et.hour * 60 + et.minute).values
    cuts = np.r_[0, np.flatnonzero(np.diff(dint)) + 1, len(t)]; days = {}
    for a, b in zip(cuts[:-1], cuts[1:]):
        d = int(dint[a]); k = f'{d // 10000:04d}-{d // 100 % 100:02d}-{d % 100:02d}'
        days[k] = dict(m=mod[a:b], o=zo[a:b], h=zh[a:b], l=zl[a:b], c=zc[a:b], v=zv[a:b])
    return days

def at(D, T):
    """index of the first bar at or after minute T, within TOL minutes, else None"""
    i = int(np.searchsorted(D['m'], T))
    return i if i < len(D['m']) and D['m'][i] - T <= TOL else None

def intraday(D, side, i_in, i_out, mode, atr, slip):
    """enter at the open of bar i_in; exit at close of bar i_out ('close') or the open of bar i_out ('open'); stop 1R checked on bars i_in+1.."""
    entry = D['o'][i_in] * (1 + slip if side > 0 else 1 - slip); rps = STOP_ATR * atr * entry
    stop = entry - side * rps; last = i_out if mode == 'close' else i_out - 1
    if last > i_in:
        seg = slice(i_in + 1, last + 1)
        hit = np.flatnonzero(D['l'][seg] <= stop) if side > 0 else np.flatnonzero(D['h'][seg] >= stop)
        if len(hit):
            j = i_in + 1 + int(hit[0]); o = D['o'][j]
            px = (min(o, stop) if side > 0 else max(o, stop)) * (1 - slip if side > 0 else 1 + slip)
            return side * (px - entry) / rps, 'stop'
    raw = D['c'][i_out] if mode == 'close' else D['o'][i_out]
    px = raw * (1 - slip if side > 0 else 1 + slip)
    return side * (px - entry) / rps, 'time'

def symbol_trades(args):
    sym, a, b = args
    try: src, feats = daily_feats(sym); days = load_min(sym)
    except FileNotFoundError: return []
    keys = sorted(days); rows = []
    vol = {k: float(days[k]['v'].sum()) for k in keys}
    for n, d in enumerate(keys):
        if not (a <= d <= b) or d not in feats: continue
        atr, above = feats[d]
        if not (atr == atr and atr > 0): continue
        D = days[d]; early = d in EARLY; close_min = 780 if early else 960
        io = at(D, 570)
        if io is None: continue
        O = D['o'][io]; i_last = len(D['m']) - 1
        if D['m'][i_last] < close_min - TOL or D['m'][i_last] >= close_min: continue
        def move_to(T):
            i = at(D, T)
            return (i, D['c'][i - 1] / O - 1) if i is not None and i - 1 >= io and D['m'][i - 1] >= T - 3 else (None, None)
        def emit(v, p, side, fn):
            for s in SLIPS:
                r, why = fn(s); rows.append((v, p, sym, int(sym in ETF), d, side, s, round(r, 4), why, src))
        # V1 / V2 / V5: opening-window move, entry at 570+w, hold to the close
        for w in GRID['V1'][1]:
            i, mv = move_to(570 + w)
            if i is None or mv == 0: continue
            for v in ('V1', 'V2', 'V5'):
                side = (1 if mv > 0 else -1) * (-1 if v == 'V2' else 1)
                if v == 'V1' and mv < 0: continue
                if v == 'V5' and (mv < 0 or not above): continue
                emit(v, w, side, lambda s: intraday(D, side, i, i_last, 'close', atr, s))
        # V4: fade a 9:30-11:30 move larger than k ATR, 11:30 -> 13:30
        i, mv = move_to(690); j = at(D, 810)
        if i is not None and j is not None and j > i:
            for k in GRID['V4'][1]:
                if abs(mv) > k * atr:
                    side = -1 if mv > 0 else 1
                    emit('V4', k, side, lambda s: intraday(D, side, i, j, 'open', atr, s))
        # V3 / V6: overnight, direction from the move to the anchor, enter at the close, exit at the next open
        if not early and n + 1 < len(keys):
            d2 = keys[n + 1]; nd = (date.fromisoformat(d2) - date.fromisoformat(d)).days
            D2 = days[d2]; j2 = at(D2, 570)
            if j2 is not None and nd <= 5 and d2 in feats:
                for T in GRID['V3'][1]:
                    i, mv = move_to(T)
                    if i is None or mv == 0: continue
                    side = 1 if mv > 0 else -1
                    def ov(s, side=side):
                        entry = D['c'][i_last] * (1 + s if side > 0 else 1 - s); rps = STOP_ATR * atr * entry
                        px = D2['o'][j2] * (1 - s if side > 0 else 1 + s)
                        return side * (px - entry) / rps, 'open'
                    emit('V3', T, side, ov)
                    if T == 900:
                        for L in GRID['V6'][1]:
                            prior = keys[max(0, n - L):n]
                            if len(prior) == L and vol[d] > np.mean([vol[x] for x in prior]):
                                emit('V6', L, side, ov)
    return rows

if __name__ == '__main__':
    win = sys.argv[1]; a, b = WINDOWS[win]
    if win == 'test':
        mk = f'{OUT}/.test_ran'
        assert not os.path.exists(mk), 'test window already run'; open(mk, 'w').write('ran')
    syms = [s for s in tod_fetch.universe() if os.path.exists(f'{CACHE}/min/{s}.npz')]
    rows = []
    with ProcessPoolExecutor(3) as ex:
        for r in ex.map(symbol_trades, [(s, a, b) for s in syms], chunksize=1): rows += r
    df = pd.DataFrame(rows, columns=['variant', 'param', 'symbol', 'etf', 'date', 'side', 'slip', 'r', 'exit', 'dailySrc'])
    df.to_csv(f'{OUT}/trades_{win}.csv', index=False)
    spy = load_min('SPY'); pd.Series(sorted(k for k in spy if a <= k <= b)).to_csv(f'{OUT}/sessions_{win}.csv', index=False, header=['date'])
    print(win, len(syms), 'symbols', len(df), 'rows')
