import pandas as pd, numpy as np, json
CUT=pd.Timestamp('2015-12-31')
E=pd.read_csv('split_events_final.csv',parse_dates=['eff','ann'])
E=E[E.ticker!='GOOGL'].copy()
p=pd.read_parquet('../../survfree-data/prices.parquet',columns=['date','ticker','adj_close'],filters=[('date','<=',CUT),('date','>=',pd.Timestamp('2004-06-01'))])
assert p.date.max()<=CUT
spy=p[p.ticker=='SPY'].set_index('date').adj_close.sort_index(); cal=spy.index; T=len(cal)
st=p[p.ticker!='SPY']
piv=st.pivot_table(index='date',columns='ticker',values='adj_close',aggfunc='last').reindex(cal)
iv=pd.read_parquet('../../survfree-data/membership_intervals.parquet')
labs=sorted(set(iv.ticker)&set(piv.columns)); piv=piv[labs]; ix={t:i for i,t in enumerate(labs)}
C=piv.values.astype(float).T; N=len(labs)
M=np.zeros((N,T),bool)
for t,a,b in zip(iv.ticker,iv.start,iv.end):
    if t not in ix: continue
    j0=int(cal.searchsorted(a)); j1=T if pd.isna(b) else int(cal.searchsorted(b))
    if j1>j0: M[ix[t],j0:j1]=True
S=spy.values.astype(float)
def fill_idx(i,j):
    for k in range(j,min(T,j+4)):
        if not np.isnan(C[i,k]) and C[i,k]>0: return k
    return None
def tday_on_or_before(d): return int(cal.searchsorted(d,side='right'))-1
def tday_on_or_after(d):
    j=int(cal.searchsorted(d,side='left')); return j
# announcement day A
rows=[]
for _,e in E.iterrows():
    a=e.ann; after=False
    if isinstance(e.accept_utc,str):
        ts=pd.Timestamp(e.accept_utc).tz_convert('America/New_York')
        if ts.hour>=16: after=True
        aday=ts.tz_localize(None).normalize()
    else: aday=a
    jA=tday_on_or_after(aday)
    if after: jA+=1
    jT=tday_on_or_before(e.eff)
    # ensure T0 is the effective date if trading day
    if e.ticker not in ix: rows.append(dict(key=e.key,status='nolabel')); continue
    i=ix[e.ticker]
    memA=bool(M[i,jA])
    rows.append(dict(key=e.key,ticker=e.ticker,i=i,jA=jA,jT=jT,A=cal[jA],T0=cal[jT],memA=memA,src=e.src,after_close=after))
R=pd.DataFrame(rows)
print('events',len(R)); print(R.status.value_counts() if 'status' in R else '')
R=R[R.get('status',pd.Series(index=R.index,dtype=object)).isna()] if 'status' in R else R
print('member at A',R.memA.sum(),'not member at A',(~R.memA).sum(), R[~R.memA].key.tolist())
R=R[R.memA & (R.A>=pd.Timestamp('2005-01-01')) & (R.A<=CUT)].copy()
print('dev events',len(R), 'proxy', (R.src=='proxy T0-35cd').sum(), 'after close', R.after_close.sum())
rng=np.random.default_rng(20261224)
def trade(i,je,jx):
    a=fill_idx(i,je); b=fill_idx(i,jx)
    if a is None or b is None or b<=a: return None
    g=C[i,b]/C[i,a]-1; s=S[b]/S[a]-1
    pool=np.where(M[:,a] & ~np.isnan(C[:,a]) & (C[:,a]>0))[0]; pool=pool[pool!=i]
    draws=rng.choice(pool,500,replace=True)
    rr=[]
    for q in draws:
        bb=fill_idx(q,b)
        rr.append(C[q,bb]/C[q,a]-1 if bb is not None and bb>a else np.nan)
    rr=np.array(rr); rr=rr[~np.isnan(rr)]
    return g,s,rr.mean(),rr,cal[a]
out={}
trades={}
for v in ['S1','S2']:
    recs=[]; miss=[]
    for _,e in R.iterrows():
        je=e.jA+2 if v=='S1' else e.jT-5
        jx=e.jT
        if je>=jx: miss.append((e.key,'window')); continue
        r=trade(e.i,je,jx)
        if r is None: miss.append((e.key,'price')); continue
        g,s,rm,rr,ed=r
        recs.append(dict(key=e.key,entry=ed,gross=g,spy=s,exspy=g-s,rnd=rm,exrnd=g-rm,src=e.src))
    D=pd.DataFrame(recs); trades[v]=D
    n=len(D); ndev=len(R)
    def dclust(x,cl):
        df=pd.DataFrame({'x':x,'c':cl}); m=df.x.mean(); cs=df.groupby('c').x.apply(lambda z:(z-m).sum()).values
        G=len(cs); se=np.sqrt((cs**2).sum())/len(df)*np.sqrt(G/(G-1)); return m-1.96*se
    # control percentile: distribution of mean random across draws -> recompute per-draw means
    res=dict(N=n,ndev=ndev,coverage=n/ndev,gross=D.gross.mean(),exspy=D.exspy.mean(),exrnd=D.exrnd.mean(),
        lb95=dclust(D.exspy.values,D.entry.values))
    for c in [0.0005,0.001,0.0015]:
        res[f'net{c}']=((1+D.gross)*(1-c)/(1+c)-1).mean()
    ex=D[~D.entry.dt.year.isin([2008,2009])]; res['ex0809']=ex.exspy.mean(); res['n_ex0809']=len(ex)
    yr=D.groupby(D.entry.dt.year).exspy.mean(); res['years']={int(k):round(v,4) for k,v in yr.items()}; res['pos_years']=f'{int((yr>0).sum())}/{len(yr)}'
    yg=D.groupby(D.entry.dt.year).gross.mean(); res['pos_years_gross']=f'{int((yg>0).sum())}/{len(yg)}'
    if n<ndev:
        losers=D.gross[D.gross<0].mean(); miss_n=ndev-n
        res['loser_bound']=(D.gross.sum()+miss_n*losers)/ndev; res['bound_m100']=(D.gross.sum()-miss_n)/ndev
    res['median_gross']=D.gross.median(); res['win']=float((D.gross>0).mean())
    res['sd_exspy']=D.exspy.std(); res['mde']=2.80*D.exspy.std()/np.sqrt(n)
    out[v]=res
    D.to_csv(f'split_trades_{v}.csv',index=False)
    print(v,miss)
# control percentile needs per-draw means; recompute separately below
json.dump(out,open('split_results_partial.json','w'),indent=1,default=str)
for v,res in out.items(): print(v,json.dumps(res,default=str))
R.to_csv('split_dev_events.csv',index=False)
