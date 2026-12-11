"""Round 2 task 4b: swing replay with point-in-time listings. Measurement only; production code is imported, not changed.
Runs scripts/replay-swing-scan.py replay_sessions (live gate functions) twice on ONE data source, Alpaca SIP daily bars
(adjustment=all, /workspace/dt-backtest/data/daily_sip*.pkl), so the only difference is the universe:
  A  today's listings  = scripts/universe.json (survivor list, what the committed replay uses)
  B  point in time     = A plus every inactive (since delisted) common stock in data/assets.json on Nasdaq, NYSE or
                         NYSE American that has bars in the window. A name is only scanned on sessions where it printed
                         a bar, and needs the live minimum bar count, so names never trade before listing or after delisting.
Earnings: the Nasdaq calendar only (Yahoo chart events do not exist for delisted names), same for A and B.
    python3 pit_replay.py [sessions] [as_of] -> pit_replay.json (or pit_replay_<N>.json)"""
import importlib.util, json, sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'scripts')); sys.path.insert(0, str(HERE))
import r2lib as L  # noqa: E402
spec = importlib.util.spec_from_file_location('replay', ROOT / 'scripts' / 'replay-swing-scan.py')
rp = importlib.util.module_from_spec(spec); spec.loader.exec_module(rp)
scan = rp.scan
ET = ZoneInfo('America/New_York')
N = int(sys.argv[1]) if len(sys.argv) > 1 else 60
AS_OF = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date(2026, 12, 3)

sessions = rp.recent_sessions(datetime(AS_OF.year, AS_OF.month, AS_OF.day, 20, 0, tzinfo=ET), N)
uni = json.loads((ROOT / 'scripts' / 'universe.json').read_text())['symbols']
A = [s for s in uni if s not in scan.EXCLUDE and s != 'RCL']
assets = json.load(open('/workspace/dt-backtest/data/assets.json'))
inactive = sorted({x['symbol'] for x in assets if x.get('status') == 'inactive' and x.get('class') == 'us_equity'
                   and x.get('exchange') in ('NASDAQ', 'NYSE', 'AMEX') and scan.keep_common_name(x.get('name') or '')} - set(A))
panel = L.load_panel(set(A) | set(inactive) | {'SPY'})
lo = (sessions[0] - timedelta(days=500)).isoformat()
panel = panel[panel.date >= lo]

def to_bars(g):
    out = []
    for d, o, h, l, c, v in zip(g.date, g.o, g.h, g.l, g.c, g.v):
        y, m, dd = map(int, d.split('-'))
        out.append({'time': int(datetime(y, m, dd, 9, 30, tzinfo=ET).timestamp()), 'open': float(o), 'high': float(h),
                    'low': float(l), 'close': float(c), 'volume': float(v)})
    return out

bars = {s: to_bars(g) for s, g in panel.groupby('sym')}
spy = bars.pop('SPY')
inactive_live = [s for s in inactive if s in bars and any(b for b in bars[s] if sessions[0].isoformat() <= scan.trading_date(b['time']) <= sessions[-1].isoformat())]
window = int(scan.swing_param('gates.earningsWindowDays', 7))
cal = rp.fetch_earnings_calendar(sessions[0], sessions[-1] + timedelta(days=window))
print('sessions', sessions[0], sessions[-1], 'A', sum(s in bars for s in A), 'inactive in window', len(inactive_live), 'earnings', len(cal), flush=True)
res = {}
for name, syms in (('A_todays_listings', [s for s in A if s in bars]), ('B_point_in_time', [s for s in A if s in bars] + inactive_live)):
    r = rp.replay_sessions(sessions, {s: bars[s] for s in syms}, cal, {}, spy)
    res[name] = {k: r[k] for k in ('sessions', 'sessionStart', 'sessionEnd', 'regimeClosedDays', 'funnelTotals', 'official', 'filled', 'fillRate', 'trades', 'r')}
    res[name]['symbols'] = len(syms)
    print(name, len(syms), r['official'], r['filled'], r['r'], flush=True)
picksB = {(t['symbol'], t['pickedOn']) for t in res['B_point_in_time']['trades']}
picksA = {(t['symbol'], t['pickedOn']) for t in res['A_todays_listings']['trades']}
out = dict(note='Paper only. Same SIP daily data and the live gate functions in both runs; only the universe differs. '
                'Not a performance claim.', asOf=AS_OF.isoformat(), inactiveAdded=inactive_live,
           inactiveCandidatesInAssets=len(inactive), earningsSymbols=len(cal), runs=res,
           tradesOnlyInB=sorted(map(list, picksB - picksA)), tradesOnlyInA=sorted(map(list, picksA - picksB)))
json.dump(out, open(HERE / ('pit_replay.json' if N == 60 else f'pit_replay_{N}.json'), 'w'), indent=1, default=str)
