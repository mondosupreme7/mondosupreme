# Count/dispersion-only MDE estimate. Uses only prices through 2015-12-31 (dev). No signal, no strategy returns.
import pandas as pd, numpy as np, json
P=pd.read_parquet('/workspace/survfree-data/prices.parquet',columns=['date','ticker','close','adj_close'])
P['date']=pd.to_datetime(P.date)
P=P[P.date<='2015-12-31']
M=pd.read_parquet('/workspace/survfree-data/members.parquet'); M['date']=pd.to_datetime(M.date)
print(P.source.unique() if 'source' in P else '', P.date.min(), P.date.max())
print('adj_close non-null share pre-2016', P[P.date<'2016'].adj_close.notna().mean())
px=P.pivot_table(index='date',columns='ticker',values='adj_close')
pxc=P.pivot_table(index='date',columns='ticker',values='close')
px=px.fillna(pxc)
def reb(y):
    d=M[(M.date>=f'{y}-06-01')&(M.date<=f'{y}-06-30')].date.max()
    return d, sorted(M[M.date==d].ticker)
def at(df,d):
    i=df.index.searchsorted(d,side='right')-1
    return df.iloc[i]
rng=np.random.default_rng(20261226)
out={}
for start,end in [(2005,2015),(2010,2015),(2011,2015)]:
    rows=[]
    for y in range(start,end+1):
        d0,mem=reb(y)
        d1,_=reb(y+1)
        a=at(px,d0); b=at(px,d1)
        cols=[t for t in mem if t in px.columns]
        r=(b[cols]/a[cols]-1).dropna()
        k=max(1,int(round(len(cols)/5)))
        draws=[]
        for _ in range(300):
            pick=rng.choice(r.values,size=k,replace=False); draws.append(pick.mean())
        qqq=None
        if 'QQQ' in px.columns:
            qqq=at(px,d1)['QQQ']/at(px,d0)['QQQ']-1
        rows.append(dict(y=y,n=len(r),k=k,ew=r.mean(),rand_sd=np.std(draws),qqq=qqq,rand_mean=np.mean(draws)))
    D=pd.DataFrame(rows)
    # dispersion of random quintile vs EW universe: sd of (random quintile - EW) approximated by rand_sd
    ex_q=(D.rand_mean-D.qqq)
    sd_rand=D.rand_sd.mean()
    sd_vs_qqq=ex_q.std(ddof=1) if D.qqq.notna().all() else np.nan
    n=len(D)
    z=1.959964+0.8416212
    out[f'{start}-{end}']=dict(n_periods=n,avg_random_quintile_sd_pct=round(100*sd_rand,2),
        sd_randomquintile_minus_qqq_pct=round(100*sd_vs_qqq,2) if sd_vs_qqq==sd_vs_qqq else None,
        mde_ir=round(z/np.sqrt(n),3),
        mde_vs_random_pct=round(100*z*sd_rand/np.sqrt(n),2),
        mde_vs_qqq_pct=round(100*z*sd_vs_qqq/np.sqrt(n),2) if sd_vs_qqq==sd_vs_qqq else None,
        qqq_available=bool(D.qqq.notna().all()))
    print(D.round(4).to_string())
print(json.dumps(out,indent=1))
json.dump(out,open('mde.json','w'),indent=1)
