import pandas as pd, numpy as np
M=pd.read_csv('data/members_dev.csv')
C=pd.read_pickle('data/cands.pkl')
F=pd.read_parquet('data/facts_annual.parquet')
M=M.merge(C[['label','company','nc','tc','all']],on=['label','company'],how='left')
# manual overrides (label, company) -> cik
man={}
rev=F[F.kind=='rev']; rd=F[F.kind=='rd']
by_rev={c:g for c,g in rev.groupby('cik')}
by_rd={c:g for c,g in rd.groupby('cik')}
def has_rev(c,d):
    g=by_rev.get(c)
    if g is None: return False
    g=g[(g.filed<d)&(g.end>=d-pd.Timedelta(days=550))&(g.val>0)]
    return len(g)>0
def has_rd(c,d):
    g=by_rd.get(c)
    if g is None: return False
    g=g[(g.filed<d)&(g.end>=d-pd.Timedelta(days=550))]
    return len(g)>0
out=[]
for _,r in M.iterrows():
    d=pd.Timestamp(r.reb_date)
    cands=list(r['all']) if isinstance(r['all'],(list,np.ndarray)) else []
    ub_rev=any(has_rev(c,d) for c in cands)
    ub_rd=any(has_rd(c,d) for c in cands)
    out.append((r.reb_year,r.label,r.company,len(cands),ub_rev,ub_rd))
O=pd.DataFrame(out,columns=['reb_year','label','company','ncand','ub_rev','ub_rd'])
O.to_csv('data/cov_upper.csv',index=False)
t=O.groupby('reb_year').agg(n=('label','size'),nocand=('ncand',lambda s:(s==0).sum()),ub_rev=('ub_rev','mean'),ub_rd=('ub_rd','mean'))
print(t.to_string())
for yrs,lab in [((2005,2015),'2005-15'),((2009,2015),'2009-15'),((2010,2015),'2010-15'),((2011,2015),'2011-15')]:
    s=O[(O.reb_year>=yrs[0])&(O.reb_year<=yrs[1])]
    print(lab,'upper-bound revenue coverage %.2f%%, with R&D tag %.2f%%, n=%d, no-candidate rows=%d'%(100*s.ub_rev.mean(),100*s.ub_rd.mean(),len(s),(s.ncand==0).sum()))
