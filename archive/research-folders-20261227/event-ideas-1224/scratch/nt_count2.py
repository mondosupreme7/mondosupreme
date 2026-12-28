# count-only: NT 10-K/10-Q by S&P 500 member CIKs, first-time definition
import pandas as pd, numpy as np
D=pd.read_csv('nt_all.csv',parse_dates=['date'])
M=pd.read_csv('label_cik_all.csv')
ciks=set(M.cik)
X=D[D.cik.isin(ciks)].sort_values(['cik','date']).copy()
print('NT filings by mapped S&P CIKs 2002-2015:',len(X), X.groupby(X.date.dt.year).size().to_dict())
# membership at filing date
iv=pd.read_parquet('../../survfree-data/membership_intervals.parquet')
c2l=M.groupby('cik').label.apply(list).to_dict()
def mem(c,d):
    for l in c2l.get(c,[]):
        x=iv[iv.ticker==l]
        if ((x.start<=d)&(x.end.isna()|(x.end>d))).any(): return l
    return None
X['label']=[mem(c,d) for c,d in zip(X.cik,X.date)]
X['prev']=X.groupby('cik').date.shift(1)
X['gap_days']=(X.date-X.prev).dt.days
dev=X[(X.date>='2005-01-01')&(X.date<='2015-12-31')]
m=dev[dev.label.notna()]
print('dev NT filings while S&P member:',len(m))
print(' first ever in 2002+ history:', m.prev.isna().sum())
print(' no NT in prior 365d:', (m.prev.isna()|(m.gap_days>365)).sum())
print(' no NT in prior 3y:', (m.prev.isna()|(m.gap_days>3*365)).sum())
print(m.groupby(m.date.dt.year).size().to_dict())
X.to_csv('nt_sp_ciks.csv',index=False)
