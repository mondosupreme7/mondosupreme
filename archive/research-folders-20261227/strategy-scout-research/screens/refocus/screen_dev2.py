import pandas as pd, numpy as np
d=pd.read_pickle('dev_slim.pkl')
for c in d.columns:
    if d[c].dtype=='float32': d[c]=d[c].astype('float64')
d=d.sort_values(['sid','date']).reset_index(drop=True)
g=d.groupby('sid', sort=False)
# next-day overnight and next open
d['on1']=g.on.shift(-1)
# residual 5d return: ret5 minus universe
d['res5']=d.ret5 - d.groupby('date').ret5.transform(lambda s: s.mean())  # rough
lastc=pd.read_pickle('series_last.pkl').c
dev=d[(d.date>='2016-01-01')&(d.date<='2020-12-31')].copy()
for k in [1,2,3,5,10]:
    miss=dev[f'fwd{k}'].isna()
    dev.loc[miss, f'fwd{k}']=lastc.reindex(dev.loc[miss,'sid']).values/dev.loc[miss,'c'].values-1
    miss=dev[f'o1c{k}'].isna() & dev.o1.notna()
    dev.loc[miss, f'o1c{k}']=lastc.reindex(dev.loc[miss,'sid']).values/dev.loc[miss,'o1'].values-1
# drop bad prints / corporate actions on signal day or previous day
dev['bad']=(dev.ret1.abs()>0.6)|(dev.v<1000)
elig=dev.elig_stock & ~dev.bad
dates=pd.Series(pd.to_datetime(np.sort(dev.date.unique())))
wk_end=set(dates.groupby([dates.dt.isocalendar().year, dates.dt.isocalendar().week]).max())
dev['weekend']=dev.date.isin(wk_end)
# turn of month: last trading day of month and first 3
mend=set(dates.groupby([dates.dt.year, dates.dt.month]).max())
dev['month_end']=dev.date.isin(mend)

def evaluate(mask, col, label):
    x=dev[mask & dev[col].notna()]
    if len(x)==0:
        print(label, 'no trades'); return
    pool=dev[elig & dev[col].notna()]
    ctrl=pool.groupby('date')[col].mean()
    ex=x[col]-x.date.map(ctrl)
    daily=ex.groupby(x.date).mean()
    t=daily.mean()/(daily.std(ddof=1)/np.sqrt(len(daily))) if len(daily)>2 else np.nan
    yrs=x.date.dt.year
    byy={int(y): round(float(ex[yrs==y].mean()*100),3) for y in sorted(yrs.unique())}
    print(f"{label}: n={len(x)} days={len(daily)} gross={x[col].mean()*100:.3f}% ctrl={x.date.map(ctrl).mean()*100:.3f}% excess={ex.mean()*100:.3f}% med={ex.median()*100:.3f}% t={t:.2f} byyear={byy}")

base=elig
sub=base & dev.weekend
dev.loc[sub,'ret5_pct']=dev[sub].groupby('date').ret5.transform(lambda s: s.rank(pct=True))
# liquidity tiers by adv20
dev['adv_tier']=pd.cut(dev.adv20, [5e6, 20e6, 100e6, 1e12], labels=['5-20M','20-100M','>100M'])
evaluate(sub & (dev.ret5_pct<=0.10), 'fwd5', 'W1 weekly reversal bottom decile')
evaluate(sub & (dev.ret5_pct<=0.10) & (dev.adv_tier=='5-20M'), 'fwd5', 'W1 small-liq 5-20M')
evaluate(sub & (dev.ret5_pct<=0.10) & (dev.adv_tier=='20-100M'), 'fwd5', 'W1 mid-liq 20-100M')
evaluate(sub & (dev.ret5_pct<=0.10) & (dev.adv_tier=='>100M'), 'fwd5', 'W1 high-liq >100M')
evaluate(sub & (dev.ret5_pct<=0.10), 'fwd10', 'W1 weekly reversal bottom decile 10d')
# residual weekly reversal: bottom decile of ret5 - cross-sectional mean already rank equivalent if same date! rank of ret5 equals rank of residual vs mean. skip
# daily reversal excluding bad prints
dev.loc[base,'ret1_pct']=dev[base].groupby('date').ret1.transform(lambda s: s.rank(pct=True))
evaluate(base & (dev.ret1_pct<=0.05), 'fwd1', 'D1 daily losers bottom 5% next day')
evaluate(base & (dev.ret1_pct<=0.05), 'fwd5', 'D1c daily losers bottom 5% 5d')
evaluate(base & (dev.ret1<=-0.07) & (dev.ret1>=-0.30), 'fwd5', 'D2 drop -7% to -30%, 5d')
evaluate(base & (dev.ret1<=-0.07) & (dev.ret1>=-0.30) & (dev.rvol<2), 'fwd5', 'D2b drop -7..-30% low volume, 5d')
# overnight
evaluate(base & (dev.on<=-0.04) & (dev.on>=-0.30), 'id', 'G1 gap down -4..-30% open-to-close')
evaluate(base & (dev.on<=-0.04) & (dev.on>=-0.30), 'on1', 'G1b gap down, next overnight')
evaluate(base & (dev.id<=-0.05) & (dev.id>=-0.30), 'on1', 'I1 intraday drop <=-5%, hold overnight')
evaluate(base & (dev.id>=0.05) & (dev.id<=0.30), 'on1', 'I2 intraday gain >=+5%, hold overnight')
# volume shock low volume? quiet
# turn of month: hold from month-end close to +3? define entry on last day? 
# buy at close 1 day before month end? Use month-end close, fwd3
evaluate(base & dev.month_end, 'fwd3', 'T1 all eligible at month-end close, 3d (calendar, excess vs same universe = 0 by construction)')
# small vs large within universe at month end: bottom half adv
med=dev[base & dev.month_end].groupby('date').adv20.transform('median')
idx=dev[base & dev.month_end].index
dev.loc[idx,'adv_med']=med
evaluate(base & dev.month_end & (dev.adv20<=dev.adv_med), 'fwd3', 'T2 lower-ADV half at month-end, 3d')
evaluate(base & dev.month_end & (dev.adv20>dev.adv_med), 'fwd3', 'T3 higher-ADV half at month-end, 3d')
# 20-day losers weekly
dev.loc[sub,'ret20_pct']=dev[sub].groupby('date').ret20.transform(lambda s: s.rank(pct=True))
evaluate(sub & (dev.ret20_pct<=0.10), 'fwd5', 'W2 20-day losers bottom decile, 5d')
evaluate(sub & (dev.ret20_pct<=0.10), 'fwd10', 'W2b 20-day losers bottom decile, 10d')
