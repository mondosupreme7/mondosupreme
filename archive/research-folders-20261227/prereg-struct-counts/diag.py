import pandas as pd, numpy as np
S=pd.read_pickle('fsds_sub.pkl'); N=pd.read_pickle('fsds_num.pkl')
S=S[S.form.isin(['10-K','10-Q','10-K/A','10-Q/A','20-F','40-F'])].copy()
S['cik']=S.cik.astype(int); S['acc']=pd.to_datetime(S.accepted, errors='coerce'); S['per']=pd.to_datetime(S.period, format='%Y%m%d', errors='coerce')
t2c=pd.read_pickle('t2c.pkl')
H=pd.read_csv('/workspace/stock-trader/dojidad-count/sp500_hist.csv'); H['date']=pd.to_datetime(H.date)
mem=[t.replace('.','-') for t in H.sort_values('date').tickers.iloc[-1].split(',')]
ciks={t2c[t] for t in mem if t in t2c}
d=pd.Timestamp('2024-06-30')
for tag in ['CommonStockSharesOutstanding','WeightedAverageNumberOfDilutedSharesOutstanding']:
    X=N[(N.tag==tag)].merge(S[['adsh','cik','per','acc']], on='adsh')
    X=X[X.cik.isin(ciks) & (X.acc<d) & (X.acc>d-pd.Timedelta(days=400))]
    print(tag, 'ciks with any', X.cik.nunique(), 'of', len(ciks), 'rows', len(X), 'uoms', X.uom.value_counts().head(3).to_dict())
    print('  qtrs', X.qtrs.value_counts().to_dict())
# any tag shares
X=N[N.tag.str.contains('SharesOutstanding')].merge(S[['adsh','cik','acc']], on='adsh')
X=X[X.cik.isin(ciks) & (X.acc<d) & (X.acc>d-pd.Timedelta(days=400))]
print(X.groupby('tag').cik.nunique())
