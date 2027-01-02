import json, sys
sys.path.insert(0, '/workspace/datafix-pr/scripts')
import alpaca_data
day = alpaca_data.eastern_session_day
u = json.load(open('/workspace/datafix-pr/scripts/universe.json'))['symbols']
symbols = ['SPY'] + [s for s in u if s not in ('RCL', 'SPY')]
A = {k: json.load(open(f'alp_{k}.json')) for k in ('all', 'split')}
out = {}
for adj in ('all', 'split'):
    kept = total = gap = syms = 0; unmatched_off = 0
    for s in symbols:
        try:
            res = json.load(open(f'yahoo/{s}.json'))['chart']['result'][0]
        except Exception:
            continue
        q = res['indicators']['quote'][0]; adjc = (res['indicators'].get('adjclose') or [{}])[0].get('adjclose') or []
        yb = []
        for i, t in enumerate(res.get('timestamp') or []):
            try:
                c = float(q['close'][i]); v = float(q['volume'][i] or 0)
                if min(float(q[k][i]) for k in ('open', 'high', 'low', 'close')) <= 0 or v < 0: continue
            except (TypeError, ValueError, IndexError): continue
            yb.append((day(t), c, adjc[i] if i < len(adjc) else None))
        if len(yb) < 60: continue
        al = {day(b['t'][:10] + 'T00:00:00Z') if False else day(__import__('datetime').datetime.fromisoformat(b['t'].replace('Z', '+00:00')).timestamp()): b['c'] for b in A[adj].get(alpaca_data.to_alpaca_equity(s)) or []}
        k = 0
        for d, c, a in yb:
            total += 1
            if d in al:
                if abs(al[d] / c - 1) > 0.001: gap += 1
            else:
                kept += 1; k += 1
                if a and abs(c / a - 1) > 0.01: unmatched_off += 1
        syms += k > 0
    out[adj] = dict(sessions=total, sessionsKeepingYahooClose=kept, symbolsWithYahooKeptSession=syms,
                    alpacaSessionsDifferingFromYahooCloseOver0p1pct=gap, yahooKeptSessionsOver1pctFromDividendAdjusted=unmatched_off)
    print(adj, out[adj], flush=True)
json.dump(out, open('mixed_after.json', 'w'), indent=1)
