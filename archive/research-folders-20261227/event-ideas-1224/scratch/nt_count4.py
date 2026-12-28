# count-only
import pandas as pd
D=pd.read_csv('nt_all.csv',parse_dates=['date']).sort_values(['cik','date'])
D['prev']=D.groupby('cik').date.shift(1)
T=pd.read_csv('nt_cik_tickers.csv')
D=D.merge(T,on='cik',how='left')
d=D[(D.date>='2005-01-01')&(D.date<='2015-12-31')].copy()
d['first']=d.prev.isna()
d['gap365']=d.prev.isna()|((d.date-d.prev).dt.days>365)
d['hast']=d.tickers.fillna('')!=''
d['listed']=d.exchanges.fillna('').str.contains('NYSE|Nasdaq|NYSE Arca|NYSE MKT|NYSE American|BATS|CBOE')
for k in ['first','gap365']:
    x=d[d[k]]
    print(k,'events',len(x),'with current ticker',x.hast.sum(),'listed exch',x.listed.sum())
    print(x[x.hast].exchanges.value_counts().head(6).to_dict())
M=pd.read_csv('label_cik_all.csv')
print('sp-mapped ciks among first', d[d['first']&d.cik.isin(set(M.cik))].shape[0])
