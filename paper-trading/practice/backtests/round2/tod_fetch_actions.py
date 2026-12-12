"""Runner-side copy of tod_fetch.minute() for the time-of-day study (data only; no orders). Reads ALPACA_API_KEY_ID and
ALPACA_API_SECRET_KEY from the environment and never prints them. Writes out/min/<SYM>.npz (t epoch s, o, h, l, c, v):
Alpaca IEX 1-minute bars, adjustment=all, regular session only, 2024-04-01 to 2026-12-03, same filter as tod_fetch.py.
Usage: tod_fetch_actions.py [outdir]"""
import os, re, sys, json, time, threading, urllib.request, urllib.parse
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
H = {'APCA-API-KEY-ID': os.environ['ALPACA_API_KEY_ID'], 'APCA-API-SECRET-KEY': os.environ['ALPACA_API_SECRET_KEY']}
SRC = 'stocks/day-trade/engine/scripts/premarket_plan.py'
_lock = threading.Lock(); _times = []
def _throttle(rate=150):
    while True:
        with _lock:
            now = time.time()
            while _times and now - _times[0] > 60: _times.pop(0)
            if len(_times) < rate: _times.append(now); return
            wait = 60 - (now - _times[0]) + 0.05
        time.sleep(wait)
def get(params, tries=5):
    last = ''
    q = urllib.parse.urlencode(params)
    for a in range(tries):
        _throttle()
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request('https://data.alpaca.markets/v2/stocks/bars?' + q, headers=H), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504): time.sleep(2 + 5 * a); continue
            raise RuntimeError(f'HTTP {e.code}')
        except Exception as e:
            last = type(e).__name__ + ' ' + str(getattr(e, 'reason', ''))[:80]
            print('retry', a, last, flush=True); time.sleep(2 + 5 * a)
    raise RuntimeError('failed after retries: ' + last)
def universe():
    core = re.findall(r'"([A-Z]+)"', re.search(r'CORE = \[(.*?)\]', open(SRC).read(), re.S).group(1))
    return ['SPY'] + [s for s in core if s != 'SPY']
def minute(sym):
    f = f'{OUT}/min/{sym}.npz'
    out, tok = [], None
    while True:
        p = dict(symbols=sym, timeframe='1Min', start='2024-04-01T00:00:00Z', end='2026-12-03T00:00:00Z', limit=10000, feed='iex', adjustment='all')
        if tok: p['page_token'] = tok
        o = get(p); out += (o.get('bars') or {}).get(sym, []); tok = o.get('next_page_token')
        if not tok: break
    if not out: np.savez_compressed(f, t=np.array([], 'int64')); return sym, 0
    d = pd.DataFrame(out); ts = pd.to_datetime(d['t'], utc=True); et = ts.dt.tz_convert('America/New_York')
    mod = (et.dt.hour * 60 + et.dt.minute).values
    epoch = ((ts - pd.Timestamp('1970-01-01', tz='UTC')) // pd.Timedelta(seconds=1)).values.astype('int64')
    assert 1.5e9 < epoch.min() < 2.0e9
    k = (mod >= 570) & (mod < 960)
    np.savez_compressed(f, t=epoch[k], o=d.o.values[k], h=d.h.values[k], l=d.l.values[k], c=d.c.values[k], v=d.v.values[k].astype('int64'))
    return sym, int(k.sum())
if __name__ == '__main__':
    os.makedirs(f'{OUT}/min', exist_ok=True); syms = universe(); print(len(syms), 'symbols', flush=True)
    with ThreadPoolExecutor(4) as ex:
        for s, n in ex.map(minute, syms): print('min', s, n, flush=True)
