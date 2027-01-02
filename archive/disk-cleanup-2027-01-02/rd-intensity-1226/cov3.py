import pandas as pd, numpy as np
M=pd.read_csv('data/members_dev.csv')
C=pd.read_pickle('data/cands.pkl')
M=M.merge(C[['label','company','all']],on=['label','company'],how='left')
fix={'GOOGL':[1288776],'DXC':[23082],'VTRS':[69499],'WBA':[104207,1618921],'SKYD':[813828],'VIAV':[912093],'HNZ-201306':[46640]}
A=pd.read_parquet('data/any_annual_filing.parquet')
by={c:np.sort(g.filed.values) for c,g in A.groupby('cik')}
def has(c,d):
    f=by.get(c)
    if f is None: return False
    d=np.datetime64(d)
    return bool(((f<d)&(f>=d-np.timedelta64(550,'D'))).any())
ub=[]
for _,r in M.iterrows():
    d=pd.Timestamp(r.reb_date)
    cands=set(int(c) for c in r['all']) if isinstance(r['all'],(list,np.ndarray)) else set()
    cands|=set(fix.get(r.label,[]))
    ub.append(any(has(c,d) for c in cands))
M['ub_any']=ub
M.to_csv('data/cov_upper_fixed.csv',index=False)
print(M.groupby('reb_year').ub_any.agg(['size','mean']).to_string())
for a,b in [(2005,2015),(2009,2015),(2010,2015),(2011,2015),(2012,2015)]:
    s=M[(M.reb_year>=a)&(M.reb_year<=b)]
    print(f'{a}-{b}: upper bound XBRL annual filing coverage {100*s.ub_any.mean():.2f}% n={len(s)} missing={int((~s.ub_any).sum())}')
for y in range(2011,2016):
    s=M[(M.reb_year==y)&(~M.ub_any)]
    print(y, sorted(s.label))
