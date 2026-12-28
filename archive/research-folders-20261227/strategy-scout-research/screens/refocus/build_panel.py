import pandas as pd, numpy as np
a=pd.read_pickle('/workspace/pr389-guardrails/scratch/daily_sip_long.pkl')
b=pd.read_pickle('dead_daily_sip.pkl')
print('base', a.sym.nunique(), 'dead', b.sym.nunique(), 'overlap', len(set(a.sym)&set(b.sym)))
d=pd.concat([a,b], ignore_index=True)
d=d.drop_duplicates(['sym','date'])
d['date']=pd.to_datetime(d['date'])
d=d.sort_values(['sym','date']).reset_index(drop=True)
# split reused tickers: gap > 20 calendar days between consecutive bars
gap=d.groupby('sym').date.diff().dt.days
seg=(gap>20).groupby(d.sym).cumsum()
d['sid']=d.sym+'#'+seg.astype(int).astype(str)
print('rows',len(d),'syms',d.sym.nunique(),'series',d.sid.nunique())
d.to_pickle('panel_all.pkl')
