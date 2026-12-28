import pandas as pd, numpy as np
d=pd.read_pickle('panel_feat.pkl')
d=d.sort_values(['sid','date']).reset_index(drop=True)
g=d.groupby('sid', sort=False)
d['ret1']=d.c/d.prevc-1
d['on']=d.o/d.prevc-1          # overnight
d['id']=d.c/d.o-1            # intraday
d['rvol']=d.v/g.v.transform(lambda s: s.rolling(20,min_periods=15).mean().shift(1))
for k in [1,2,3,5,10]:
    d[f'fwd{k}']=g.c.shift(-k)/d.c-1
    d[f'fwd{k}_date']=g.date.shift(-k)
# open next day to close k days later
d['o1']=g.o.shift(-1)
d['d1']=g.date.shift(-1)
for k in [1,2,3,5,10]:
    d[f'o1c{k}']=g.c.shift(-k)/d.o1-1
# 5-day trailing return
d['ret5']=d.c/g.c.shift(5)-1
d['ret20']=d.c/g.c.shift(20)-1
d['max5']=g.ret1.transform(lambda s: s.rolling(5,min_periods=5).max())
# market proxy: equal weight eligible stock universe daily close-to-close
m=d[d.elig_stock].groupby('date').ret1.mean().rename('mkt')
d=d.merge(m, left_on='date', right_index=True, how='left')
d.to_pickle('panel_sig.pkl')
print(d.shape)
