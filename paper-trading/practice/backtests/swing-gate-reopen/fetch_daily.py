"""Fetch Alpaca SIP daily bars (split-adjusted, raw of dividends) 2016-01-01..2026-12-18 for the swing universe + SPY,
active and inactive listed symbols (limits survivorship bias). Market data only. Keys read from env file, never printed."""
import sys, json, os, re
sys.path.insert(0, '/workspace/dt-backtest/scripts'); import alp
import urllib.request, urllib.parse
CACHE = '/workspace/swing-gate-reopen/data'
def bars_multi(symbols, start, end, key, adjustment='split'):
    p = os.path.join(CACHE, key + '.json')
    if os.path.exists(p): return json.load(open(p))
    out = {}; tok = None
    while True:
        prm = dict(symbols=','.join(symbols), timeframe='1Day', start=start, end=end, limit=10000, feed='sip', adjustment=adjustment)
        if tok: prm['page_token'] = tok
        o = alp.get('https://data.alpaca.markets/v2/stocks/bars', prm)
        for s, b in (o.get('bars') or {}).items(): out.setdefault(s, []).extend(b)
        tok = o.get('next_page_token')
        if not tok: break
    json.dump(out, open(p + '.tmp', 'w')); os.replace(p + '.tmp', p)
    return out
if __name__ == '__main__':
    assets = []
    for st in ('active', 'inactive'):
        req = urllib.request.Request('https://paper-api.alpaca.markets/v2/assets?status=%s&asset_class=us_equity' % st, headers=alp.H)
        try:
            assets += json.load(urllib.request.urlopen(req, timeout=60))
        except Exception as e:
            print('assets', st, 'err', str(e)[:100])
    if not assets:
        assets = json.load(open('/workspace/dt-backtest/data/assets.json'))
    json.dump(assets, open(os.path.join(CACHE, 'assets.json'), 'w'))
    EX = {'NYSE', 'NASDAQ', 'ARCA', 'AMEX', 'BATS'}
    uni = set(json.load(open('/workspace/swing-gate-reopen/repo/scripts/universe.json'))['symbols'])
    syms = sorted(({x['symbol'] for x in assets if x['exchange'] in EX and re.fullmatch(r'[A-Z]{1,5}', x['symbol'])} | uni | {'SPY'}))
    print('symbols', len(syms), 'universe', len(uni), flush=True)
    amap = {x.replace('-', '.'): x for x in syms}
    req_syms = sorted(amap)
    batches = [req_syms[i:i+100] for i in range(0, len(req_syms), 100)]
    from concurrent.futures import ThreadPoolExecutor
    def run(i):
        d = bars_multi(batches[i], '2016-01-01T00:00:00Z', '2026-12-18T00:00:00Z', f'sip_split_{i:04d}')
        return len(d)
    with ThreadPoolExecutor(3) as ex:
        for k, n in enumerate(ex.map(run, range(len(batches)))):
            if k % 20 == 0: print('batch', k, len(batches), n, flush=True)
    print('done', flush=True)
