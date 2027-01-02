import pandas as pd
A=pd.read_parquet('data/any_annual_filing.parquet')
F=pd.read_parquet('data/facts_annual.parquet')
X=pd.read_parquet('data/rev_extra.parquet')
M=pd.read_csv('data/cov_assigned.csv')
for c in [808362,30419,1059556,29915,936498,1056239,1039101,1039684,74154,75488,1004440,95304,849213,886982,1571949]:
    fl=sorted(A[A.cik==c].filed.dt.date.astype(str))
    rv=sorted(set(F[(F.cik==c)&(F.kind=='rev')].filed.dt.date.astype(str))|set(X[X.cik==c].filed.dt.date.astype(str)))
    print(c,'annual',fl[:3],fl[-1:] ,'rev',rv[:3])
for lab in ['DOW-201708','LLL','OKE','PCG','PCL-201602','BKR','DNB','LIN','CEG-201203','SUN-201210']:
    s=M[M.label==lab].iloc[0]
    print(lab, s.nc, s.tc, s.cik)
