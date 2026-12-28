import sys, json, os
import pandas as pd
sys.path.insert(0, '/workspace/dt-backtest/scripts'); import alp
alp.CACHE='/workspace/strategy-scout-research/screens/refocus/cache'
dead=pd.read_csv('/workspace/strategy-scout-research/screens/tiingo_dead_listed_2016plus.csv')
d=pd.read_pickle('/workspace/pr389-guardrails/scratch/daily_sip_long.pkl')
syms=set(d.sym); del d
miss=sorted(set(dead[~dead.ticker.isin(syms)].ticker))
print('missing', len(miss), flush=True)
B=50
rows=[]; got=set()
for i in range(0, len(miss), B):
    b=miss[i:i+B]
    try:
        r=alp.bars_multi(b,'1Day','2015-06-01T00:00:00Z','2026-12-02T00:00:00Z',feed='sip',cache_key=f'dead_{i//B:04d}')
    except Exception as e:
        print('err batch', i//B, str(e)[:200], flush=True); continue
    for s,v in r.items():
        got.add(s)
        for x in v: rows.append((s, x['t'][:10], x['o'], x['h'], x['l'], x['c'], x['v']))
    if (i//B)%10==0: print('batch', i//B, 'rows', len(rows), 'syms', len(got), flush=True)
df=pd.DataFrame(rows, columns=['sym','date','o','h','l','c','v'])
df.to_pickle('dead_daily_sip.pkl')
print('done', len(df), df.sym.nunique(), 'of', len(miss), flush=True)
