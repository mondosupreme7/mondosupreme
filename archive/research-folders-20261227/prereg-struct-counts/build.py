import pandas as pd, numpy as np
S=pd.read_pickle('subs.pkl'); T=pd.read_pickle('trans.pkl'); O=pd.read_pickle('owners.pkl')
S['fd']=pd.to_datetime(S.FILING_DATE, format='%d-%b-%Y')
P=T[T.TRANS_CODE=='P'].merge(S,on='ACCESSION_NUMBER')
P=P[P.DOCUMENT_TYPE.isin(['4','4/A'])].copy()
P['tk']=P.ISSUERTRADINGSYMBOL.str.upper().str.strip().str.replace('.','-')
P['td']=pd.to_datetime(P.TRANS_DATE, format='%d-%b-%Y', errors='coerce')
P['sh']=pd.to_numeric(P.TRANS_SHARES,errors='coerce'); P['px']=pd.to_numeric(P.TRANS_PRICEPERSHARE,errors='coerce')
P['val']=P.sh*P.px
Og=O.groupby('ACCESSION_NUMBER').agg(n_own=('RPTOWNERCIK','nunique'), rel=('RPTOWNER_RELATIONSHIP', lambda s: '|'.join(sorted(set(s.dropna())))), ocik=('RPTOWNERCIK','first')).reset_index()
P=P.merge(Og,on='ACCESSION_NUMBER',how='left')
H=pd.read_csv('/workspace/stock-trader/dojidad-count/sp500_hist.csv'); H['date']=pd.to_datetime(H.date)
H=H.sort_values('date')
idx=np.searchsorted(H.date.values, P.fd.values, side='right')-1
sets=[set(x.replace('.','-') for x in t.split(',')) for t in H.tickers]
P['member']=[ (i>=0) and (tk in sets[i]) for i,tk in zip(idx,P.tk)]
M=P[P.member].copy()
print('PIT member P rows', len(M), 'filings', M.ACCESSION_NUMBER.nunique())
print('acq code', M.TRANS_ACQUIRED_DISP_CD.value_counts().to_dict())
print('price missing', M.px.isna().mean(), (M.px==0).mean())
M['lag']=(M.fd-M.td).dt.days
print(M.lag.describe())
M.to_pickle('member_purchases.pkl')
