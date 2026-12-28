import pandas as pd, numpy as np
D=pd.read_pickle('ni_panel.pkl')
p=pd.read_pickle('/workspace/lowvol/data/panel.pkl')
CL=p['CL'].copy(); CL.index=pd.to_datetime(CL.index)
spy=CL['SPY']
dates=sorted(D.date.unique())
rng=np.random.default_rng(1)
rows=[]
for i in range(len(dates)-1):
    d0,d1=dates[i],dates[i+1]
    x=D[D.date==d0]
    names=[t for t in x.tk if t in CL.columns and pd.notna(CL.at[d0,t]) and pd.notna(CL.at[d1,t])]
    r=(CL.loc[d1,names]/CL.loc[d0,names]-1)
    rs=spy.loc[d1]/spy.loc[d0]-1
    n=len(names); k=int(round(0.2*n))
    diffs=[]
    for _ in range(50):
        idx=rng.choice(n, k, replace=False)
        mask=np.ones(n,bool); mask[idx]=False
        diffs.append(r.values[mask].mean()-r.values.mean())
    rows.append((d1, np.std(diffs), r.mean(), rs, n))
T=pd.DataFrame(rows, columns=['date','sd_diff','ew','spy','n']).set_index('date')
for lab,a,b in [('2016-2026-11','2016','2026-12'),('dev','2016','2021'),('test','2021','2026-12')]:
    y=T[(T.index>=a)&(T.index<b)]
    sd=np.sqrt((y.sd_diff**2).mean())
    print(lab, 'months', len(y), 'monthly SD of (EW excl random 20% - EW all) %.3fpct'%(100*sd), 'annualized %.2fpct'%(100*sd*np.sqrt(12)), 'TE EW-all vs SPY %.2fpct'%(100*(y.ew-y.spy).std()*np.sqrt(12)))
