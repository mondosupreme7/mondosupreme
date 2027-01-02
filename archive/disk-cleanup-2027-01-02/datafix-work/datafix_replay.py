"""Before/after swing replay for the adjustment fix. Measurement only; production code imported unchanged.
before = live merge (scripts/alpaca_data.combine_daily) of Yahoo quote bars with Alpaca IEX adjustment=all
after  = same merge with Alpaca IEX adjustment=split
Both run scripts/replay-swing-scan.py replay_sessions (the live gate functions) on today's universe.
    python3 datafix_replay.py [sessions] [as_of]"""
import importlib.util, json, sys
from datetime import date, datetime, timedelta
from pathlib import Path
sys.path.insert(0, '/workspace/datafix-pr/scripts')
import alpaca_data
spec = importlib.util.spec_from_file_location('replay', '/workspace/datafix-pr/scripts/replay-swing-scan.py')
rp = importlib.util.module_from_spec(spec); spec.loader.exec_module(rp)
scan = rp.scan
N = int(sys.argv[1]) if len(sys.argv) > 1 else 250
AS_OF = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date(2026, 12, 3)
sessions = rp.recent_sessions(datetime(AS_OF.year, AS_OF.month, AS_OF.day, 20, 0, tzinfo=rp.EASTERN), N)
u = json.load(open('/workspace/datafix-pr/scripts/universe.json'))['symbols']
symbols = ['SPY'] + [s for s in u if s not in ('RCL', 'SPY')]
A = {k: json.load(open(f'alp_{k}.json')) for k in ('all', 'split')}
Y = {}
for s in symbols:
    try:
        o = json.load(open(f'yahoo/{s}.json'))
        res = ((o.get('chart') or {}).get('result') or [None])[0]
    except Exception:
        res = None
    if not isinstance(res, dict):
        continue
    q = ((res.get('indicators') or {}).get('quote') or [{}])[0]
    adj = ((res.get('indicators') or {}).get('adjclose') or [{}])[0].get('adjclose') or []
    bars, adjs = [], {}
    for i, t in enumerate(res.get('timestamp') or []):
        try:
            b = {k: float(q[n][i]) for k, n in (('open', 'open'), ('high', 'high'), ('low', 'low'), ('close', 'close'))}
            v = float(q['volume'][i] or 0)
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if min(b.values()) <= 0 or v < 0:
            continue
        b.update(time=int(t), volume=v); bars.append(b)
        if i < len(adj) and adj[i]:
            adjs[alpaca_data.eastern_session_day(t)] = adj[i]
    Y[s] = (bars, adjs)

def alp_bars(adj, s):
    return [b for b in (alpaca_data.stock_bar(x) for x in A[adj].get(alpaca_data.to_alpaca_equity(s)) or []) if b]

window = int(scan.swing_param("gates.earningsWindowDays", 7))
CAL = rp.fetch_earnings_calendar(sessions[0], sessions[-1] + timedelta(days=window))
YCHART_EARN = {}
for s in symbols:
    try:
        res = json.load(open(f'yahoo/{s}.json'))['chart']['result'][0]
        YCHART_EARN[s] = rp._earn_dates(res)
    except Exception:
        pass
print('earnings calendar symbols', len(CAL), flush=True)
runs, mixed = {}, {}
day = alpaca_data.eastern_session_day
for label, adj in (('before_adjustment_all', 'all'), ('after_adjustment_split', 'split')):
    merged = {}
    unmatched = basis_gap = 0; total = 0; mixed_syms = set()
    for s in symbols:
        al = alp_bars(adj, s)
        yb = Y.get(s, (None, {}))[0]
        if yb is None:
            continue   # live scan fails closed when Yahoo fails (price_only is off)
        try:
            m = alpaca_data.combine_daily(yb, al, price_only=False, min_bars=60)
        except RuntimeError:
            continue
        merged[s] = m
        adays = {day(b['time']) for b in al if b.get('close')}
        abyday = {day(b['time']): b['close'] for b in al if b.get('close')}
        # basis check: where Alpaca exists, compare Alpaca close to the Yahoo close for the same session
        for b in yb:
            d = day(b['time']); total += 1
            if d in abyday:
                if abs(abyday[d] / b['close'] - 1) > 0.001:
                    basis_gap += 1
            else:
                unmatched += 1; mixed_syms.add(s)
    # Same earnings handling as scripts/replay-swing-scan.py main: Nasdaq calendar plus Yahoo chart events.
    earn = {k: list(v) for k, v in CAL.items()}
    for k, v in YCHART_EARN.items():
        earn[k] = sorted(set(earn.get(k, []) + v))
    spy = merged.pop('SPY', [])
    r = rp.replay_sessions(sessions, merged, earn, {}, spy)
    runs[label] = dict(symbols=len(merged), official=r['official'], filled=r['filled'], fillRate=r['fillRate'],
                       closedWithR=r['r'].get('count'), meanR=r['r'].get('meanR'), ci95=r['r'].get('ci95'),
                       funnel=r['funnelTotals'], trades=r['trades'], perSessionOfficial={x['date']: x['official'] for x in r['perSession'] if x['official']})
    mixed[label] = dict(sessions=total, sessionsKeepingYahooClose=unmatched, symbolsWithYahooKeptSession=len(mixed_syms),
                        sessionsWhereAlpacaCloseDiffersFromYahooOver0p1pct=basis_gap)
    print(label, {k: v for k, v in runs[label].items() if k not in ('trades', 'perSessionOfficial')}, mixed[label], flush=True)
tb = {(t['symbol'], t['pickedOn']) for t in runs['before_adjustment_all']['trades']}
ta = {(t['symbol'], t['pickedOn']) for t in runs['after_adjustment_split']['trades']}
out = dict(sessions=len(sessions), start=sessions[0].isoformat(), end=sessions[-1].isoformat(), runs=runs, mixed=mixed,
           tradesOnlyBefore=sorted(map(list, tb - ta)), tradesOnlyAfter=sorted(map(list, ta - tb)))
json.dump(out, open('datafix_replay.json', 'w'), indent=1, default=str)
