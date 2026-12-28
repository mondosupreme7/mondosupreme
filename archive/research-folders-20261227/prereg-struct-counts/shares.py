import pandas as pd, numpy as np, glob, os
subs=[]; nums=[]
for d in sorted(glob.glob('fsds/ex/*')):
    s=pd.read_csv(d+'/sub.txt', sep='\t', dtype=str, usecols=['adsh','cik','form','period','filed','accepted'], quoting=3)
    s['q']=os.path.basename(d)
    subs.append(s)
    n=pd.read_csv(d+'/num_sel.txt', sep='\t', dtype=str, quoting=3)
    nums.append(n)
S=pd.concat(subs); N=pd.concat(nums)
print(len(S), len(N)); print(S.form.value_counts().head(8).to_dict()); print(N.tag.value_counts().to_dict())
S.to_pickle('fsds_sub.pkl'); N.to_pickle('fsds_num.pkl')
