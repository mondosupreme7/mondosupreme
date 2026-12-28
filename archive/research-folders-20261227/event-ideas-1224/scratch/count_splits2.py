import pandas as pd, numpy as np
p=pd.read_parquet('../survfree-data/prices.parquet', columns=['date','ticker','close','stock_splits','source'])
m=pd.read_parquet('../survfree-data/members.parquet')
mm=set(zip(m.date.values,m.ticker.values))
p=p[(p.date>='2004-01-01')&(p.date<='2016-12-31')].sort_values(['ticker','date']).reset_index(drop=True)
p['mem']=[(d,t) in mm for d,t in zip(p.date.values,p.ticker.values)]
p['memnear']=p.groupby('ticker').mem.transform(lambda s: s.rolling(61,center=True,min_periods=1).max()).astype(bool)
s=p[p.stock_splits>=1.4999]
print(s.groupby([s.date.dt.year,'mem']).size().unstack())
print('near', s.groupby([s.date.dt.year,'memnear']).size().unstack())
# check members on split day for famous splits
for t,d in [('AAPL','2014-06-09'),('AAPL','2005-02-28'),('GOOG','2014-04-03'),('NVDA','2007-09-11')]:
    print(t,d, ((np.datetime64(d),t) in mm))
x=s[~s.mem & s.memnear]; print(x[['date','ticker','stock_splits','source']].to_string())
