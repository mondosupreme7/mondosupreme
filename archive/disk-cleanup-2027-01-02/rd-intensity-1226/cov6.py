import pandas as pd, numpy as np
M=pd.read_csv('data/assigned2.csv')
M.loc[M.label=='DNB','cik2']=30419
M.loc[(M.label=='NE-202102'),'cik2']=1458891
F=pd.read_parquet('data/facts_annual.parquet')
X=pd.read_parquet('data/rev_extra.parquet')
std=F[(F.kind=='rev')&(F.val>0)]
extra=X[(X.val>0)&(~X.tag.str.contains('Expense|Breakage|Recognition'))]
rd=F[F.kind=='rd']
def idx(df):
    o={}
    for c,g in df.groupby('cik'):
        g=g.sort_values('filed'); o[c]=(g.filed.values,g.end.values)
    return o
S=idx(std); E=idx(pd.concat([std,extra])); R=idx(rd)
def has(I,c,d):
    if pd.isna(c): return False
    t=I.get(int(c))
    if t is None: return False
    f,e=t
    d=np.datetime64(d)
    return bool(((f<d)&(e>=d-np.timedelta64(550,'D'))).any())
M['std2']=[has(S,c,pd.Timestamp(d)) for c,d in zip(M.cik2,M.reb_date)]
M['rev2']=[has(E,c,pd.Timestamp(d)) for c,d in zip(M.cik2,M.reb_date)]
M['rd2']=[has(R,c,pd.Timestamp(d)) for c,d in zip(M.cik2,M.reb_date)]
M.to_csv('data/cov_final.csv',index=False)
t=M.groupby('reb_year').agg(n=('label','size'),std_rev=('std2','mean'),rev_incl_industry=('rev2','mean'),rd_tag=('rd2','mean'),ub_filing=('ub_any','mean'))
print((t*[1,100,100,100,100]).round(2).to_string())
res={}
for a,b in [(2005,2015),(2009,2015),(2010,2015),(2011,2015),(2012,2015)]:
    s=M[(M.reb_year>=a)&(M.reb_year<=b)]
    res[f'{a}-{b}']=dict(n=len(s),std=round(100*s.std2.mean(),2),rev=round(100*s.rev2.mean(),2),rd=round(100*s.rd2.mean(),2),ub=round(100*s.ub_any.mean(),2))
    print(a,b,res[f'{a}-{b}'])
for y in range(2010,2016):
    s=M[(M.reb_year==y)&(~M.rev2)]
    print(y,'no usable revenue:',sorted(s.label))
import json; json.dump(res,open('data/coverage_summary.json','w'),indent=1)
