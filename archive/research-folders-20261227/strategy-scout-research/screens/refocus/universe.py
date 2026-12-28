import pandas as pd, numpy as np
d=pd.read_pickle('panel_all.pkl')
g=d.groupby('sid', sort=False)
d['dv']=d.c*d.v
d['adv20']=g.dv.transform(lambda s: s.rolling(20, min_periods=15).mean().shift(1))
d['prevc']=g.c.shift(1)
# S&P 500 PIT membership by symbol and date
iv=pd.read_csv('/workspace/survfree-data/fja_intervals.csv')
iv['start_date']=pd.to_datetime(iv.start_date); iv['end_date']=pd.to_datetime(iv.end_date.fillna('2099-01-01'))
d['sp500']=False
by={k:v for k,v in iv.groupby('ticker')}
idx_by_sym=d.groupby('sym').indices
flag=np.zeros(len(d), dtype=bool)
for t, rows in by.items():
    ix=idx_by_sym.get(t)
    if ix is None: continue
    dts=d.date.values[ix]
    m=np.zeros(len(ix), dtype=bool)
    for _,r in rows.iterrows():
        m |= (dts>=np.datetime64(r.start_date)) & (dts<np.datetime64(r.end_date))
    flag[ix]=m
d['sp500']=flag
d['elig']=(d.prevc>=5)&(d.adv20>=5e6)&(~d.sp500)
d['year']=d.date.dt.year
print(d[d.elig].groupby('year').agg(stock_days=('sid','size'), names=('sid','nunique')))
# last date of each series; series ending before 2026-11-01 treated as delisted/ended
last=d.groupby('sid').date.max()
d['series_end']=d.sid.map(last)
e=d[d.elig]
print('eligible stock-days whose series ends before 2026-11:', (e.series_end<'2026-11-01').mean())
print(e.assign(ended=e.series_end<'2026-11-01').groupby('year').ended.mean())
d.to_pickle('panel_feat.pkl')
