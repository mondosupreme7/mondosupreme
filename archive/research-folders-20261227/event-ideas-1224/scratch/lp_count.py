# count-only: monthly formation coverage of Lazy Prices scores among PIT S&P 500 members
import pandas as pd, numpy as np
P=pd.read_csv('lp_pairs.csv',parse_dates=['fdate','rdate'])
S=pd.read_csv('lp_sims.csv').drop_duplicates(['cik','acc'])
P=P.merge(S[['cik','acc','sim','na']],on=['cik','acc'],how='left')
P['accept_et']=pd.to_datetime(P.accept,utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
M=pd.read_csv('label_cik_all.csv')
mem=pd.read_parquet('../../survfree-data/members.parquet'); mem=mem[(mem.date>='2005-01-01')&(mem.date<='2015-12-31')]
# month-end snapshots: last snapshot date in each month
snaps=mem.groupby(mem.date.dt.to_period('M')).date.max()
rows=[]
for per,d in snaps.items():
    ms=mem[mem.date==d].merge(M[['label','cik']],left_on='ticker',right_on='label',how='left')
    # score known: latest filing accepted before formation date d (acceptance before d 00:00 -> strictly before day d; use accept < d+? formation at close of d, so accept <= d 16:00)
    cut=d+pd.Timedelta(hours=16)
    av=P[(P.accept_et<=cut)&(P.accept_et>=cut-pd.Timedelta(days=135))&(P.na>=200)]
    av=av.sort_values('accept_et').groupby('cik').tail(1)
    n=ms.cik.isin(set(av.cik)).sum()
    rows.append((str(per),len(ms),int(ms.cik.notna().sum()),int(n)))
C=pd.DataFrame(rows,columns=['month','members','with_cik','with_score'])
C['cov']=C.with_score/C.members
print(C.to_string())
print(C['cov'].describe())
C.to_csv('lp_coverage_count.csv',index=False)
