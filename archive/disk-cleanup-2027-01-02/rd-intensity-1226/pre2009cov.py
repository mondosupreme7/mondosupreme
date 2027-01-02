import pandas as pd, numpy as np
M=pd.read_csv('data/cov_final.csv')
K=pd.read_csv('data/pre2009_10k_index.csv',parse_dates=['filed'])
by={c:np.sort(g.filed.values) for c,g in K.groupby('cik')}
def has(c,d):
    f=by.get(int(c))
    if f is None: return False
    d=np.datetime64(d)
    return bool(((f<d)&(f>=d-np.timedelta64(550,'D'))).any())
ub=[]; asg=[]
for _,r in M.iterrows():
    d=pd.Timestamp(r.reb_date)
    cands=set()
    for col in ['nc','tc']:
        try: cands|=set(int(x) for x in eval(r[col]))
        except: pass
    for c in [r.cik, r.cik2]:
        if pd.notna(c): cands.add(int(c))
    ub.append(any(has(c,d) for c in cands))
    asg.append(has(r.cik2,d) if pd.notna(r.cik2) else False)
M['txt_ub']=ub; M['txt_assigned']=asg
M.to_csv('data/cov_final.csv',index=False)
t=M.groupby('reb_year').agg(n=('label','size'),txt_assigned=('txt_assigned','mean'),txt_ub=('txt_ub','mean'),xbrl_rev=('rev2','mean'))
print((t*[1,100,100,100]).round(2).to_string())
for y in range(2005,2010):
    s=M[(M.reb_year==y)&(~M.txt_ub)]
    print(y,'no 10-K/20-F in index for any candidate:',len(s),sorted(s.label)[:60])
