import pandas as pd, numpy as np
M=pd.read_csv('data/cov_assigned.csv')
A=pd.read_parquet('data/any_annual_filing.parquet')
by={c:np.sort(g.filed.values) for c,g in A.groupby('cik')}
def hasf(c,d):
    if pd.isna(c): return False
    f=by.get(int(c))
    if f is None: return False
    d=np.datetime64(d)
    return bool(((f<d)&(f>=d-np.timedelta64(550,'D'))).any())
new=[]; note=[]
for _,r in M.iterrows():
    d=pd.Timestamp(r.reb_date)
    c=r.cik
    if hasf(c,d):
        new.append(c); note.append('keep'); continue
    cands=set()
    for col in ['nc','tc']:
        try: cands|=set(int(x) for x in eval(r[col]))
        except: pass
    w=[x for x in cands if hasf(x,d)]
    if len(w)==1:
        new.append(w[0]); note.append('switch')
    elif len(w)>1:
        new.append(w[0]); note.append('multi:'+','.join(map(str,sorted(w))))
    else:
        new.append(c); note.append('none')
M['cik2']=new; M['note']=note
print(M.note.str.split(':').str[0].value_counts())
sw=M[M.note.str.startswith('multi')|(M.note=='switch')].drop_duplicates(['label','cik2'])
print(sw[['label','company','cik','cik2','note']].to_string())
M.to_csv('data/assigned2.csv',index=False)
