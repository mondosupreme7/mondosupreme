# count-only: pair each 10-K/10-Q with same-form filing with report date 330-400 days earlier; compute cosine similarity
import pandas as pd, numpy as np, gzip, os, re, collections, math, json, sys
F=pd.read_csv('filings_all.csv',parse_dates=['fdate','rdate'])
F['form2']=F.form.replace({'10-K405':'10-K','10-KT':'10-K'})
F=F.sort_values(['cik','rdate'])
pairs=[]
for (c,fm),g in F.groupby(['cik','form2']):
    g=g.sort_values('rdate').reset_index(drop=True)
    for i,r in g.iterrows():
        if pd.isna(r.rdate): continue
        prev=g[(g.rdate<=r.rdate-pd.Timedelta(days=330))&(g.rdate>=r.rdate-pd.Timedelta(days=400))]
        if len(prev)==0: continue
        p=prev.iloc[-1]
        pairs.append((c,fm,r.acc,r.fdate,r.rdate,r.accept,p.acc,p.rdate))
P=pd.DataFrame(pairs,columns=['cik','form','acc','fdate','rdate','accept','pacc','prdate'])
print('pairs',len(P), P.groupby('form').size().to_dict())
P.to_csv('lp_pairs.csv',index=False)
