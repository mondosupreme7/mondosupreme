import pandas as pd, numpy as np
M=pd.read_csv('data/assigned.csv')
F=pd.read_parquet('data/facts_annual.parquet')
X=pd.read_parquet('data/rev_extra.parquet')
std=F[(F.kind=='rev')&(F.val>0)]
extra=X[(X.val>0)&(~X.tag.str.contains('Expense|Breakage|Recognition'))]
rd=F[F.kind=='rd']
def idx(df):
    return {c:(np.sort(g.filed.values), g.end.values[np.argsort(g.filed.values)]) for c,g in df.groupby('cik')}
S=idx(std); E=idx(pd.concat([std,extra])); R=idx(rd)
def has(I,c,d):
    if pd.isna(c): return False
    t=I.get(int(c))
    if t is None: return False
    f,e=t
    d=np.datetime64(d)
    return bool(((f<d)&(e>=d-np.timedelta64(550,'D'))).any())
M['std']=[has(S,c,pd.Timestamp(d)) for c,d in zip(M.cik,M.reb_date)]
M['any_rev']=[has(E,c,pd.Timestamp(d)) for c,d in zip(M.cik,M.reb_date)]
M['rd']=[has(R,c,pd.Timestamp(d)) for c,d in zip(M.cik,M.reb_date)]
U=pd.read_csv('data/cov_upper_fixed.csv')
M['ub_any']=U.ub_any.values
M.to_csv('data/cov_assigned.csv',index=False)
t=M.groupby('reb_year').agg(n=('label','size'),std_rev=('std','mean'),any_rev=('any_rev','mean'),rd_tag=('rd','mean'),ub_filing=('ub_any','mean'))
print((t*[1,100,100,100,100]).round(2).to_string())
for a,b in [(2005,2015),(2009,2015),(2010,2015),(2011,2015),(2012,2015)]:
    s=M[(M.reb_year>=a)&(M.reb_year<=b)]
    print(a,b,'std %.2f anyrev %.2f rd %.2f ub %.2f n %d'%(100*s['std'].mean(),100*s.any_rev.mean(),100*s.rd.mean(),100*s.ub_any.mean(),len(s)))
for y in range(2010,2016):
    s=M[(M.reb_year==y)&(~M.any_rev)]
    print(y,'no usable revenue:',sorted(s.label))
