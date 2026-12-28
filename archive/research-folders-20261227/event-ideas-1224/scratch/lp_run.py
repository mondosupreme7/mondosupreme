import pandas as pd, numpy as np, json
CUT=pd.Timestamp('2015-12-31')
p=pd.read_parquet('../../survfree-data/prices.parquet',columns=['date','ticker','adj_close'],filters=[('date','<=',CUT),('date','>=',pd.Timestamp('2004-06-01'))])
assert p.date.max()<=CUT
spy=p[p.ticker=='SPY'].set_index('date').adj_close.sort_index(); cal=spy.index; T=len(cal)
piv=p[p.ticker!='SPY'].pivot_table(index='date',columns='ticker',values='adj_close',aggfunc='last').reindex(cal)
iv=pd.read_parquet('../../survfree-data/membership_intervals.parquet')
labs=sorted(set(iv.ticker)&set(piv.columns)); piv=piv[labs]; ix={t:i for i,t in enumerate(labs)}
C=piv.values.astype(float).T; Nn=len(labs)
M=np.zeros((Nn,T),bool)
for t,a,b in zip(iv.ticker,iv.start,iv.end):
    if t not in ix: continue
    j0=int(cal.searchsorted(a)); j1=T if pd.isna(b) else int(cal.searchsorted(b))
    if j1>j0: M[ix[t],j0:j1]=True
S=spy.values
MP=pd.read_csv('label_cik_all.csv'); lab2cik=dict(zip(MP.label,MP.cik))
P=pd.read_csv('lp_pairs.csv')
Sm=pd.read_csv('lp_sims.csv').drop_duplicates(['cik','acc'])
P=P.merge(Sm[['cik','acc','sim','na','nb']],on=['cik','acc'],how='left')
P['acc_et']=pd.to_datetime(P.accept,utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
P=P[(P.na>=200)&(P.nb>=200)&P.sim.notna()]
# month ends
cal_s=pd.Series(cal,index=cal)
me=cal_s.groupby(cal.to_period('M')).max()
forms=[d for d in me.values if pd.Timestamp('2005-01-01')<=d<=pd.Timestamp('2015-09-30')]
rng=np.random.default_rng(20261224)
def last_close_ret(i,j0,j1):
    a=C[i,j0]
    if np.isnan(a) or a<=0: return np.nan
    seg=C[i,j0:j1+1]; ok=np.where(~np.isnan(seg)&(seg>0))[0]
    return seg[ok[-1]]/a-1
rows=[]; covrows=[]
for f in forms:
    f=pd.Timestamp(f); j0=int(cal.get_loc(f))
    # exit: last trading day of month f+3
    per=(f.to_period('M')+3); j1=int(cal.get_loc(pd.Timestamp(me[per])))
    mem=np.where(M[:,j0])[0]
    cut=f+pd.Timedelta(hours=16)
    av=P[(P.acc_et<=cut)&(P.acc_et>=cut-pd.Timedelta(days=135))].sort_values('acc_et').groupby('cik').tail(1)
    sc=dict(zip(av.cik,av.sim))
    uni=[]
    for i in mem:
        c=lab2cik.get(labs[i])
        if c is not None and c in sc and not np.isnan(C[i,j0]) and C[i,j0]>0: uni.append((i,sc[c]))
    covrows.append((f,len(mem),len(uni)))
    U=pd.DataFrame(uni,columns=['i','sim']).sort_values(['sim','i'])
    n=len(U); q=n//5
    ch=U.i.values[:q]; nc=U.i.values[-q:]
    ret={i:last_close_ret(i,j0,j1) for i in mem}
    ew=np.nanmean([ret[i] for i in mem])
    spyr=S[j1]/S[j0]-1
    L=np.nanmean([ret[i] for i in nc]); Sh=np.nanmean([ret[i] for i in ch])
    ids=U.i.values
    c1=[];c2=[]
    for d in range(500):
        a=rng.choice(ids,q,replace=False); b=rng.choice(ids,q,replace=False)
        c1.append(np.nanmean([ret[i] for i in a])-np.nanmean([ret[i] for i in b]))
        c2.append(np.nanmean([ret[i] for i in a])-ew)
    rows.append(dict(f=f,exit=cal[j1],n=n,q=q,long=L,short=Sh,ls=L-Sh,ew=ew,spy=spyr,lo_ew=L-ew,lo_spy=L-spyr,
        c1=np.array(c1),c2=np.array(c2)))
R=pd.DataFrame(rows)
R.drop(columns=['c1','c2']).to_csv('lp_cohorts.csv',index=False)
np.save('lp_ctrl1.npy',np.vstack(R.c1.values)); np.save('lp_ctrl2.npy',np.vstack(R.c2.values))
pd.DataFrame(covrows,columns=['f','members','scored']).to_csv('lp_cov.csv',index=False)
print('cohorts',len(R))
