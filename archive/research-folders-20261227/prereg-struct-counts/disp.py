import pandas as pd, numpy as np
p=pd.read_pickle('/workspace/lowvol/data/panel.pkl')
CL=p['CL'].copy(); CL.index=pd.to_datetime(CL.index)
spy=CL['SPY']
H=pd.read_csv('/workspace/stock-trader/dojidad-count/sp500_hist.csv'); H['date']=pd.to_datetime(H.date); H=H.sort_values('date')
cal=CL.index
me = pd.Series(cal, index=cal).groupby(cal.to_period('M')).max()
me=[pd.Timestamp(d) for d in me.values if pd.Timestamp('2015-12-01')<=pd.Timestamp(d)<=pd.Timestamp('2026-11-30')]
rng=np.random.default_rng(0)
out=[]
for hold in [63,126,252]:
  for K in [20,30,40]:
    tes=[]; sds=[]
    for d in me:
        i=cal.get_loc(d)
        if i+hold>=len(cal): continue
        d1=cal[i+hold]
        j=np.searchsorted(H.date.values, np.datetime64(d), side='right')-1
        mem=[t for t in H.tickers.iloc[j].split(',') if t in CL.columns]
        a=CL.loc[d, mem]; b=CL.loc[d1, mem]
        r=(b/a-1).dropna()
        ex=r-(spy.loc[d1]/spy.loc[d]-1)
        sds.append(ex.std())
        vals=[ex.sample(K, random_state=int(rng.integers(1e9))).mean() for _ in range(20)]
        tes.append(np.std(vals))
    per_year=252/hold
    print(f'hold {hold}d K {K}: median single-stock excess SD {100*np.median(sds):.1f}%  median random-portfolio excess SD {100*np.median(tes):.2f}%  -> annualized TE approx {100*np.median(tes)*np.sqrt(per_year):.1f}%')
