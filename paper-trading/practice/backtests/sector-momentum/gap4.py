import sm_lib as L, pandas as pd, numpy as np
px,op,irx,bil=L.load_yahoo()
cash=L.tbill_daily(px.index, irx, bil, 'irx')
pxc=pd.DataFrame({s:L.yahoo(s,'close') for s in ['SPY']+L.U11}); pxc=pxc[(pxc.index<=L.LAST_COMPLETE)&pxc.SPY.notna()]
pmix=px.copy(); pmix['SPY']=pxc['SPY'].reindex(px.index)
def ms(m):
    yrs=len(m)/12; eq=(1+m).cumprod(); dd=eq/eq.cummax()-1
    return (eq.iloc[-1]**(1/yrs)-1)*100, dd.min()*100
spy=L.monthly(L.spy_bh(px))
for st0 in ['2001-07-01','2001-08-01']:
    x=spy[spy.index>=st0]; print('SPY from',st0,len(x),'%.2f / %.1f'%ms(x))
for U,un in [(L.U10,'U10'),(L.U11,'U11')]:
  for v in 'ABC':
    for gl,p in [('adjgate',px),('rawgate',pmix)]:
        ret,recs=L.simulate(p,cash,U,v)
        m=L.monthly(ret)
        row=[]
        for st0 in ['2001-07-01','2001-08-01']:
            x=m[m.index>=st0]; row.append('%s: %.2f / %.1f'%(st0[:7],)+' n=%d'%len(x)%() if False else '%s %.2f / %.1f (n=%d)'%(st0[:7],ms(x)[0],ms(x)[1],len(x)))
        print(un,v,gl,' | '.join(row), flush=True)
