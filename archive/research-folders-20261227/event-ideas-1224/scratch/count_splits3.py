# count-only pass, idea 1: forward splits >=1.5 with S&P 500 membership (intervals, end exclusive)
import pandas as pd, numpy as np
CUT=pd.Timestamp('2015-12-31')
p=pd.read_parquet('../survfree-data/prices.parquet', columns=['date','ticker','close','stock_splits','source'], filters=[('date','<=',CUT),('date','>=',pd.Timestamp('2004-01-01'))])
assert p.date.max()<=CUT
iv=pd.read_parquet('../survfree-data/membership_intervals.parquet')
s=p[(p.stock_splits>=1.4999)&(p.ticker!='SPY')].copy()
def ismem(t,d):
    x=iv[iv.ticker==t]
    return bool(((x.start<=d)&(x.end.isna()|(x.end>d))).any())
s['mem']=[ismem(t,d) for t,d in zip(s.ticker,s.date)]
s['yr']=s.date.dt.year
print(s.groupby(['yr','mem']).size().unstack())
d=s[s.mem & (s.date>='2005-01-01')]
print('dev member splits >=1.5 (effective 2005-2015):',len(d))
print(d.stock_splits.round(3).value_counts().to_dict())
print(d[['date','ticker','stock_splits','source']].sort_values('date').to_string())
d.to_csv('scratch/split_events_count.csv',index=False)
