import pandas as pd, glob, json
S=pd.read_pickle('subs.pkl')
S['tk']=S.ISSUERTRADINGSYMBOL.str.upper().str.strip().str.replace('.','-')
S['cik']=pd.to_numeric(S.ISSUERCIK, errors='coerce')
m=S.dropna(subset=['tk','cik']).groupby(['tk','cik']).size().reset_index(name='n')
# also from fsds? no ticker there
H=pd.read_csv('/workspace/stock-trader/dojidad-count/sp500_hist.csv')
ever=set()
for _,r in H[H.date>='2013-01-01'].iterrows(): ever|={t.replace('.','-') for t in r.tickers.split(',')}
mm=m[m.tk.isin(ever)]
cov=set(mm.tk)
print('ever members', len(ever), 'mapped via form4', len(cov))
print('unmapped', sorted(ever-cov))
mm.to_pickle('tk_cik.pkl')
