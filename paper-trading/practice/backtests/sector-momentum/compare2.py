import sm_lib as L, pandas as pd, numpy as np
px,op,irx,bil=L.load_yahoo()
cash=L.tbill_daily(px.index, irx, bil, 'irx')
st=pd.read_csv('/workspace/backtest-rigor/monthly_returns_variants.csv',index_col=0,parse_dates=True)
def mstats(m):
    yrs=len(m)/12; eq=(1+m).cumprod(); return (eq.iloc[-1]**(1/yrs)-1)*100, (eq/eq.cummax()-1).min()*100
for U,un in [(L.U10,'U10'),(L.U11,'U11')]:
  for v in 'ABC':
    ret,recs=L.simulate(px,cash,U,v,cost=0.0005)
    m=L.monthly(ret); m=m[m.index>=pd.Timestamp('2001-07-01')]
    print(un,v,len(m),'%.2f / %.1f'%mstats(m))
for c in st.columns:
    print('ST',c,len(st),'%.2f / %.1f'%mstats(st[c]))
PY=1
