import pandas as pd, numpy as np
p=pd.read_parquet('../survfree-data/prices.parquet', columns=['date','ticker','close','stock_splits','source','dividends'])
m=pd.read_parquet('../survfree-data/members.parquet')
mem_t=set(m[(m.date>='2004-06-01')&(m.date<='2016-06-30')].ticker)
p=p[(p.date>='2004-01-01')&(p.date<='2016-12-31')].sort_values(['ticker','date'])
q=p[p.ticker.isin(mem_t)]
print('rows for member labels',len(q),'of',len(p))
s=q[q.stock_splits>=1.4999]
print('flag>=1.5 any day', len(s), s.groupby(s.date.dt.year).size().to_dict())
# dividend events unusual
print('dividends>0 rows', (q.dividends>0).sum())
