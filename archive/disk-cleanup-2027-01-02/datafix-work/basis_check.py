"""Day-trade overlay alignment and price-basis check: Alpaca IEX 1-minute bars (adjustment=all vs split) against
Yahoo 1-minute bars for recent sessions, for SPY and a few liquid dividend payers."""
import json, os, sys, urllib.request, urllib.parse
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, '/workspace/datafix-pr/scripts'); sys.path.insert(0, '/workspace/datafix-pr/stocks/day-trade/engine/scripts')
import alpaca_data, dtlib
ET = ZoneInfo('America/New_York')
H = {'APCA-API-KEY-ID': os.environ['ALPACA_API_KEY_ID'], 'APCA-API-SECRET-KEY': os.environ['ALPACA_API_SECRET_KEY']}
out = {}
for sym in ['SPY', 'QQQ', 'AAPL', 'XOM', 'KO', 'JPM', 'T']:
    url = f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1m&range=5d&includePrePost=false'
    y = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
    r = y['chart']['result'][0]; q = r['indicators']['quote'][0]
    yb = []
    for i, ts in enumerate(r.get('timestamp') or []):
        o, h, l, c, v = (q[k][i] for k in ('open', 'high', 'low', 'close', 'volume'))
        if None in (o, h, l, c): continue
        yb.append(dict(t=ts, dt=datetime.fromtimestamp(ts, ET), o=o, h=h, l=l, c=c, v=v or 0))
    rec = {'yahooBars': len(yb)}
    for adj in ('all', 'split'):
        alpaca_data.STOCK_ADJUSTMENT = adj
        ab = alpaca_data.trade_bars(sym, '1m', '5d')
        m = alpaca_data.overlay_trade_bars([dict(b) for b in yb], ab, daily=False)
        at = {b['t'] // 60 for b in ab}
        matched = sum(1 for b in yb if b['t'] // 60 in at)
        diffs = [abs(mm['c'] / yy['c'] - 1) for mm, yy in zip(m, yb) if mm['c'] != yy['c']]
        rec[adj] = dict(alpacaBars=len(ab), yahooMinutesMatched=matched, overlaidBarsDifferingFromYahoo=len(diffs),
                        medianAbsDiffPct=round(sorted(diffs)[len(diffs)//2] * 100, 4) if diffs else 0.0,
                        maxAbsDiffPct=round(max(diffs) * 100, 4) if diffs else 0.0,
                        volumeKeptFromYahoo=all(mm['v'] == yy['v'] for mm, yy in zip(m, yb)))
    alpaca_data.STOCK_ADJUSTMENT = 'split'
    out[sym] = rec
    print(sym, rec, flush=True)
json.dump(out, open('basis_check_minute.json', 'w'), indent=1)
