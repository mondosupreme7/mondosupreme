import pandas as pd
M=pd.read_csv('data/cov_assigned.csv')
A=pd.read_parquet('data/any_annual_filing.parquet')
first=A.groupby('cik').filed.min()
s=M[(M.reb_year>=2010)&(M.ub_any)&(~M.any_rev)]
for (lab,comp),g in s.groupby(['label','company']):
    c=g.cik.iloc[0]
    cands=set()
    for col in ['nc','tc']:
        v=g[col].iloc[0]
        try: cands|=set(int(x) for x in eval(v))
        except: pass
    info=[(x, str(first.get(x).date()) if x in first.index else '-') for x in sorted(cands)]
    print(lab,'|',comp,'| cik',c,'| yrs',sorted(g.reb_year),'| cands',info)
