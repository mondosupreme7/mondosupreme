import pandas as pd, numpy as np
d=pd.read_pickle('dev_slim.pkl')
# dev window only: signal dates 2016-2020, and exits must be within 2020 for fwd (allow exit into early 2021? keep exits <= 2020-12-31)
dev=d[(d.date>='2016-01-01')&(d.date<='2020-12-31')].copy()
for c in dev.columns:
    if dev[c].dtype=='float32': dev[c]=dev[c].astype('float64')
# fill forward returns when series ends before horizon: exit at last close of series
lastc=pd.read_pickle('series_last.pkl').c
for k in [1,2,3,5,10]:
    miss=dev[f'fwd{k}'].isna()
    dev.loc[miss, f'fwd{k}']=lastc[dev.loc[miss,'sid']].values/dev.loc[miss,'c'].values-1
    miss=dev[f'o1c{k}'].isna() & dev.o1.notna()
    dev.loc[miss, f'o1c{k}']=lastc[dev.loc[miss,'sid']].values/dev.loc[miss,'o1'].values-1
elig=dev.elig_stock
# weekly: last trading day of each week
dates=np.sort(dev.date.unique())
ds=pd.Series(pd.to_datetime(dates))
wk_end=set(ds.groupby([ds.dt.isocalendar().year, ds.dt.isocalendar().week]).max())
dev['weekend']=dev.date.isin(wk_end)

def evaluate(mask, col, label, by='date'):
    x=dev[mask & dev[col].notna()]
    if len(x)==0:
        print(label, 'no trades'); return
    # control: equal-weight eligible universe on same signal dates, same return definition
    pool=dev[elig & dev[col].notna()]
    ctrl=pool.groupby('date')[col].mean()
    ex=x[col]-x.date.map(ctrl)
    # date-clustered t
    daily=ex.groupby(x.date).mean()
    t=daily.mean()/(daily.std(ddof=1)/np.sqrt(len(daily))) if len(daily)>2 else np.nan
    yrs=x.date.dt.year
    byy={int(y): round(float(ex[yrs==y].mean()*100),3) for y in sorted(yrs.unique())}
    print(f"{label}: n={len(x)} days={len(daily)} gross={x[col].mean()*100:.3f}% ctrl={x.date.map(ctrl).mean()*100:.3f}% excess={ex.mean()*100:.3f}% median_ex={ex.median()*100:.3f}% t_day={t:.2f} win={(ex>0).mean():.3f} byyear={byy}")

base=elig
# 1 weekly reversal: bottom decile of 5-day return, hold 5 days close-close
q=dev[base & dev.weekend].groupby('date').ret5.transform(lambda s: s.rank(pct=True))
sub=dev[base & dev.weekend]
dev.loc[sub.index,'ret5_pct']=q
evaluate(base & dev.weekend & (dev.ret5_pct<=0.10), 'fwd5', 'W1 weekly reversal bottom decile 5d hold')
evaluate(base & dev.weekend & (dev.ret5_pct<=0.05), 'fwd5', 'W1b weekly reversal bottom 5%')
evaluate(base & dev.weekend & (dev.ret5_pct>=0.90), 'fwd5', 'W1c weekly winners top decile (continuation?)')
# 2 daily reversal: prior day return bottom decile, next day
dev['ret1_pct']=np.nan
m=base
dev.loc[m,'ret1_pct']=dev[m].groupby('date').ret1.transform(lambda s: s.rank(pct=True))
evaluate(base & (dev.ret1_pct<=0.05), 'fwd1', 'D1 daily losers bottom 5%, next day close-close')
evaluate(base & (dev.ret1_pct<=0.05), 'o1c1', 'D1b daily losers bottom 5%, next open to close')
evaluate(base & (dev.ret1<=-0.10), 'fwd5', 'D2 drop <=-10% day, 5d hold')
evaluate(base & (dev.ret1<=-0.10), 'fwd1', 'D2b drop <=-10% day, 1d hold')
# 3 volume shock
evaluate(base & (dev.rvol>=3) & (dev.ret1>=0.05), 'fwd5', 'V1 rvol>=3 & ret>=+5%, 5d')
evaluate(base & (dev.rvol>=3) & (dev.ret1<=-0.05), 'fwd5', 'V2 rvol>=3 & ret<=-5%, 5d')
evaluate(base & (dev.rvol>=5) & (dev.ret1>=0.03), 'fwd3', 'V3 rvol>=5 & ret>=+3%, 3d')
# 4 overnight gaps
evaluate(base & (dev.on<=-0.05), 'id', 'G1 gap down <=-5%, open to close same day')
evaluate(base & (dev.on>=0.05), 'id', 'G2 gap up >=+5%, open to close same day')
evaluate(base & (dev.on<=-0.05), 'fwd3', 'G3 gap down <=-5%, close to +3d close')
evaluate(base & (dev.on>=0.05) & (dev.rvol>=3), 'fwd5', 'G4 gap up >=5% high volume, 5d from close')
# 5 MAX: high max daily return prior 5 days and weekly loser
dev['max5_pct']=np.nan
mm=base & dev.weekend
dev.loc[mm,'max5_pct']=dev[mm].groupby('date').max5.transform(lambda s: s.rank(pct=True))
evaluate(base & dev.weekend & (dev.max5_pct>=0.8) & (dev.ret5_pct<=0.2), 'fwd5', 'M1 high-MAX weekly losers, 5d')
