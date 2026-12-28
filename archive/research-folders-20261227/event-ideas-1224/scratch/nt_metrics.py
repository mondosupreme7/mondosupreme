import pandas as pd, numpy as np, json
CUT=pd.Timestamp('2015-12-31')
R=pd.read_csv('nt_events.csv',parse_dates=['t0','entry','exit'])
sf=pd.read_parquet('../../survfree-data/prices.parquet',columns=['date','ticker','close','adj_close','volume'],filters=[('date','<=',CUT),('date','>=',pd.Timestamp('2004-01-01'))])
spy=sf[sf.ticker=='SPY'].set_index('date').adj_close.sort_index(); cal=spy.index
iv=pd.read_parquet('../../survfree-data/membership_intervals.parquet')
labs=sorted(set(iv.ticker)&set(sf.ticker)); ix={t:i for i,t in enumerate(labs)}
def piv(col):
    return sf[sf.ticker.isin(labs)].pivot_table(index='date',columns='ticker',values=col,aggfunc='last').reindex(index=cal,columns=labs).values.T
C=piv('close'); A=piv('adj_close'); V=piv('volume')
M=np.zeros((len(labs),len(cal)),bool)
for t,a,b in zip(iv.ticker,iv.start,iv.end):
    if t not in ix: continue
    j0=int(cal.searchsorted(a)); j1=len(cal) if pd.isna(b) else int(cal.searchsorted(b))
    M[ix[t],j0:j1]=True
DV=C*V
lab_of_key={}
rng=np.random.default_rng(20261224)
def stock_ret(i,je,jx):
    a=A[i,je]
    if np.isnan(a) or a<=0: return np.nan
    seg=A[i,je:jx+1]; ok=np.where(~np.isnan(seg)&(seg>0))[0]
    return seg[ok[-1]]/a-1
def controls(ev):
    out=[]
    for e in ev.itertuples():
        je,jx=int(e.je),int(e.jx)
        mem=np.where(M[:,je])[0]
        liq=[]
        for i in mem:
            h=C[i,max(0,je-60):je]; hv=DV[i,max(0,je-60):je]
            ok=~np.isnan(h)
            if ok.sum()>=40 and h[ok][-1]>=5 and (np.isnan(hv[ok]).all() or np.nanmean(hv[ok])>=5e6): liq.append(i)
        liq=np.array(liq)
        own=e.key[3:] if isinstance(e.key,str) and e.key.startswith('SF:') else None
        if own in ix: liq=liq[liq!=ix[own]]
        draws=rng.choice(liq,500)
        out.append([stock_ret(i,je,jx) for i in draws])
    return np.array(out)
def cl_lb(x,g):
    df=pd.DataFrame({'x':x,'g':g}); n=len(df); m=df.x.mean()
    s=df.groupby('g').x.apply(lambda v:(v-m).sum())
    G=len(s); se=np.sqrt((s**2).sum())/n*np.sqrt(G/(G-1))
    return m-1.96*se, G
res={}
ok=R[R.status=='ok'].copy()
for v,ev in [('NT1',ok),('NT2',ok[ok.form=='NT 10-K'])]:
    ev=ev.reset_index(drop=True)
    ctrl=controls(ev)
    cm=np.nanmean(ctrl,axis=0)
    short=ev.short.values; exspy=ev.exspy.values
    strat_ctrl = -cm  # mean control short return per draw
    d=dict(N=len(ev),gross=short.mean(),exspy=exspy.mean(),ctrl_short_mean=float(np.mean(-cm)),
           exrnd=float(short.mean()-np.mean(-cm)),pct=float(np.mean(-cm<short.mean())*100))
    for c in [0.0005,0.001,0.0015]: d[f'net{c}']=short.mean()-2*c
    ex=ev[~ev.t0.dt.year.isin([2008,2009])]
    d['ex0809_gross']=ex.short.mean(); d['ex0809_exspy']=ex.exspy.mean(); d['ex0809_n']=len(ex)
    yr=ev.groupby(ev.t0.dt.year).exspy.mean(); d['years']={int(k):round(float(x),4) for k,x in yr.items()}; d['pos_years']=f'{int((yr>0).sum())}/{len(yr)}'
    lb,G=cl_lb(exspy,ev.entry.values); d['lb95_exspy']=lb; d['clusters']=G
    lb2,_=cl_lb(short,ev.entry.values); d['lb95_gross']=lb2
    d['sd_exspy']=float(exspy.std()); d['mde']=2.8*float(exspy.std())/np.sqrt(len(ev))
    d['win']=float((short>0).mean()); d['avg_win']=float(short[short>0].mean()) if (short>0).any() else None
    d['avg_loss']=float(short[short<=0].mean()) if (short<=0).any() else None
    res[v]=d
# coverage
T=pd.read_csv('nt_ticker_map.csv'); R=R.merge(T[['cik','category']],on='cik',how='left')
R['large']=R.category.fillna('').str.contains('Large')
priced_large=R[R.large & R.status.isin(['ok','illiquid','otc'])]
liq_rate=R[R.large & (R.status=='ok')].shape[0]/max(1,priced_large.shape[0])
miss_large=int((R.large & R.status.isin(['no_price','short_history'])).sum())
est_missing=miss_large*liq_rate
nok=int((R.status=='ok').sum())
res['coverage']=dict(ok=nok,large_missing=miss_large,liq_rate_large=liq_rate,est_missing_liquid=est_missing,coverage_est=nok/(nok+est_missing),
    no_price=int((R.status=='no_price').sum()), status=R.status.value_counts().to_dict())
# loser bound: missing liquid assigned short return -100%
g=ok.short.mean(); res['coverage']['loser_bound_NT1']=(nok*g + est_missing*(-1.0))/(nok+est_missing)
gx=ok.exspy.mean(); res['coverage']['loser_bound_NT1_exspy']=(nok*gx + est_missing*(-1.0))/(nok+est_missing)
json.dump(res,open('nt_results.json','w'),indent=1,default=float)
print(json.dumps(res,indent=1,default=float))
