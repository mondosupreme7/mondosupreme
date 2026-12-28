# count-only: NT filings whose CIK maps to ANY priced label (incl. non-member labels), dev window
import pandas as pd
D=pd.read_csv('nt_all.csv',parse_dates=['date'])
M=pd.read_csv('label_cik_all.csv'); print(M.columns.tolist(), len(M))
p=pd.read_parquet('../../survfree-data/prices.parquet',columns=['ticker'],filters=[('date','>=',pd.Timestamp('2004-01-01')),('date','<=',pd.Timestamp('2016-03-31'))])
priced=set(p.ticker)
X=D[D.cik.isin(set(M.cik))].copy()
X['labels']=X.cik.map(M.groupby('cik').label.apply(lambda s: [l for l in s if l in priced]))
X=X[X.labels.map(len)>0].sort_values(['cik','date'])
X['prev']=X.groupby('cik').date.shift(1)
dev=X[(X.date>='2005-01-01')&(X.date<='2015-12-31')]
print('priced-label NT dev',len(dev),'first ever',dev.prev.isna().sum(),'no NT prior 365d',(dev.prev.isna()|((dev.date-dev.prev).dt.days>365)).sum())
