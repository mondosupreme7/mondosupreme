"""Fetch daily bars for the swing universe: Alpaca IEX adjustment=all (before) and adjustment=split (after),
plus Yahoo chart quote bars (what the live scan merges). Cached on disk. Keys loaded from env, never printed."""
import json, os, sys, time, threading, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '/workspace/datafix-pr/scripts')
import alpaca_data
ROOT = '/workspace/datafix-pr'
u = json.load(open(ROOT + '/scripts/universe.json'))['symbols']
symbols = ['SPY'] + [s for s in u if s not in ('RCL', 'SPY')]
H = {'APCA-API-KEY-ID': os.environ['ALPACA_API_KEY_ID'], 'APCA-API-SECRET-KEY': os.environ['ALPACA_API_SECRET_KEY']}
start, end = alpaca_data._window(None, alpaca_data.history_days('2y', '1Day'))
S, E = alpaca_data._rfc3339(start), alpaca_data._rfc3339(end)
lock = threading.Lock(); times = []
def throttle(rate=170):
    while True:
        with lock:
            now = time.time()
            while times and now - times[0] > 60: times.pop(0)
            if len(times) < rate: times.append(now); return
            w = 60 - (now - times[0]) + 0.05
        time.sleep(w)
def get(url, headers):
    for a in range(7):
        throttle()
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504): time.sleep(3 + 5 * a); continue
            raise
        except Exception: time.sleep(3 + 5 * a)
    raise RuntimeError('failed ' + url.split('?')[0])
def alp(adj):
    p = f'alp_{adj}.json'
    if os.path.exists(p): return
    out = {}
    for i in range(0, len(symbols), 100):
        chunk = symbols[i:i + 100]; tok = None
        while True:
            q = dict(symbols=','.join(alpaca_data.to_alpaca_equity(s) for s in chunk), timeframe='1Day', start=S, end=E,
                     limit=10000, feed='iex', adjustment=adj, sort='asc')
            if tok: q['page_token'] = tok
            o = get('https://data.alpaca.markets/v2/stocks/bars?' + urllib.parse.urlencode(q), H)
            for s, b in (o.get('bars') or {}).items(): out.setdefault(s, []).extend(b)
            tok = o.get('next_page_token')
            if not tok: break
    json.dump(out, open(p, 'w')); print('alp', adj, len(out), flush=True)
def yahoo_one(s):
    p = f'yahoo/{s}.json'
    if os.path.exists(p): return
    url = 'https://query1.finance.yahoo.com/v8/finance/chart/' + urllib.parse.quote(s) + '?range=2y&interval=1d&includePrePost=false'
    try:
        o = get(url, {'User-Agent': 'Mozilla/5.0'})
    except Exception as e:
        o = {'error': type(e).__name__}
    json.dump(o, open(p, 'w'))
os.makedirs('yahoo', exist_ok=True)
with ThreadPoolExecutor(3) as ex:
    fa = [ex.submit(alp, a) for a in ('all', 'split')]
    list(ex.map(yahoo_one, symbols))
    for f in fa: f.result()
print('done', len(symbols), S, E)
