import pandas as pd, numpy as np
d=pd.read_pickle('dev_slim.pkl')
for c in d.columns:
    if d[c].dtype=='float32': d[c]=d[c].astype('float64')
lastc=pd.read_pickle('series_last.pkl').c
dev=d[(d.date>='2016-01-01')&(d.date<='2020-12-31')].copy()
for k in [5,10]:
    miss=dev[f'fwd{k}'].isna()
    dev.loc[miss, f'fwd{k}']=lastc.reindex(dev.loc[miss,'sid']).values/dev.loc[miss,'c'].values-1
dev['bad']=(dev.ret1.abs()>0.6)|(dev.v<1000)
elig=dev.elig_stock & ~dev.bad
dates=pd.Series(pd.to_datetime(np.sort(dev.date.unique())))
wk_end=set(dates.groupby([dates.dt.isocalendar().year, dates.dt.isocalendar().week]).max())
dev['weekend']=dev.date.isin(wk_end)
sub=elig & dev.weekend
dev.loc[sub,'p20']=dev[sub].groupby('date').ret20.transform(lambda s: s.rank(pct=True))
for col in ['fwd5','fwd10']:
    ctrl=dev[elig & dev[col].notna()].groupby('date')[col].mean()
    x=dev[sub & (dev.p20<=0.10) & dev[col].notna()].copy()
    x['ex']=x[col]-x.date.map(ctrl)
    print(col, 'n', len(x), 'mean ex', round(x.ex.mean()*100,3), 'median', round(x.ex.median()*100,3))
    print('  quantiles', {q: round(float(x.ex.quantile(q)*100),2) for q in [0.01,0.05,0.25,0.75,0.95,0.99]})
    # winsorized
    lo,hi=x.ex.quantile([0.01,0.99])
    print('  winsor 1/99 mean', round(x.ex.clip(lo,hi).mean()*100,3))
    # exclude 2020
    y=x[x.date.dt.year<2020]
    print('  ex-2020 mean', round(y.ex.mean()*100,3), 'median', round(y.ex.median()*100,3), 'n', len(y))
    # top contributors
    print(x.sort_values('ex', ascending=False)[['sym','date','ret20','fwd10','ex']].head(8).to_string())
    # share of total excess from top 1%
    pos=x.ex.sort_values(ascending=False)
    k=max(1,int(0.01*len(pos)))
    print('  top1% share of sum ex', round(pos.head(k).sum()/x.ex.sum(),3))
    # exclude names with ret20 < -60%
    z=x[x.ret20>-0.6]
    print('  excluding ret20<-60%', len(z), round(z.ex.mean()*100,3), 'median', round(z.ex.median()*100,3))
