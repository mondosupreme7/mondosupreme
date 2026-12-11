"""Round 2 task 4a: count sessions where the swing scan's daily series mixes Yahoo raw closes with Alpaca adjusted closes.
Uses the production functions unchanged: scripts/update-oversold-stocks.py _yahoo_bars (Yahoo chart quote.close, which is
split-adjusted but NOT dividend-adjusted) and scripts/alpaca_data.py combine_daily/overlay_daily over Alpaca IEX daily
bars requested with adjustment=all (split AND dividend adjusted). overlay_daily swaps in Alpaca OHLC only on sessions
where an Alpaca bar exists; every other session keeps the Yahoo raw close, so one series can hold both bases.
Read-only market data. No orders. Keys come from the environment and are never printed.
    ALPACA env loaded by the caller; python3 mixed_close.py [max_symbols] -> mixed_close.json"""
import importlib.util, json, os, sys, threading, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
import alpaca_data  # noqa: E402

spec = importlib.util.spec_from_file_location('scan', ROOT / 'scripts' / 'update-oversold-stocks.py')
scan = importlib.util.module_from_spec(spec); spec.loader.exec_module(scan)

raw = {}
_orig = scan.read_url
def _keep(opener, url, timeout, attempts=4, **kw):
    body = _orig(opener, url, timeout, attempts, **kw); raw[url] = body; return body
scan.read_url = _keep

u = json.loads((ROOT / 'scripts' / 'universe.json').read_text())['symbols']
symbols = [s for s in u if s not in scan.EXCLUDE and s != 'RCL']
if len(sys.argv) > 1 and int(sys.argv[1]):
    symbols = symbols[:int(sys.argv[1])]
# Same request as alpaca_data._fill_stock (IEX, adjustment=all, the production 2y window), but through the throttled,
# retrying, disk-cached research helper so a 429 does not silently drop batches (production stops prefetch on a 429).
sys.path.insert(0, '/workspace/dt-backtest/scripts')
import alp  # noqa: E402
_start, _end = alpaca_data._window(None, alpaca_data.history_days('2y', '1Day'))
_mapping = {}
for i in range(0, len(symbols), 100):
    chunk = symbols[i:i + 100]
    got = alp.bars_multi([alpaca_data.to_alpaca_equity(s) for s in chunk], '1Day', alpaca_data._rfc3339(_start),
                         alpaca_data._rfc3339(_end), feed='iex', cache_key=f'r2_iex_daily_{_end:%Y%m%d}_{i:05d}')
    for s in chunk:
        _mapping[s] = [b for b in (alpaca_data.stock_bar(x) for x in got.get(alpaca_data.to_alpaca_equity(s)) or []) if b]
alpaca_data.note_stock_span('2y', _mapping)
gate = scan.Gate(scan.CHART_GAP); local = threading.local()

def one(sym):
    if not hasattr(local, 'op'):
        local.op = urllib.request.build_opener()
    gate.wait()
    alp = alpaca_data.stock_bars(sym, '2y') or []
    try:
        ybars, _, _ = scan._yahoo_bars(sym, local.op, '2y', 60, False)
    except Exception as e:  # production falls back to Alpaca price-only or fails closed
        return dict(sym=sym, yahoo=False, alpaca=len(alp), err=type(e).__name__)
    url = [k for k in raw if '/chart/' + urllib.parse.quote(sym) + '?' in k]
    adj = {}
    if url:
        res = json.loads(raw.pop(url[-1]))['chart']['result'][0]
        ac = ((res.get('indicators') or {}).get('adjclose') or [{}])[0].get('adjclose') or []
        for t, a in zip(res.get('timestamp') or [], ac):
            if a: adj[alpaca_data.eastern_session_day(t)] = a
    aday = {alpaca_data.eastern_session_day(b['time']) for b in alp if b.get('close')}
    merged = alpaca_data.combine_daily(ybars, alp, price_only=False, min_bars=60)
    mixed, gaps = [], []
    for yb in ybars:
        d = alpaca_data.eastern_session_day(yb['time'])
        if d not in aday:
            mixed.append(str(d))
            if d in adj and adj[d] > 0:
                gaps.append(round(yb['close'] / adj[d] - 1, 5))
    return dict(sym=sym, yahoo=True, alpaca=len(alp), sessions=len(merged), mixed=len(mixed),
                mixedLast252=sum(1 for b in ybars[-252:] if alpaca_data.eastern_session_day(b['time']) not in aday),
                mixedDays=mixed[-5:], rawVsAdjAtMixed=gaps)

with ThreadPoolExecutor(scan.CHART_WORKERS) as ex:
    rows = list(ex.map(one, symbols))
json.dump(rows, open('/workspace/round2-work/mixed_close_rows.json', 'w'))
ok = [r for r in rows if r['yahoo']]
both = [r for r in ok if r['alpaca']]
allraw = [r for r in ok if not r['alpaca']]
mixed_syms = [r for r in both if r['mixed']]
g = [abs(x) for r in both for x in r['rawVsAdjAtMixed']]
out = dict(
    universe=len(symbols), yahooOk=len(ok), yahooFailed=len(rows) - len(ok),
    yahooFailedAlpacaPriceOnly=sum(1 for r in rows if not r['yahoo'] and r['alpaca']),
    seriesWithBoth=len(both), seriesYahooOnlyAllRaw=len(allraw),
    totalSessions=sum(r['sessions'] for r in both),
    mixedSessions=sum(r['mixed'] for r in both), mixedSessionsLast252=sum(r['mixedLast252'] for r in both),
    symbolsWithMixedSession=len(mixed_syms),
    mixedSessionsRawOffAdjOver0p1pct=sum(1 for x in g if x > 0.001),
    mixedSessionsRawOffAdjOver1pct=sum(1 for x in g if x > 0.01),
    maxAbsRawVsAdjAtMixed=round(max(g), 4) if g else None,
    topMixed=sorted(({'sym': r['sym'], 'mixed': r['mixed'], 'last': r['mixedDays']} for r in mixed_syms), key=lambda x: -x['mixed'])[:15],
    note='A mixed session is a session in the merged 2y series that kept the Yahoo raw close because Alpaca IEX had no bar '
         'that New York day. rawVsAdj compares that Yahoo close to Yahoo adjclose (the dividend gap it carries).')
json.dump(out, open(HERE / 'mixed_close.json', 'w'), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != 'topMixed'}))
