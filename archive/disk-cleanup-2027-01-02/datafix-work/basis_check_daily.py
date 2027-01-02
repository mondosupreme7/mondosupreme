"""Day-trade daily overlay (premarket 3-month daily chart): Alpaca IEX daily adjustment=all vs split over a year,
compared with Yahoo daily quote closes. Counts sessions where the Alpaca close differs from Yahoo by >0.1%."""
import json, os, sys, urllib.request
sys.path.insert(0, '/workspace/datafix-pr/scripts')
import alpaca_data
H = {'APCA-API-KEY-ID': os.environ['ALPACA_API_KEY_ID'], 'APCA-API-SECRET-KEY': os.environ['ALPACA_API_SECRET_KEY']}
day = alpaca_data.eastern_session_day
out = {}
for sym in ['SPY', 'AAPL', 'XOM', 'KO', 'JPM', 'T', 'VZ', 'MO']:
    y = json.load(urllib.request.urlopen(urllib.request.Request(
        f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1d&range=1y', headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
    r = y['chart']['result'][0]; c = r['indicators']['quote'][0]['close']
    yc = {day(t): v for t, v in zip(r['timestamp'], c) if v}
    rec = {}
    for adj in ('all', 'split'):
        alpaca_data.STOCK_ADJUSTMENT = adj
        ab = alpaca_data.trade_bars(sym, '1d', '1y')
        common = [(day(b['dt'].timestamp()), b['c']) for b in ab if day(b['dt'].timestamp()) in yc]
        off = [abs(v / yc[d] - 1) for d, v in common if abs(v / yc[d] - 1) > 0.001]
        rec[adj] = dict(sessions=len(common), offOver0p1pct=len(off), maxAbsDiffPct=round(max(off) * 100, 3) if off else 0.0)
    alpaca_data.STOCK_ADJUSTMENT = 'split'
    out[sym] = rec; print(sym, rec)
json.dump(out, open('basis_check_daily.json', 'w'), indent=1)
