import pandas as pd, numpy as np
d=pd.read_pickle('dev_slim.pkl', columns=None) if False else pd.read_pickle('dev_slim.pkl')
cols=['sid','sym','date','c','prevc','adv20','elig_stock']
d=d[cols].copy()
d['c']=d.c.astype('float64')
d=d.sort_values(['sid','date']).reset_index(drop=True)
cal=np.sort(d.date.unique())
pos=pd.Series(np.arange(len(cal)), index=pd.to_datetime(cal))

rows=[]
for p in ['400','600']:
    t=pd.read_csv(f'/workspace/strategy-scout-research/sources/refocus_sp{p}_changes.csv')
    t['dt']=pd.to_datetime(t.dt)
    t=t[t.add_t.notna() & (t.dt>='2016-01-01') & (t.dt<='2020-12-15')]
    for _,r in t.iterrows():
        rows.append((p, str(r.add_t).strip().replace('.','-'), pd.Timestamp(r['dt'])))
ev=pd.DataFrame(rows, columns=['idx','sym','eff'])
# map event date to calendar index (next trading day if not a session)
ev['ei']=np.searchsorted(cal, ev.eff.values, side='left')
print('addition events dev', len(ev), ev.groupby('idx').size().to_dict(), 'sym sample', ev.sym.head(3).tolist())

g=d.groupby('sid', sort=False)
wins=[(-10,-1,'m10_m1'),(-5,-1,'m5_m1'),(-6,-1,'m6_m1'),(-5,0,'m5_0'),(0,5,'0_5'),(1,5,'1_5'),(1,10,'1_10')]
for a,b,name in wins:
    d[name]=g.c.shift(-b)/g.c.shift(-a)-1

slim=d[['sym','date','elig_stock','prevc','adv20']+[w[2] for w in wins]].copy()
# duplicate sym-date across reused series: keep eligible if any
slim=slim.sort_values('elig_stock').drop_duplicates(['sym','date'], keep='last')

for a,b,name in wins:
    e=ev.copy()
    e['entry_i']=e.ei+a
    e=e[(e.entry_i>=0)&(e.ei+b<len(cal))]
    e['entry']=pd.to_datetime(cal[e.entry_i.values])
    m=e.merge(slim, left_on=['sym','entry'], right_on=['sym','date'], how='left')
    matched=m.date.notna().sum()
    m=m[m.elig_stock==True].dropna(subset=[name])
    pool=d[d.elig_stock & d[name].notna()]
    ctrl=pool.groupby('date')[name].mean()
    ex=m[name]-m.entry.map(ctrl)
    daily=ex.groupby(m.entry).mean()
    t=daily.mean()/(daily.std(ddof=1)/np.sqrt(len(daily))) if len(daily)>2 else np.nan
    by={k: round(float(ex[m.idx==k].mean()*100),3) for k in sorted(m.idx.unique())}
    print(f"{name}: events={len(e)} matched={matched} eligible_n={len(m)} gross={m[name].mean()*100:.3f}% ctrl={m.entry.map(ctrl).mean()*100:.3f}% excess={ex.mean()*100:.3f}% med={ex.median()*100:.3f}% t={t:.2f} byidx={by}")
