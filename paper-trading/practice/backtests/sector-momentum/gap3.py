import sm_lib as L, pandas as pd, numpy as np
px,op,irx,bil=L.load_yahoo()
cash=L.tbill_daily(px.index, irx, bil, 'irx')
pxc=pd.DataFrame({s:L.yahoo(s,'close') for s in ['SPY']+L.U11}); pxc=pxc[(pxc.index<=L.LAST_COMPLETE)&pxc.SPY.notna()]
pmix=px.copy(); pmix['SPY']=pxc['SPY'].reindex(px.index)
def ms(m):
    yrs=len(m)/12; eq=(1+m).cumprod(); dd=eq/eq.cummax()-1
    return (eq.iloc[-1]**(1/yrs)-1)*100, dd.min()*100
spy=L.monthly(L.spy_bh(px)); spy=spy[spy.index>='2001-07-01']; print('SPY', '%.2f / %.1f'%ms(spy))
def run(label,p,v,U,**kw):
    ret,recs=L.simulate(p,cash.reindex(p.index).fillna(0),U,v,opens=op.reindex(p.index),**kw)
    m=L.monthly(ret); m=m[m.index>=pd.Timestamp('2001-07-01')]
    print(('%-50s %.2f / %.1f  off=%d')%(label+' '+v, ms(m)[0], ms(m)[1], (~recs.on).sum()), flush=True)
for U,un in [(L.U10,'U10'),(L.U11,'U11'),(['XLK','XLF','XLE','XLV','XLI','XLY','XLP','XLU','XLB'],'9SPDRs')]:
  for v in 'AB':
    run(un+' raw-gate', pmix, v, U)
# raw gate with 200-day SMA computed differently: 200 trading days vs 10 months? 
# gate uses close >= sma
