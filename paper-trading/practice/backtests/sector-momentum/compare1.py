import sm_lib as L, pandas as pd, numpy as np
px,op,irx,bil=L.load_yahoo()
cash=L.tbill_daily(px.index, irx, bil, 'irx')
res={}
for U,un in [(L.U10,'U10'),(L.U11,'U11')]:
  for v in 'ABC':
    ret,recs=L.simulate(px,cash,U,v,cost=0.0005)
    m=L.monthly(ret)
    s=L.stats(ret)
    res[(un,v)]=m
    print(un,v,'first decision',recs.decision.iloc[0].date(),'first end',recs.end.iloc[0].date(),'n',len(recs), 'cagr %.2f%% mddM %.1f%% mddD %.1f%%'%(s['cagr']*100,s['maxdd_monthly']*100,s['maxdd_daily']*100), flush=True)
spy=L.spy_bh(px); s=L.stats(spy); print('SPY','cagr %.2f%% mddM %.1f%%'%(s['cagr']*100,s['maxdd_monthly']*100), s['first'], s['last'])
st=pd.read_csv('/workspace/backtest-rigor/monthly_returns_variants.csv',index_col=0,parse_dates=True)
print(st.columns.tolist(), st.index[0], st.index[-1], len(st))
for (un,v),col in [(('U10','A'),'Top3 ungated'),(('U10','B'),'Top3 gated SPY>200d (month-end check)'),(('U10','C'),'Top3 gated 2% band (month-end)')]:
    m=res[(un,v)]; j=pd.concat([m,st[col]],axis=1,keys=['mine','st']).dropna()
    d=(j.mine-j.st)
    print(un,v,'overlap',len(j),j.index[0].date(),j.index[-1].date(),'corr %.4f'%j.corr().iloc[0,1],'meanabsdiff %.5f'%d.abs().mean(),'n|>0.2%|',(d.abs()>0.002).sum())
    print(d[d.abs()>0.002].round(4).head(12).to_dict())
ms=L.monthly(spy); j=pd.concat([ms,st['SPY buy&hold']],axis=1,keys=['mine','st']).dropna(); print('SPY corr',j.corr().iloc[0,1],(j.mine-j.st).abs().max())
