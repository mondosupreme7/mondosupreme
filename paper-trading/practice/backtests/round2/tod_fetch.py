"""Fetch and cache the data for the time-of-day study (data only; no orders). Keys are read by alp.py and never printed.
Minute bars: Alpaca IEX 1-minute, adjustment=all, regular session only -> $TOD_CACHE/min/<SYM>.npz (t epoch s, o,h,l,c, v).
Daily bars: Alpaca SIP daily, adjustment=split -> $TOD_CACHE/daily/<SYM>.json (used for the 58 non-ETF names and the SPY cross-check).
Usage: tod_fetch.py [min|daily]"""
import sys, os, re, json
sys.path.insert(0, '/workspace/dt-backtest/scripts')
import alp
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
CACHE = os.environ.get('TOD_CACHE', '/workspace/tod-cache')
SRC = '/workspace/tod-study/stocks/day-trade/engine/scripts/premarket_plan.py'
def universe():
    core = re.findall(r'"([A-Z]+)"', re.search(r'CORE = \[(.*?)\]', open(SRC).read(), re.S).group(1))
    return ['SPY'] + [s for s in core if s != 'SPY']
def pages(sym, tf, start, end, feed, adj):
    out, tok = [], None
    while True:
        p = dict(symbols=sym, timeframe=tf, start=start, end=end, limit=10000, feed=feed, adjustment=adj)
        if tok: p['page_token'] = tok
        o = alp.get('https://data.alpaca.markets/v2/stocks/bars', p)
        out += (o.get('bars') or {}).get(sym, []); tok = o.get('next_page_token')
        if not tok: return out
def minute(sym):
    f = f'{CACHE}/min/{sym}.npz'
    if os.path.exists(f): return sym, -1
    b = pages(sym, '1Min', '2024-04-01T00:00:00Z', '2026-12-03T00:00:00Z', 'iex', 'all')
    if not b: np.savez_compressed(f, t=np.array([], 'int64')); return sym, 0
    d = pd.DataFrame(b); ts = pd.to_datetime(d['t'], utc=True); et = ts.dt.tz_convert('America/New_York')
    mod = et.dt.hour * 60 + et.dt.minute
    epoch = ((ts - pd.Timestamp('1970-01-01', tz='UTC')) // pd.Timedelta(seconds=1)).values.astype('int64')   # unit-safe epoch seconds
    assert 1.5e9 < epoch.min() < 2.0e9
    k = ((mod >= 570) & (mod < 960)).values
    np.savez_compressed(f, t=epoch[k], o=d.o.values[k], h=d.h.values[k], l=d.l.values[k], c=d.c.values[k], v=d.v.values[k].astype('int64'))
    return sym, int(k.sum())
def daily(sym):
    f = f'{CACHE}/daily/{sym}.json'
    if os.path.exists(f): return sym, -1
    b = pages(sym, '1Day', '2023-06-01T00:00:00Z', '2026-12-03T00:00:00Z', 'sip', 'split')
    json.dump([dict(d=x['t'][:10], o=x['o'], h=x['h'], l=x['l'], c=x['c'], v=x['v']) for x in b], open(f, 'w'))
    return sym, len(b)
if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'min'
    fn = minute if what == 'min' else daily
    with ThreadPoolExecutor(3) as ex:
        for s, n in ex.map(fn, universe()): print(what, s, n, flush=True)
