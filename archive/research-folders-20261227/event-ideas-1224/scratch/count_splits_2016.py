# COUNT ONLY of 2016+ forward splits (no returns computed). Same classification as dev.
import pandas as pd, numpy as np
p=pd.read_parquet('../../survfree-data/prices.parquet', columns=['date','ticker','close','adj_close','stock_splits','source'])
iv=pd.read_parquet('../../survfree-data/membership_intervals.parquet')
s=p[(p.stock_splits>=1.4999)&(p.ticker!='SPY')&(p.date>='2016-01-01')].copy()
def ismem(t,d):
    x=iv[iv.ticker==t]
    return bool(((x.start<=d)&(x.end.isna()|(x.end>d))).any())
s['mem']=[ismem(t,d) for t,d in zip(s.ticker,s.date)]
s=s[s.mem].sort_values(['ticker','date'])
pp=p.sort_values(['ticker','date'])
out=[]
for t,dt,r,src in zip(s.ticker,s.date,s.stock_splits,s.source):
    x=pp[pp.ticker==t].reset_index(drop=True); k=x.index[x.date==dt][0]
    a0=x.adj_close[k-1]/x.close[k-1]; a1=x.adj_close[k]/x.close[k]
    adjfac=a1/a0
    spin=(src=='yahoo') and ((abs(adjfac-1)>0.003) or (abs(r-round(r))>0.005 and abs(adjfac-1)<=0.003 and abs(r-round(r))>0.005))
    out.append((dt.date(),t,round(r,3),round(adjfac,3),src,spin))
o=pd.DataFrame(out,columns=['date','ticker','flag','adjfac','source','spin_like'])
o['year']=pd.to_datetime(o.date).dt.year
print(o.groupby(['year','spin_like']).size().unstack(fill_value=0))
print('member split flags 2016+:',len(o),'spin-like',int(o.spin_like.sum()),'forward splits',int((~o.spin_like).sum()))
print(o[o.spin_like][['date','ticker','flag','adjfac']].to_string())
print('max date', p.date.max())
o.to_csv('split_events_2016plus_count.csv',index=False)
