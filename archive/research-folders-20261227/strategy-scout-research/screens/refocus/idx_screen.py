import pandas as pd, numpy as np
d=pd.read_pickle('dev_slim.pkl')
for c in d.columns:
    if d[c].dtype=='float32': d[c]=d[c].astype('float64')
d=d.sort_values(['sid','date']).reset_index(drop=True)
# trading calendar index per series
d['k']=d.groupby('sid').cumcount()
cal=np.sort(d.date.unique())
pos={pd.Timestamp(x):i for i,x in enumerate(cal)}
# price lookup
key=d.set_index(['sym','date'])
# handle duplicate sym-date? 
key=key[~key.index.duplicated()]
def px(sym, dt, field='c'):
    try: return key.at[(sym, dt)], None
    except Exception: return None, None

def window_ret(sym, eff, a, b):
    # return from close of trading day eff+a to close of eff+b, a<b, offsets in trading days relative to effective date
    i=pos.get(pd.Timestamp(eff))
    if i is None:
        # effective date not trading? use next
        i=np.searchsorted(cal, np.datetime64(eff))
        if i>=len(cal): return np.nan
    ia, ib = i+a, i+b
    if ia<0 or ib>=len(cal): return np.nan
    ra=key.loc[(sym, pd.Timestamp(cal[ia]))] if (sym, pd.Timestamp(cal[ia])) in key.index else None
    rb=key.loc[(sym, pd.Timestamp(cal[ib]))] if (sym, pd.Timestamp(cal[ib])) in key.index else None
    if ra is None or rb is None: return np.nan
    if isinstance(ra, pd.DataFrame): ra=ra.iloc[0]
    if isinstance(rb, pd.DataFrame): rb=rb.iloc[0]
    return rb.c/ra.c-1, bool(ra.elig_stock) or bool(ra.prevc>=5 and ra.adv20>=5e6)

rows=[]
for p in ['400','600']:
    t=pd.read_csv(f'/workspace/strategy-scout-research/sources/refocus_sp{p}_changes.csv')
    t['dt']=pd.to_datetime(t.dt)
    t=t[t.add_t.notna() & (t.dt>='2016-01-01') & (t.dt<='2020-12-15')]
    for _,r in t.iterrows():
        sym=str(r.add_t).strip()
        rows.append((p, sym, pd.Timestamp(r['dt'])))
ev=pd.DataFrame(rows, columns=['idx','sym','eff'])
print('addition events dev', len(ev), ev.groupby('idx').size().to_dict())
# universe control by date: compute forward windows for eligible stocks
# simpler: for each offset pair, control = mean over elig_stock on the entry date of that window return
# precompute window returns on panel
g=d.groupby('sid', sort=False)
for a,b,name in [(-10,-1,'m10_m1'), (-5,-1,'m5_m1'), (-6,-1,'m6_m1'), (0,5,'0_5'), (1,5,'1_5'), (1,10,'1_10'), (-5,0,'m5_0')]:
    d[name]=g.c.shift(-b)/g.c.shift(-a)-1

def ctrl_mean(entry_dates, col):
    pool=d[d.elig_stock]
    m=pool.groupby('date')[col].mean()
    return entry_dates.map(m)

out=[]
for a,b,name in [(-10,-1,'m10_m1'), (-5,-1,'m5_m1'), (-6,-1,'m6_m1'), (-5,0,'m5_0'), (0,5,'0_5'), (1,5,'1_5'), (1,10,'1_10')]:
    recs=[]
    for _,e in ev.iterrows():
        i=pos.get(pd.Timestamp(e.eff))
        if i is None:
            i=int(np.searchsorted(cal, np.datetime64(e.eff)))
        ia=i+a
        if ia<0 or i+b>=len(cal): continue
        entry=pd.Timestamp(cal[ia])
        hit=d[(d.sym==e.sym)&(d.date==entry)]
        if hit.empty: continue
        h=hit.iloc[0]
        if not (h.elig_stock):
            continue
        recs.append((e.idx, e.sym, entry, h[name]))
    r=pd.DataFrame(recs, columns=['idx','sym','entry','ret']).dropna()
    cm=ctrl_mean(r.entry, name)
    ex=r.ret-cm
    daily=ex.groupby(r.entry).mean()
    t=daily.mean()/(daily.std(ddof=1)/np.sqrt(len(daily))) if len(daily)>2 else np.nan
    print(f"{name}: n={len(r)} gross={r.ret.mean()*100:.3f}% ctrl={cm.mean()*100:.3f}% excess={ex.mean()*100:.3f}% med={ex.median()*100:.3f}% t={t:.2f} byidx={ {k: round(float(ex[r.idx==k].mean()*100),3) for k in r.idx.unique()} }")
