import pandas as pd, numpy as np
d=pd.read_pickle('dev_slim.pkl')
for c in d.columns:
    if d[c].dtype=='float32': d[c]=d[c].astype('float64')
d=d.sort_values(['sid','date']).reset_index(drop=True)
# corporate-action flag: any |ret|>60% within window
d['ca']=(d.ret1.abs()>0.6)
ev=pd.read_pickle('earn_8k_202.pkl')
ev=ev[ev.form=='8-K'].copy()
ev['acc']=pd.to_datetime(ev.acceptance, utc=True).dt.tz_convert('America/New_York')
ev['adate']=ev.acc.dt.tz_localize(None).dt.normalize()
ev['after']=(ev.acc.dt.hour*60+ev.acc.dt.minute) >= 16*60
ev['before']=(ev.acc.dt.hour*60+ev.acc.dt.minute) < 9*60+30
# reaction day: if accepted before 9:30, same day; else next trading day
cal=np.sort(d.date.unique())
def react_day(r):
    if r.before:
        i=np.searchsorted(cal, np.datetime64(r.adate), side='left')
    else:
        i=np.searchsorted(cal, np.datetime64(r.adate), side='right')
    return pd.Timestamp(cal[i]) if i < len(cal) else pd.NaT
ev=ev[(ev.adate>='2015-12-01')&(ev.adate<='2020-12-31')]
ev['rday']=ev.apply(react_day, axis=1)
mp=[]
for t in ev.tickers:
    ts=[x for x in t.split(',') if x]
    mp.append(ts)
ev['tlist']=mp
ev=ev.explode('tlist').rename(columns={'tlist':'sym'})
ev=ev.dropna(subset=['sym','rday']).drop_duplicates(['sym','rday'])
print('dev earnings events mapped', len(ev))
# join to panel on sym+date; if multiple sids, take one with prices
px=d[['sid','sym','date','c','prevc','o','ret1','on','elig_stock','adv20','mkt']+[f'fwd{k}' for k in [1,2,3,5,10]]+[f'o1c{k}' for k in [1,2,3,5,10]]+['o1']]
j=ev.merge(px, left_on=['sym','rday'], right_on=['sym','date'], how='inner')
print('joined', len(j), 'eligible', j.elig_stock.sum())
j=j[j.elig_stock].copy()
# abnormal reaction: close-to-close on reaction day minus EW universe
j['ear']=j.ret1-j.mkt
j['year']=j.rday.dt.year
j=j[j.year.between(2016,2020)]
print('eligible earnings events dev', len(j))
# controls: eligible universe forward returns by date
lastc=pd.read_pickle('series_last.pkl').c
for k in [1,2,3,5,10]:
    miss=j[f'fwd{k}'].isna()
    j.loc[miss,f'fwd{k}']=lastc.reindex(j.loc[miss,'sid']).values/j.loc[miss,'c'].values-1
    miss=j[f'o1c{k}'].isna() & j.o1.notna()
    j.loc[miss,f'o1c{k}']=lastc.reindex(j.loc[miss,'sid']).values/j.loc[miss,'o1'].values-1
pool=d[d.elig_stock & (d.date>='2016-01-01') & (d.date<='2020-12-31')]
def run(mask, col, label):
    x=j[mask & j[col].notna() & (j.ret1.abs()<=0.6)]
    ctrl=pool.groupby('date')[col].mean()
    ex=x[col]-x.rday.map(ctrl)
    daily=ex.groupby(x.rday).mean()
    t=daily.mean()/(daily.std(ddof=1)/np.sqrt(len(daily)))
    byy={int(y): round(float(ex[x.year==y].mean()*100),3) for y in sorted(x.year.unique())}
    print(f"{label}: n={len(x)} days={len(daily)} gross={x[col].mean()*100:.3f}% ctrl={x.rday.map(ctrl).mean()*100:.3f}% excess={ex.mean()*100:.3f}% med={ex.median()*100:.3f}% t={t:.2f} byyear={byy}")
q_hi=j.groupby('year').ear.transform(lambda s: s.rank(pct=True))
j['ear_pct']=q_hi
for k in [1,2,3,5,10]:
    run(j.ear_pct>=0.8, f'fwd{k}', f'E top20% EAR, close of reaction day +{k}d')
for k in [1,3,5,10]:
    run(j.ear_pct>=0.8, f'o1c{k}', f'E top20% EAR, next open to +{k}d close')
for k in [3,5,10]:
    run(j.ear_pct>=0.9, f'fwd{k}', f'E top10% EAR, close +{k}d')
    run(j.ear_pct<=0.2, f'fwd{k}', f'E bottom20% EAR long, close +{k}d')
j.to_pickle('earn_dev_joined.pkl')
