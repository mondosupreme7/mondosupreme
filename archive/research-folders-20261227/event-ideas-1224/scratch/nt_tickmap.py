# count-only ticker mapping for NT CIKs
import pandas as pd, os, re
T=pd.read_csv('nt_cik_tickers.csv')
I=pd.read_pickle('/workspace/prereg-struct-counts/subs.pkl')
I['cik']=I.ISSUERCIK.astype(int)
I['sym']=I.ISSUERTRADINGSYMBOL.astype(str).str.upper().str.strip()
I=I[I.sym.str.match(r'^[A-Z]{1,5}$')]
ins=I.groupby('cik').sym.agg(lambda s: s.value_counts().index[0])
L=pd.read_csv('label_cik_all.csv')
lab=L.groupby('cik').label.first()
K='/workspace/strategy-scout-research/sources/delisted/kaggle_huge/Stocks'
kg=set(f[:-7].upper() for f in os.listdir(K) if f.endswith('.us.txt'))
T['sub_t']=T.tickers.fillna('').str.split('|').str[0].str.upper()
T['ins_t']=T.cik.map(ins)
T['lab']=T.cik.map(lab)
T['t']=T.sub_t.where(T.sub_t!='', T.ins_t)
T['t']=T.t.fillna(T.lab)
T['in_kaggle']=T.t.isin(kg)
T.to_csv('nt_ticker_map.csv',index=False)
print('ciks',len(T),'sub',(T.sub_t!='').sum(),'insider',T.ins_t.notna().sum(),'any ticker',T.t.notna().sum(),'in kaggle',T.in_kaggle.sum())
D=pd.read_csv('nt_all.csv',parse_dates=['date']).sort_values(['cik','date'])
D['prev']=D.groupby('cik').date.shift(1)
d=D[(D.date>='2005-01-01')&(D.date<='2015-12-31')&D.prev.isna()].merge(T[['cik','t','in_kaggle','lab']],on='cik')
print('first-time dev',len(d),'with ticker',d.t.notna().sum(),'ticker in kaggle',d.in_kaggle.sum(),'sp label',d.lab.notna().sum())
