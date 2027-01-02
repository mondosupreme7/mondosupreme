import pandas as pd
M=pd.read_csv('data/cov_assigned.csv')
cf=pd.read_csv('data/cf_names.csv'); cfn=dict(zip(cf.cik,cf.name))
A=pd.read_parquet('data/any_annual_filing.parquet')
for lab in ['BKR','DNB','DOW-201708','GS','ICE','LIN','LLL','OKE','PCG','PCL-201602','PRGO','SUN-201210','LM','ESRX-201812','NWSA','AMG','LYB','XOM','PLD','NE-202102','CEG-201203']:
    s=M[M.label==lab]
    c=s.cik.iloc[-1]
    fl=sorted(A[A.cik==c].filed.dt.date.astype(str))[:2] if pd.notna(c) else []
    print(lab,'|',s.company.iloc[-1],'|',c, cfn.get(c),'|',s.how.iloc[-1],'| first annual',fl,'| rev yrs', sorted(s[s.any_rev].reb_year.tolist()), '| filing ub', sorted(s[s.ub_any].reb_year.tolist()))
