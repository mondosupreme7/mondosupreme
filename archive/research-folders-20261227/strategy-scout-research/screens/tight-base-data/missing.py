
import pandas as pd
p=pd.read_csv('../data/prices_1y.csv',parse_dates=['date']); p['date']=pd.to_datetime(p['date'].astype(str).str[:10])
u=pd.read_csv('universe_2to50.csv'); u['sym']=u.ticker.str.replace('.','-',regex=False)
last=p.groupby('sym').date.agg(['max','min','count'])
for s in u.sym:
    if s not in last.index: print(s,'ABSENT', u[u.sym==s].company.values[0]); continue
    r=last.loc[s]
    if r['max']!=pd.Timestamp('2026-12-24') or r['count']<200:
        print(s, r['max'].date(), r['min'].date(), r['count'], u[u.sym==s].company.values[0])
