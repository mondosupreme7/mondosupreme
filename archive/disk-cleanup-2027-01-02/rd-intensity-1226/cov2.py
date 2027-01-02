import pandas as pd, numpy as np
M=pd.read_csv('data/members_dev.csv')
C=pd.read_pickle('data/cands.pkl')
M=M.merge(C[['label','company','all']],on=['label','company'],how='left')
A=pd.read_parquet('data/any_annual_filing.parquet')
by={c:np.sort(g.filed.values) for c,g in A.groupby('cik')}
def has(c,d):
    f=by.get(c)
    if f is None: return False
    d=np.datetime64(d)
    return ((f<d)&(f>=d-np.timedelta64(550,'D'))).any()
O=pd.read_csv('data/cov_upper.csv')
ub=[]
for _,r in M.iterrows():
    d=pd.Timestamp(r.reb_date)
    cands=list(r['all']) if isinstance(r['all'],(list,np.ndarray)) else []
    ub.append(any(has(int(c),d) for c in cands))
O['ub_anyfiling']=ub
O.to_csv('data/cov_upper.csv',index=False)
print(O.groupby('reb_year').agg(n=('label','size'),ub_rev=('ub_rev','mean'),ub_any=('ub_anyfiling','mean')).to_string())
for a,b in [(2005,2015),(2009,2015),(2010,2015),(2011,2015),(2012,2015)]:
    s=O[(O.reb_year>=a)&(O.reb_year<=b)]
    print(f'{a}-{b}: upper bound any XBRL annual filing {100*s.ub_anyfiling.mean():.2f}%  std-revenue {100*s.ub_rev.mean():.2f}%  n={len(s)}')
